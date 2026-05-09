from __future__ import annotations

import base64
from io import BytesIO
from urllib.parse import quote

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

from inventory.models import Order, Payment


def receipt_filename(order: Order) -> str:
    return f"comprobante-{order.sale_code or order.id}.pdf"


def generate_receipt_pdf(order: Order) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=16 * mm)
    styles = getSampleStyleSheet()
    story = []

    payment_status = "PAGADO" if getattr(order, "payment", None) and order.payment.status == Payment.STATUS_CONFIRMED else "PENDIENTE"
    story.append(Paragraph("<b>TUMOMITO</b>", styles["Title"]))
    story.append(Paragraph(f"Nota de venta <b>{order.sale_code}</b>", styles["Heading2"]))
    story.append(Paragraph(f"Estado de pago: <b>{payment_status}</b>", styles["Normal"]))
    story.append(Spacer(1, 8))

    customer = order.customer
    delivery = "Delivery" if order.fulfillment_method == Order.FULFILLMENT_DELIVERY else "Recojo en local"
    customer_rows = [
        ["Cliente", customer.full_name],
        ["Telefono", customer.phone],
        ["Email", customer.email or "-"],
        ["Entrega", delivery],
    ]
    if order.fulfillment_method == Order.FULFILLMENT_DELIVERY:
        customer_rows.append(["Direccion", order.delivery_place_name or order.delivery_address])
        customer_rows.append(["Horario", order.delivery_scheduled_at.strftime("%d/%m/%Y %H:%M") if order.delivery_scheduled_at else "-"])
    story.append(_table(customer_rows, [38 * mm, 120 * mm]))
    story.append(Spacer(1, 10))

    item_rows = [["Codigo", "Producto", "Cant.", "P.Unit.", "Garantia", "Total"]]
    for item in order.items.all():
        warranty = f"Bs {item.warranty_total}" if item.warranty_selected else "-"
        item_rows.append([
            item.product.code,
            item.product_name[:62],
            str(item.quantity),
            f"Bs {item.unit_price}",
            warranty,
            f"Bs {item.line_total}",
        ])
    story.append(_table(item_rows, [22 * mm, 66 * mm, 13 * mm, 22 * mm, 22 * mm, 25 * mm], header=True))
    story.append(Spacer(1, 10))

    totals = [
        ["Subtotal", f"Bs {order.subtotal}"],
        ["Delivery", f"Bs {order.delivery_fee}"],
        ["Total", f"Bs {order.total}"],
    ]
    story.append(_table(totals, [38 * mm, 40 * mm]))
    story.append(Spacer(1, 12))
    story.append(Paragraph("Gracias por comprar en TUMOMITO. Conserva este comprobante para recojo o seguimiento.", styles["Italic"]))

    document.build(story)
    return buffer.getvalue()


def _table(rows, widths, header=False):
    table = Table(rows, colWidths=widths)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8cab4")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#19281d")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]
    if header:
        style.extend([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#19281d")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#f4eadc")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ])
    table.setStyle(TableStyle(style))
    return table


def delivery_maps_url(order: Order) -> str:
    if order.delivery_latitude is not None and order.delivery_longitude is not None:
        return f"https://www.google.com/maps/search/?api=1&query={order.delivery_latitude},{order.delivery_longitude}"
    query = quote(order.delivery_address or order.delivery_place_name or "")
    return f"https://www.google.com/maps/search/?api=1&query={query}"


def qr_data_uri(value: str) -> str:
    image = qrcode.make(value)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
