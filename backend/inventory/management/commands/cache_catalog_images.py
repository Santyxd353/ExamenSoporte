from __future__ import annotations

from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.management.base import BaseCommand

from inventory.models import Product


class Command(BaseCommand):
    help = "Descarga las imagenes externas del catalogo y las sirve como archivos static locales."

    def handle(self, *args, **options):
        target_dir = Path(settings.BASE_DIR) / "inventory" / "static" / "inventory" / "catalog"
        target_dir.mkdir(parents=True, exist_ok=True)

        updated = 0
        skipped = 0
        failed = 0

        for product in Product.objects.order_by("code"):
            current_url = (product.image_url or "").strip()
            if not current_url.startswith(("http://", "https://")):
                skipped += 1
                continue

            filename = f"{product.code.lower()}.jpg"
            path = target_dir / filename
            try:
                request = Request(
                    current_url,
                    headers={
                        "User-Agent": "Mozilla/5.0 TUMOMITO catalog image cache",
                        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                    },
                )
                with urlopen(request, timeout=6) as response:
                    content = response.read()
            except (OSError, URLError) as exc:
                failed += 1
                self.stderr.write(f"No se pudo descargar {product.code}: {exc}")
                continue

            if len(content) < 1024:
                failed += 1
                self.stderr.write(f"Imagen demasiado pequena para {product.code}: {len(content)} bytes")
                continue

            path.write_bytes(content)
            product.image_url = f"/static/inventory/catalog/{filename}"
            product.save(update_fields=["image_url", "updated_at"])
            updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Imagenes cacheadas: {updated}. Omitidas: {skipped}. Fallidas: {failed}."
            )
        )
