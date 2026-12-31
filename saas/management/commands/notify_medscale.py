from django.core.management.base import BaseCommand, CommandError
from django.utils.timezone import now
from saas.models import ReportFollow
from saas.reportfollow import issue, notify, private_mail


class Command(BaseCommand):
    help = "Offer each newer MedScale edition once to confirmed private test recipients."

    def handle(self, **options):
        if not private_mail():
            raise CommandError("Private mail is unavailable")
        users = ReportFollow.objects.filter(
            confirmed__isnull=False, revoked__isnull=True, expires__gt=now(), notified_through__lt=issue(),
        ).values_list("user_id", flat=True)
        count = sum(notify(pk) for pk in list(users))
        self.stdout.write(f"Captured updates: {count}")
