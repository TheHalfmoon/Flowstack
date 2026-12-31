import os
from .settings import *  # noqa

if os.environ.get("FLOW_TEST_POSTGRES") != "1":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
ACCOUNT_RATE_LIMITS = False
MIDDLEWARE = [m for m in MIDDLEWARE if not m.startswith("whitenoise.")]
