from django.core.management.base import BaseCommand
from saas.jobs import tick


class Command(BaseCommand):
    help = "Run one bounded pass over due monitors and sandbox notifications."

    def handle(self, **options):
        tick()
