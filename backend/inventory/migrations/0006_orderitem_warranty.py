from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0005_product_catalog_media"),
    ]

    operations = [
        migrations.AddField(
            model_name="orderitem",
            name="warranty_selected",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="warranty_unit_price",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="warranty_total",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
    ]
