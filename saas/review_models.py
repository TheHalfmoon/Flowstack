"""Planning records only. There is no account credential or delivery queue."""
import uuid
from django.db import models


class PublishingPreference(models.Model):
    workspace = models.OneToOneField("saas.Workspace", on_delete=models.CASCADE, primary_key=True)
    revision = models.PositiveBigIntegerField(default=1)
    account = models.CharField(max_length=80)
    audience = models.CharField(max_length=16)
    disclosure = models.CharField(max_length=16)
    synthetic = models.BooleanField()


class DraftReview(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("saas.Workspace", on_delete=models.CASCADE)
    caption = models.CharField(max_length=2000)
    due = models.DateTimeField()
    approved_revision = models.PositiveBigIntegerField(null=True)
    approved_at = models.DateTimeField(null=True)
    canceled_at = models.DateTimeField(null=True)
