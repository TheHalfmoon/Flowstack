"""Small billing ledger. Imported by saas.models for Django discovery."""
import uuid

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

    def _total(self, statuses):
        return sum(r.amount_minor for r in self.refunds.all() if r.status in statuses)

    @property
    def refunded_minor(self):
        return self._total(("succeeded",))

    @property
    def net_minor(self):
        return self.amount_minor - self.refunded_minor if self.status == "paid" else 0

    @property
    def available_minor(self):
        if self.status != "paid":
            return 0
        return self.amount_minor - self._total((*Refund.RESERVED, "succeeded"))


class Refund(models.Model):
    RESERVED = ("requested", "submitting", "uncertain", "pending")
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(Invoice, related_name="refunds", on_delete=models.CASCADE)
    requested_by = models.ForeignKey("auth.User", null=True, on_delete=models.SET_NULL)
    provider = models.CharField(max_length=12)
    external_id = models.CharField(max_length=200, null=True)
    amount_minor = models.PositiveBigIntegerField()
    status = models.CharField(max_length=16, default="requested")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "external_id"], name="fs_refund_remote"),
            models.CheckConstraint(condition=models.Q(amount_minor__gt=0), name="fs_refund_positive"),
        ]
