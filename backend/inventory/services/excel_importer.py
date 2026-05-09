from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from statistics import median
from typing import BinaryIO

from django.db import transaction
from openpyxl import load_workbook

from inventory.models import (
    ImportBatch,
    InventoryLocation,
    InventoryMovement,
    Product,
)


HEADER_ALIASES = {
    "code": {"codigo", "codigo confia", "codigo interno"},
    "name": {"nombre producto", "descripcion", "nombre", "detalle", "nombre detalle y codigo"},
    "stock": {"conteo total", "total conteo", "conteo", "conteo2", "cantidad"},
    "price": {"precio unitario", "precio/unitario", "precio", "precio actuales", "precio de venta"},
    "warehouse": {"almacen", "almacen2"},
    "showroom": {"showroom", "shoowroom"},
    "reception": {"recepcion"},
    "separated": {"separado"},
    "barcode": {"codigo de barras", "codigo original"},
    "category": {"categoria"},
    "subcategory": {"subcategoria"},
    "observation": {"observacion", "observaciones", "por unidad"},
}


@dataclass(frozen=True)
class ParsedRow:
    sheet: str
    row_number: int
    code: str
    name: str
    stock_total: int
    price: Decimal
    warehouse: int
    showroom: int
    reception: int
    separated: int
    barcode: str
    category: str
    subcategory: str
    observation: str
    raw_payload: dict


def import_inventory_excel(file_obj: str | Path | BinaryIO, original_filename: str = "") -> ImportBatch:
    parsed_rows = parse_inventory_excel(file_obj)
    prices_by_sheet = _prices_by_sheet(parsed_rows)
    global_price = _median_price([row.price for row in parsed_rows if row.price > 0]) or Decimal("1.00")
    source_file = str(file_obj) if isinstance(file_obj, (str, Path)) else original_filename or "uploaded-file"

    with transaction.atomic():
        batch = ImportBatch.objects.create(
            source_file=source_file,
            original_filename=original_filename or Path(source_file).name,
            total_rows=len(parsed_rows),
        )
        created = updated = zero_stock = estimated = 0

        for row in parsed_rows:
            price_is_estimated = row.price <= 0
            price = row.price
            if price_is_estimated:
                price = prices_by_sheet.get(row.sheet) or global_price
                estimated += 1

            active = row.stock_total > 0
            product, was_created = Product.objects.update_or_create(
                code=row.code,
                defaults={
                    "name": row.name,
                    "provider_brand": row.sheet,
                    "category": row.category,
                    "subcategory": row.subcategory,
                    "barcode": row.barcode,
                    "price": _money(price),
                    "price_is_estimated": price_is_estimated,
                    "stock_total": row.stock_total,
                    "active": active,
                    "available_for_sale": active and price > 0,
                    "source_sheet": row.sheet,
                    "raw_payload": row.raw_payload,
                    "import_batch": batch,
                },
            )
            InventoryLocation.objects.update_or_create(
                product=product,
                defaults={
                    "reception": row.reception,
                    "warehouse": row.warehouse,
                    "showroom": row.showroom,
                    "separated": row.separated,
                },
            )
            InventoryMovement.objects.create(
                product=product,
                import_batch=batch,
                quantity=row.stock_total,
                note=f"Carga inicial Excel hoja {row.sheet}, fila {row.row_number}",
            )
            created += int(was_created)
            updated += int(not was_created)
            zero_stock += int(row.stock_total == 0)

        batch.total_products = len(parsed_rows)
        batch.created_products = created
        batch.updated_products = updated
        batch.zero_stock_products = zero_stock
        batch.estimated_price_products = estimated
        batch.save(update_fields=[
            "total_products",
            "created_products",
            "updated_products",
            "zero_stock_products",
            "estimated_price_products",
        ])
        return batch


def parse_inventory_excel(file_obj: str | Path | BinaryIO) -> list[ParsedRow]:
    workbook = load_workbook(file_obj, data_only=True, read_only=True)
    rows: list[ParsedRow] = []

    for worksheet in workbook.worksheets:
        sheet = worksheet.title.strip()
        header = [_normalize(cell.value) for cell in worksheet[2]]
        indexes = {field: _find_header(header, aliases) for field, aliases in HEADER_ALIASES.items()}

        if indexes["name"] is None:
            continue

        for excel_row in worksheet.iter_rows(min_row=3, values_only=True):
            raw = list(excel_row)
            code = _text(_get(raw, indexes["code"]))
            name = _text(_get(raw, indexes["name"]))
            if not code and not name:
                continue
            if not name:
                continue

            stock = _integer(_get(raw, indexes["stock"]))
            warehouse = _integer(_get(raw, indexes["warehouse"]))
            showroom = _integer(_get(raw, indexes["showroom"]))
            reception = _integer(_get(raw, indexes["reception"]))
            separated = _integer(_get(raw, indexes["separated"]))
            if indexes["stock"] is None:
                stock = warehouse + showroom + reception - separated

            rows.append(
                ParsedRow(
                    sheet=sheet,
                    row_number=len(rows) + 3,
                    code=code or _derived_code(sheet, name, len(rows) + 1),
                    name=name,
                    stock_total=max(stock, 0),
                    price=_decimal(_get(raw, indexes["price"])),
                    warehouse=warehouse,
                    showroom=showroom,
                    reception=reception,
                    separated=separated,
                    barcode=_text(_get(raw, indexes["barcode"])),
                    category=_text(_get(raw, indexes["category"])),
                    subcategory=_text(_get(raw, indexes["subcategory"])),
                    observation=_text(_get(raw, indexes["observation"])),
                    raw_payload={str(i + 1): _json_value(value) for i, value in enumerate(raw)},
                )
            )

    return rows


def _prices_by_sheet(rows: list[ParsedRow]) -> dict[str, Decimal]:
    grouped: dict[str, list[Decimal]] = {}
    for row in rows:
        if row.price > 0:
            grouped.setdefault(row.sheet, []).append(row.price)
    return {
        sheet: price
        for sheet, prices in grouped.items()
        if (price := _median_price(prices)) is not None
    }


def _median_price(prices: list[Decimal]) -> Decimal | None:
    if not prices:
        return None
    return _money(Decimal(str(median(prices))))


def _find_header(header: list[str], aliases: set[str]) -> int | None:
    for index, value in enumerate(header):
        if value in aliases:
            return index
    return None


def _get(row: list, index: int | None):
    if index is None or index >= len(row):
        return None
    return row[index]


def _normalize(value) -> str:
    text = _text(value).replace("\n", " ")
    text = "".join(
        char for char in unicodedata.normalize("NFD", text)
        if unicodedata.category(char) != "Mn"
    )
    return re.sub(r"\s+", " ", text.strip().lower())


def _text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _decimal(value) -> Decimal:
    text = _text(value).replace(",", ".")
    if not text:
        return Decimal("0")
    try:
        return Decimal(text)
    except InvalidOperation:
        return Decimal("0")


def _integer(value) -> int:
    return int(_decimal(value).to_integral_value(rounding=ROUND_HALF_UP))


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _derived_code(sheet: str, name: str, counter: int) -> str:
    slug = _normalize(f"{sheet}-{name}")[:36]
    slug = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")
    return f"AUTO-{slug}-{counter:04d}".upper()


def _json_value(value):
    if isinstance(value, Decimal):
        return str(value)
    if value is None:
        return ""
    return value
