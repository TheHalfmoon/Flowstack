"""Small billing ledger. Imported by saas.models for Django discovery."""
from django.db import models


class BillingAccount(models.Model):
    workspace = models.OneToOneField("saas.Workspace", on_delete=models.PROTECT,
                                     related_name="billing")
    provider = models.CharField(max_length=12)
    customer = models.CharField(max_length=200, null=True)
    subscription = models.CharField(max_length=200, null=True)
    interval = models.CharField(max_length=12, blank=True)
    checkout_id = models.CharField(max_length=200, null=True)
    pending_price = models.CharField(max_length=200, blank=True)
    synced_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", field], name="fs_bill_" + field)
            for field in ("customer", "subscription", "checkout_id")
        ]


class BillingEvent(models.Model):
    account = models.ForeignKey(BillingAccount, on_delete=models.PROTECT)
    provider = models.CharField(max_length=12)
    external_id = models.CharField(max_length=200)
    kind = models.CharField(max_length=90)
    digest = models.CharField(max_length=64)
    occurred_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "external_id"], name="fs_bill_delivery")
        ]


class Invoice(models.Model):
    workspace = models.ForeignKey("saas.Workspace", on_delete=models.PROTECT)
    provider = models.CharField(max_length=12)
    external_id = models.CharField(max_length=200)
    status = models.CharField(max_length=8)
    amount_minor = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3)
    occurred_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "external_id"], name="fs_bill_invoice")
        ]
