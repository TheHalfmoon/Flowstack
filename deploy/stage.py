"""Entrypoint for an isolated, single-host staging installation."""
from http.client import HTTPConnection
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time

JOURNAL = Path("/erasures/ledger.jsonl")
HEARTBEAT = Path("/tmp/last-tick")
ORIGIN = "https://flowstack.localhost:8443"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def load_runtime():
    env = os.environ
    require(os.geteuid() == 10001, "Expected staging UID")
    for key, value in {"FLOW_ORIGIN": ORIGIN, "FLOW_MAIL_SINK": "mailpit",
                       "FLOW_PUBLIC_DATA": "0", "FLOW_TRUST_EDGE": "1",
                       "FLOW_ERASURE_LOG": str(JOURNAL), "PGHOST": "db",
                       "PGDATABASE": "flowstack", "PGUSER": "flowstack",
                       "DJANGO_SETTINGS_MODULE": "saas.settings"}.items():
        require(env.get(key) == value, "Unexpected staging setting " + key)
    require(not any(key.startswith(("FLOW_GOOGLE", "STRIPE_", "FLOW_STRIPE", "AWS_"))
                    for key in env), "External credentials are disabled")
    for entry in (JOURNAL.parent, JOURNAL):
        details = entry.lstat()
        expected = stat.S_ISREG if entry == JOURNAL else stat.S_ISDIR
        require(expected(details.st_mode) and details.st_uid == os.geteuid()
                and not details.st_mode & 0o077, "Require an owner-private journal")
    # Never create or truncate the evidence needed for a restored database.
    with JOURNAL.open("r+b"):
        pass
    for key, name in (("FLOW_SECRET", "flow_secret"), ("PGPASSWORD", "app_password")):
        value = (Path("/run/secrets") / name).read_text(encoding="ascii").strip()
        require(len(value) >= 50 and value.isprintable(), "Invalid " + name)
        env[key] = value
    require(env["PGPASSWORD"] != env["FLOW_SECRET"], "Use independent secrets")


def django(*args):
    subprocess.run([sys.executable, "-m", "django", *args], check=True)


def prepare():
    django("check", "--deploy")
    django("makemigrations", "--check", "--dry-run", "--noinput", "saas")
    django("migrate", "--noinput")
    django("check_journal")
    django("collectstatic", "--clear", "--noinput")


def worker():
    running = True

    def stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    while running:
        django("tick")
        HEARTBEAT.touch()
        for _ in range(60):
            if not running:
                break
            time.sleep(1)


def launch(mode):
    if mode == "web-check":
        connection = HTTPConnection("127.0.0.1", 8000, timeout=4)
        try:
            connection.request("GET", "/status/", headers={
                "Host": "flowstack.localhost:8443", "X-Forwarded-Proto": "https"})
            with connection.getresponse() as response:
                require(response.status == 200, "Status page unavailable")
        finally:
            connection.close()
        return
    if mode == "worker-check":
        require(0 <= time.time() - HEARTBEAT.stat().st_mtime < 180, "Stale worker")
        return

    os.umask(0o077)
    load_runtime()
    if mode == "prepare":
        prepare()
    elif mode == "reconcile":
        django("reconcile_erasures", "--offline")
    elif mode == "worker":
        django("check_journal")
        worker()
    elif mode == "web":
        django("check_journal")
        os.execvp("gunicorn", ["gunicorn", "saas.wsgi:application", "--bind", "0.0.0.0:8000",
                              "--workers", "2", "--threads", "2", "--timeout", "45",
                              "--graceful-timeout", "40", "--worker-tmp-dir", "/tmp"])
    else:
        raise SystemExit("Unknown staging command")


if __name__ == "__main__":
    launch(sys.argv[1])
