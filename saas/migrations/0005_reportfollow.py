import uuid
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("saas", "0004_monitor_approval"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="ReportFollow",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("language", models.CharField(max_length=2)),
                ("address", models.CharField(max_length=64)),
                ("nonce", models.UUIDField(default=uuid.uuid4)),
                ("requested", models.DateTimeField()),
                ("expires", models.DateTimeField()),
                ("confirmed", models.DateTimeField(null=True)),
                ("revoked", models.DateTimeField(null=True)),
                ("notified_through", models.DateTimeField(null=True)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                                              to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
