import json
import os
import stat
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings


class Command(BaseCommand):
    help = "Require a separately provisioned, private, writable recovery log."

    def handle(self, **options):
        path = settings.FLOW_ERASURE_LOG
        if not path or os.path.islink(path) or not os.path.isfile(path) or not os.access(path, os.W_OK):
            raise CommandError("Missing erasure journal")
        if os.name == "posix" and stat.S_IMODE(os.stat(path).st_mode) & 0o077:
            raise CommandError("Journal must be private")
        with open(path, encoding="ascii") as journal:
            for line in journal:
                if not line.endswith("\n") or json.loads(line)[0] not in ("account", "workspace"):
                    raise CommandError("Incomplete erasure journal")
