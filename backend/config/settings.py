from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR.parent / ".env", overwrite=False)
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
INSTALLED_APPS = [
    # Unfold, avec un site d'administration à double authentification obligatoire (AUTH-08).
    "apps.core.admin_config.StaffUnfoldConfig",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "django.contrib.postgres",
    "django_celery_beat",
    "django_otp",
    "django_otp.plugins.otp_totp",
] + [
    f"apps.{name}"
    for name in (
        "core",
        "users",
        "geo",
        "communities",
        "ledger",
        "payments",
        "projects",
        "expenses",
        "events",
        "reports",
        "uploads",
        "polls",
        "ranking",
        "notifications",
        "audit",
        "parameters",
        "transparency",
    )
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.RequestLogMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ENGINE"] = "django.contrib.gis.db.backends.postgis"
DATABASES["default"]["CONN_MAX_AGE"] = 60
DATABASES["default"]["OPTIONS"] = {"connect_timeout": 5}
AUTH_USER_MODEL = "users.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
LANGUAGE_CODE = "fr"
LANGUAGES = [("fr", "Français"), ("ha", "Hausa"), ("dje", "Zarma")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REDIS_URL = env("REDIS_URL")
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}
}
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
CELERY_TASK_TRACK_STARTED = True
CELERY_WORKER_HIJACK_ROOT_LOGGER = False
CELERY_TASK_SOFT_TIME_LIMIT = 120
CELERY_TASK_TIME_LIMIT = 180
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
S3_ENDPOINT = env("S3_ENDPOINT")
S3_ACCESS_KEY = env("S3_ACCESS_KEY")
S3_SECRET_KEY = env("S3_SECRET_KEY")
S3_PRIVATE_BUCKET = env("S3_PRIVATE_BUCKET", default="ecitoyen-private")
S3_PUBLIC_BUCKET = env("S3_PUBLIC_BUCKET", default="ecitoyen-public")
MEDIA_PUBLIC_BASE_URL = env("MEDIA_PUBLIC_BASE_URL")
# B16 — « s3 » (MinIO en local, fournisseur S3 en production) ou « memory » (tests).
MEDIA_STORAGE = env("MEDIA_STORAGE", default="s3")
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "endpoint_url": S3_ENDPOINT,
            "access_key": S3_ACCESS_KEY,
            "secret_key": S3_SECRET_KEY,
            "bucket_name": S3_PRIVATE_BUCKET,
            "default_acl": None,
            "querystring_auth": True,
            "file_overwrite": False,
        },
    },
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
JWT_SECRET = env("JWT_SECRET")
OTP_PEPPER = env("OTP_PEPPER")
PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", default="mock")
# Simulateur de paiement (B6.1) : délai avant la réponse, en secondes.
PAYMENT_MOCK_DELAY_SECONDS = env.int("PAYMENT_MOCK_DELAY_SECONDS", default=5)
# Adresses publiques : liens des reçus (SMS) et adresse de notification des paiements.
APP_URL = env("APP_URL", default="http://localhost:4200").rstrip("/")
API_URL = env("API_URL", default="http://127.0.0.1:8000").rstrip("/")
SMS_PROVIDER = env("SMS_PROVIDER", default="mock")
PUSH_PROVIDER = env("PUSH_PROVIDER", default="mock")
# Les adaptateurs réels sont livrés à l'étape 15 ; aucun appel externe implicite.
if any(provider != "mock" for provider in (PAYMENT_PROVIDER, SMS_PROVIDER, PUSH_PROVIDER)):
    raise ImproperlyConfigured("Seuls les fournisseurs simulés sont disponibles à cette étape.")
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 0 if DEBUG else 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
CSRF_FAILURE_VIEW = "apps.core.errors.csrf_failure"
UNFOLD = {"SITE_TITLE": "eCitoyen Niger", "SITE_HEADER": "eCitoyen Niger"}
# B7 : back-office avec mot de passe + code TOTP ; session fermée après 2 h d'inactivité.
# Le sous-domaine dédié (B13) est réglé au déploiement (étape 15) ; ADMIN_ENABLED=false le retire.
ADMIN_ENABLED = env.bool("ADMIN_ENABLED", default=True)
SESSION_COOKIE_AGE = 2 * 60 * 60
SESSION_SAVE_EVERY_REQUEST = True
OTP_TOTP_ISSUER = "eCitoyen Niger"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"safe_json": {"()": "apps.core.logging.SafeJsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "safe_json"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django.server": {"handlers": ["console"], "level": "INFO", "propagate": False}},
}
