from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from inventory.services.excel_importer import import_inventory_excel


class Command(BaseCommand):
    help = "Importa el inventario inicial desde un archivo Excel de TUMOMITO."

    def add_arguments(self, parser):
        parser.add_argument("excel_path", type=str)

    def handle(self, *args, **options):
        excel_path = Path(options["excel_path"]).expanduser()
        if not excel_path.exists():
            raise CommandError(f"No existe el archivo: {excel_path}")
        if excel_path.suffix.lower() not in {".xlsx", ".xlsm"}:
            raise CommandError("El archivo debe ser .xlsx o .xlsm")

        batch = import_inventory_excel(excel_path)
        self.stdout.write(self.style.SUCCESS("Inventario importado correctamente"))
        self.stdout.write(f"Lote: {batch.id}")
        self.stdout.write(f"Productos: {batch.total_products}")
        self.stdout.write(f"Creados: {batch.created_products}")
        self.stdout.write(f"Actualizados: {batch.updated_products}")
        self.stdout.write(f"Stock cero: {batch.zero_stock_products}")
        self.stdout.write(f"Precios estimados: {batch.estimated_price_products}")
