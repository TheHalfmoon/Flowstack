"""Staging defaults. Only a controlled, private mail catcher may receive mail."""
import os
from urllib.parse import urlsplit
from django.core.exceptions import ImproperlyConfigured

env = os.environ
TEST = env.get("DJANGO_SETTINGS_MODULE") == "saas.test_settings"
PUBLIC_ORIGIN = "https://testserver" if TEST else env["FLOW_ORIGIN"].rstrip("/")
origin = urlsplit(PUBLIC_ORIGIN)
if origin.scheme != "https" or not origin.hostname or origin.username or origin.path or origin.query or origin.fragment:
    raise ImproperlyConfigured("Use the canonical HTTPS origin")
if TEST:
    from secrets import token_urlsafe
    SECRET_KEY = token_urlsafe(60)
else:
    SECRET_KEY = env["FLOW_SECRET"]
    if len(SECRET_KEY) < 50:
        raise ImproperlyConfigured("Supply a generated Django secret")

DEBUG = False
ALLOWED_HOSTS = [origin.hostname]
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT = not TEST
SECURE_HSTS_SECONDS = 0 if TEST else 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_PRELOAD = False
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_AGE = 86400
if env.get("FLOW_TRUST_EDGE") == "1" and not TEST:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
DATA_UPLOAD_MAX_MEMORY_SIZE = 1048576
FILE_UPLOAD_HANDLERS = []
from .oauth_config import OAUTH2_PROVIDER
OAUTH2_PROVIDER_GRANT_MODEL = "oauth2_provider.Grant"
OAUTH2_PROVIDER_APPLICATION_MODEL = "oauth2_provider.Application"
ACCOUNT_ADAPTER = "saas.adapter.Registration"
SOCIALACCOUNT_ADAPTER = "saas.adapter.Social"
ROOT_URLCONF = "saas.urls"
WSGI_APPLICATION = "saas.wsgi.application"
STATIC_URL = "/static/"
STATIC_ROOT = env.get("FLOW_STATIC", "/srv/static")
USE_TZ = USE_I18N = True
TIME_ZONE = "UTC"
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("ar", "Arabic")]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql", "NAME": env.get("PGDATABASE", "flowstack"),
    "HOST": env.get("PGHOST", "db"), "USER": env.get("PGUSER", "flowstack"),
    "PASSWORD": env.get("PGPASSWORD", ""), "PORT": env.get("PGPORT", "5432"),
    "CONN_MAX_AGE": 30, "CONN_HEALTH_CHECKS": True,
}}
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "django.contrib.staticfiles", "django.forms",
    "saas", "allauth", "allauth.account", "allauth.socialaccount",
    "allauth.socialaccount.providers.google", "allauth.mfa", "allauth.usersessions",
    "oauth2_provider",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware", "saas.locale.Language",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "allauth.usersessions.middleware.UserSessionsMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
              "OPTIONS": {"context_processors": [
                  "django.template.context_processors.request",
                  "django.template.context_processors.i18n",
                  "django.contrib.auth.context_processors.auth",
                  "django.contrib.messages.context_processors.messages",
              ]}}]
LOGIN_REDIRECT_URL = "/app/"
LOGIN_URL = "/accounts/login/"
ACCOUNT_LOGOUT_REDIRECT_URL = "/"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_SUBJECT_PREFIX = "[Flowstack] "
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https"
ACCOUNT_REAUTHENTICATION_REQUIRED = True
USERSESSIONS_TRACK_ACTIVITY = True
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend", "allauth.account.auth_backends.AuthenticationBackend"
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name}
    for name in ("UserAttributeSimilarityValidator", "MinimumLengthValidator",
                 "CommonPasswordValidator", "NumericPasswordValidator")
]
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]
SOCIALACCOUNT_PROVIDERS = {}
if not TEST and env.get("FLOW_GOOGLE_ID") and env.get("FLOW_GOOGLE_SECRET"):
    SOCIALACCOUNT_PROVIDERS["google"] = {"APP": {
        "client_id": env["FLOW_GOOGLE_ID"], "secret": env["FLOW_GOOGLE_SECRET"],
    }}
DEFAULT_FROM_EMAIL = "no-reply" + "@" + "flowstack.invalid"
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
if not TEST and env.get("FLOW_MAIL_SINK") == "mailpit":
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST, EMAIL_PORT, EMAIL_TIMEOUT = "mailpit", 1025, 8
FLOW_PUBLIC_DATA = not TEST and env.get("FLOW_PUBLIC_DATA") == "1"
FLOW_ERASURE_LOG = None if TEST else env.get("FLOW_ERASURE_LOG")
