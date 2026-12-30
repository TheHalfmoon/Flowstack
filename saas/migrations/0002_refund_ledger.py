import uuid

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("saas", "0001_initial"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Refund",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("provider", models.CharField(max_length=12)),
                ("external_id", models.CharField(max_length=200, null=True)),
                ("amount_minor", models.PositiveBigIntegerField()),
                ("status", models.CharField(default="requested", max_length=16)),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("invoice", models.ForeignKey(on_delete=models.CASCADE, related_name="refunds", to="saas.invoice")),
                ("requested_by", models.ForeignKey(null=True, on_delete=models.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=["provider", "external_id"], name="fs_refund_remote"),
                    models.CheckConstraint(condition=models.Q(amount_minor__gt=0), name="fs_refund_positive"),
                ]
            },
        )
    ]
