import uuid

from django.contrib.auth.models import User
from django.db import models as m
from django.utils.timezone import now


class Organization(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = m.CharField(max_length=100)


class Workspace(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = m.ForeignKey(Organization, on_delete=m.PROTECT)
    owner = m.ForeignKey(User, on_delete=m.PROTECT)
    name = m.CharField(max_length=100)
    domain = m.CharField(max_length=253)
    kind = m.CharField(max_length=12, default="personal")
    created = m.DateTimeField(default=now)
    plan = m.CharField(max_length=16, default="starter")
    state = m.CharField(max_length=16, default="trial")
    until = m.DateTimeField()
    grace = m.DateTimeField(null=True)
    revision = m.PositiveBigIntegerField(default=1)
    brand_data = m.JSONField(default=dict)

    def __str__(self):
        return self.name


from .review_models import DraftReview, PublishingPreference


class Trial(m.Model):
    user = m.OneToOneField(User, on_delete=m.CASCADE)
    started = m.DateTimeField(default=now)


class Scoped(m.Model):
    workspace = m.ForeignKey(Workspace, on_delete=m.CASCADE)

    class Meta:
        abstract = True


class Membership(Scoped):
    user = m.ForeignKey(User, on_delete=m.CASCADE)
    role = m.CharField(max_length=16)
    private = m.JSONField(default=dict)
    digest = m.CharField(max_length=8, default="off")
    language = m.CharField(max_length=2, default="en")
    alerts = m.BooleanField(default=False)
    generation = m.UUIDField(default=uuid.uuid4)
    unsubscribe = m.UUIDField(default=uuid.uuid4, unique=True)

    class Meta:
        unique_together = [("workspace", "user")]
        constraints = [m.UniqueConstraint(fields=["workspace"], condition=m.Q(role="owner"),
                                          name="one_designated_owner")]


class Invitation(Scoped):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4)
    email = m.EmailField()
    role = m.CharField(max_length=16)
    expires = m.DateTimeField()
    sender = m.ForeignKey(Membership, on_delete=m.CASCADE)

    class Meta:
        unique_together = [("workspace", "email")]


class Receipt(Scoped):
    actor = m.ForeignKey(Membership, null=True, on_delete=m.SET_NULL)
    key = m.CharField(max_length=100)
    fingerprint = m.CharField(max_length=64)
    operation = m.CharField(max_length=80)
    surface = m.CharField(max_length=16)
    meters = m.JSONField()
    reserved = m.DateTimeField(default=now)
    lease = m.UUIDField(default=uuid.uuid4)
    settled = m.BooleanField(default=False)

    class Meta:
        unique_together = [("workspace", "key")]
        indexes = [m.Index(fields=["workspace", "reserved"], name="period_usage")]


class Audit(Scoped):
    actor = m.ForeignKey(User, on_delete=m.SET_NULL, null=True)
    action = m.CharField(max_length=100)
    time = m.DateTimeField(default=now)


class Observation(Scoped):
    ref = m.CharField(max_length=66)
    item = m.CharField(max_length=66)
    facts = m.CharField(max_length=64)
    observed = m.DateTimeField()
    acquired = m.DateTimeField(default=now)
    expires = m.DateTimeField(db_index=True)
    seq = m.PositiveBigIntegerField()
    event = m.JSONField()

    class Meta:
        unique_together = [("workspace", "ref"), ("workspace", "item", "observed")]


class Monitor(Scoped):
    approval = m.CharField(max_length=64, default="")
    approver = m.ForeignKey(Membership, on_delete=m.CASCADE)
    provider = m.CharField(max_length=32)
    target = m.CharField(max_length=180)
    interval = m.PositiveIntegerField(default=24)
    generation = m.UUIDField(default=uuid.uuid4)
    paused = m.BooleanField(default=False)
    due = m.DateTimeField(default=now, db_index=True)
    last_success = m.DateTimeField(null=True)
    lease_end = m.DateTimeField(null=True)
    lease = m.UUIDField(null=True)
    failures = m.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("workspace", "provider", "target")]


class Signal(m.Model):
    """The monitor binds each observation to a workspace and an approval."""
    monitor = m.ForeignKey(Monitor, on_delete=m.CASCADE)
    ref = m.CharField(max_length=64)
    acquired = m.DateTimeField(default=now)
    expires = m.DateTimeField(db_index=True)
    data = m.JSONField()

    class Meta:
        unique_together = [("monitor", "ref")]


class Scan(Scoped):
    monitor = m.ForeignKey(Monitor, on_delete=m.CASCADE)
    acquired = m.DateTimeField(default=now)
    outcome = m.CharField(max_length=16)
    created_count = m.PositiveIntegerField(default=0)


class Snapshot(Scoped):
    monitor = m.ForeignKey(Monitor, on_delete=m.CASCADE)
    acquired = m.DateTimeField(default=now)
    expires = m.DateTimeField(db_index=True)
    day = m.DateField()
    value = m.PositiveBigIntegerField()
    url = m.URLField(max_length=2048)
    ref = m.CharField(max_length=64)

    class Meta:
        unique_together = [("monitor", "day")]


class Delivery(Scoped):
    recipient = m.ForeignKey(Membership, on_delete=m.CASCADE)
    generation = m.UUIDField()
    kind = m.CharField(max_length=32)
    slot = m.CharField(max_length=100)
    state = m.CharField(max_length=16, default="pending")
    created = m.DateTimeField(default=now)
    sent = m.DateTimeField(null=True)
    language = m.CharField(max_length=2, default="en")

    class Meta:
        unique_together = [("recipient", "kind", "slot")]


class Inquiry(m.Model):
    email = m.EmailField()
    domain = m.CharField(max_length=253, blank=True)
    kind = m.CharField(max_length=16)
    message = m.TextField(max_length=2500)
    created = m.DateTimeField(default=now)
    closed = m.BooleanField(default=False)


class Switch(m.Model):
    name = m.CharField(max_length=64, unique=True)
    enabled = m.BooleanField(default=False)

    class Meta:
        permissions = [("operate", "Manage the service")]


from .operations_log import OperatorAction, ServiceCost
from .commerce import BillingAccount, BillingEvent, Invoice, Refund
from .connections import Connection, PendingConsent


class ReportFollow(m.Model):
    """Consent for the public MedScale report only, independent of workspace alerts."""
    user = m.OneToOneField(User, on_delete=m.CASCADE)
    language = m.CharField(max_length=2)
    address = m.CharField(max_length=64)
    nonce = m.UUIDField(default=uuid.uuid4)
    requested = m.DateTimeField()
    expires = m.DateTimeField()
    confirmed = m.DateTimeField(null=True)
    revoked = m.DateTimeField(null=True)
    notified_through = m.DateTimeField(null=True)
