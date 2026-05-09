from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("inventory", "0006_orderitem_warranty"),
    ]

    operations = [
        migrations.AlterField(
            model_name="payment",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "Pendiente"),
                    ("submitted", "En revision"),
                    ("confirmed", "Confirmado"),
                    ("rejected", "Rechazado"),
                ],
                default="pending",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="payment",
            name="proof_file",
            field=models.FileField(blank=True, upload_to="payment_proofs/"),
        ),
        migrations.AddField(
            model_name="payment",
            name="proof_reference",
            field=models.CharField(blank=True, max_length=140),
        ),
        migrations.AddField(
            model_name="payment",
            name="review_note",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="payment",
            name="reviewed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="payment",
            name="reviewed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reviewed_payments",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="payment",
            name="submitted_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
