from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def create_roles(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for name in ["Administrador", "Vendedor", "Cliente"]:
        Group.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("inventory", "0003_customer_user_order_delivery_address_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="inventorymovement",
            name="user",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="inventory_movements",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="seller",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="seller_orders",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(create_roles, migrations.RunPython.noop),
    ]
