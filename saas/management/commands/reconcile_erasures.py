from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from saas.rights import reconcile


class Command(BaseCommand):
    help = "Reconcile a restored staging database offline before serving any traffic."

    def add_arguments(self, parser):
        parser.add_argument("--offline", action="store_true")

    def handle(self, **options):
        if not options["offline"] or not settings.FLOW_ERASURE_LOG:
            raise CommandError("Requires separate current log and --offline")
        with open(settings.FLOW_ERASURE_LOG, encoding="ascii") as f:
            reconcile(f)
