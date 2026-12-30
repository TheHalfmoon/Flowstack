from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("saas", "0003_market_signals")]
    operations = [
        migrations.AddField(
            model_name="monitor", name="approval", field=models.CharField(default="", max_length=64),
        ),
    ]
