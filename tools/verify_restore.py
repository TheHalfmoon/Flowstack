"""Exercise an isolated copy and a later deletion journal on disposable databases."""
import os
import sys


def require(condition):
    if not condition:
        raise RuntimeError("Unexpected recovery environment or restored data")


def seed():
    from django.contrib.sessions.models import Session
    from django.test import Client
    from saas.jobs import enqueue
    from saas.models import Workspace, Monitor
    from saas.services import start, ingest
    from saas.test_core import identity, row

    require(not Workspace.objects.exists() and not Session.objects.exists())
    for name in ("discard", "retain"):
        user = identity(name)
        workspace = start(user, name, name+".invalid")
        ingest(user, workspace.pk, [row(name)], 7)
        person = workspace.membership_set.get()
        person.digest, person.alerts = "daily", True
        person.save()
        enqueue(person, "daily", "test")
        Monitor.objects.create(workspace=workspace, approver=person, provider="wiki", target=name)
        Client().force_login(user)
    require(Session.objects.count() == 2)


def retire():
    from saas.models import Workspace
    from saas.rights import erase, delete_account

    require(Workspace.objects.count() == 2)
    gone = Workspace.objects.get(name="discard")
    owner = gone.owner
    erase(owner, gone.pk)
    delete_account(owner)
    require(Workspace.objects.count() == 1)


def check():
    from django.contrib.auth.models import User
    from django.contrib.sessions.models import Session
    from django.core.management import call_command
    from saas.models import Workspace, Delivery, Monitor
    from saas.rights import portable

    require(Workspace.objects.count() == 2 and User.objects.count() == 2)
    require(Session.objects.count() == 2 and Delivery.objects.filter(state="pending").count() == 2)
    for _ in range(2):
        call_command("reconcile_erasures", offline=True)
        ws = Workspace.objects.get()
        require(ws.name == "retain" and User.objects.get() == ws.owner)
        require(not Session.objects.exists())
        require(Delivery.objects.get().state == "suppressed")
        monitor = Monitor.objects.get()
        require(monitor.workspace == ws and monitor.paused and monitor.lease is None)
        member = ws.membership_set.get()
        require(not member.alerts and member.digest == "off")
        data = portable(ws.owner, ws.pk)
        require(len(data["events"]) == 1 and data["events"][0]["event"]["hook"] == "retain")


def main(mode):
    import django
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connection

    env = os.environ
    require(env.get("GITHUB_ACTIONS") == "true" and env.get("FLOW_TEST_POSTGRES") == "1")
    require(env.get("DJANGO_SETTINGS_MODULE") == "saas.test_settings")
    require(mode in {"seed", "retire", "check"})
    django.setup()
    db = "fs_ci_restored" if mode == "check" else "fs_ci_source"
    require(settings.TEST and connection.vendor == "postgresql")
    require(connection.settings_dict["HOST"] == "127.0.0.1")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database()")
        require(cursor.fetchone() == (db,))
    settings.FLOW_ERASURE_LOG = env["FLOW_CI_JOURNAL"]
    call_command("check_journal")
    {"seed": seed, "retire": retire, "check": check}[mode]()
    print("Recovery check passed", mode)


if __name__ == "__main__":
    main(sys.argv[1])
