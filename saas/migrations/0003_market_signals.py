from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [("saas", "0002_refund_ledger")]
    operations = [
        migrations.CreateModel(
            name="Signal",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ref", models.CharField(max_length=64)),
                ("acquired", models.DateTimeField(default=django.utils.timezone.now)),
                ("expires", models.DateTimeField(db_index=True)),
                ("data", models.JSONField()),
                ("monitor", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="saas.monitor")),
            ],
            options={"unique_together": {("monitor", "ref")}},
        )
    ]
