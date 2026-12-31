"""Each grant and token family belongs to one specific membership."""

from django.db import models


class PendingConsent(models.Model):
    membership = models.ForeignKey("saas.Membership", on_delete=models.CASCADE)
    grant = models.OneToOneField("oauth2_provider.Grant", on_delete=models.CASCADE)


class Connection(models.Model):
    membership = models.ForeignKey("saas.Membership", on_delete=models.CASCADE)
    application = models.ForeignKey("oauth2_provider.Application", on_delete=models.CASCADE)
    family = models.UUIDField(unique=True)
    scope = models.CharField(max_length=32)
    created_at = models.DateTimeField(auto_now_add=True)
