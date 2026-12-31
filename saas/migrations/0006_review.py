import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("saas", "0005_reportfollow")]

    operations = [
        migrations.CreateModel(
            name="PublishingPreference",
            fields=[
                ("workspace", models.OneToOneField(on_delete=models.CASCADE, primary_key=True,
                                                    serialize=False, to="saas.workspace")),
                ("revision", models.PositiveBigIntegerField(default=1)),
                ("account", models.CharField(max_length=80)),
                ("audience", models.CharField(max_length=16)),
                ("disclosure", models.CharField(max_length=16)),
                ("synthetic", models.BooleanField()),
            ],
        ),
        migrations.CreateModel(
            name="DraftReview",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("caption", models.CharField(max_length=2000)),
                ("due", models.DateTimeField()),
                ("approved_revision", models.PositiveBigIntegerField(null=True)),
                ("approved_at", models.DateTimeField(null=True)),
                ("canceled_at", models.DateTimeField(null=True)),
                ("workspace", models.ForeignKey(on_delete=models.CASCADE, to="saas.workspace")),
            ],
        ),
    ]
