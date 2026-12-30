"""Global operational changes are separate from workspace audit events."""
from django.conf import settings
from django.db import models


class OperatorAction(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=24)
    target = models.CharField(max_length=80)
    before = models.CharField(max_length=100)
    after = models.CharField(max_length=100)
    reason = models.CharField(max_length=240)
    created = models.DateTimeField(auto_now_add=True, db_index=True)


class ServiceCost(models.Model):
    """Latest manually reconciled month-to-date USD amount per category."""
    month = models.DateField()
    category = models.CharField(max_length=24)
    usd_minor = models.PositiveBigIntegerField()
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["month", "category"], name="fs_monthly_cost")
        ]
