"""
Django settings for Wellspring Clinic Management System.
"""

import os
from pathlib import Path

from decouple import Csv, config

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
# This MUST be set via environment variable in production
SECRET_KEY = config("SECRET_KEY")  # No default - MUST be set in .env

# FIELD_ENCRYPTION_KEY for django-encrypted-model-fields.
# SECURITY: No default — this key decrypts all PHI (national IDs, SOAP notes,
# diagnoses, lab results). A hardcoded default would make encryption worthless.
# Generate with:
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
FIELD_ENCRYPTION_KEY = config("FIELD_ENCRYPTION_KEY")  # MUST be set in .env

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = config("DEBUG", default=False, cast=bool)  # Default to False for safety

ALLOWED_HOSTS = config(
    "ALLOWED_HOSTS",
    default="localhost,127.0.0.1,welspring.centralindia.cloudapp.azure.com",
    cast=Csv(),
)

# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",  # For number formatting
    # Third-party apps
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",  # Enables refresh-token blacklist on logout/rotation
    "django_filters",
    "corsheaders",
    "drf_spectacular",
    "health_check",
    "health_check.db",
    "health_check.cache",
    "encrypted_model_fields",
    # Local apps
    "frontend",  # Frontend templates app
    "apps.accounts",
    "apps.patients",
    "apps.appointments",
    "apps.emr",
    "apps.billing",
    "apps.inventory",
    "apps.reports",
    "apps.communications",
    "apps.services",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # For static files
    "welspring.correlation.CorrelationIdMiddleware",  # Request correlation IDs - must be early
    "welspring.middleware.RateLimitMiddleware",  # Rate limiting - must be early
    "welspring.middleware.RequestSizeLimitMiddleware",  # Request size limiting
    # NOTE: SQL-injection protection is enforced at the serializer layer via
    # welspring.validators.StrictValidationMixin (works on JSON bodies). The old
    # blocklist middleware was removed: it never inspected JSON request bodies and
    # false-positived on legitimate clinical text. Django's ORM is parameterized.
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "welspring.middleware.PasswordExpiryMiddleware",  # Uses the messages framework — MUST come after MessageMiddleware
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "welspring.middleware.SecurityHeadersMiddleware",  # Security headers
    "welspring.middleware.AuditLoggingMiddleware",  # Audit logging - must be late
]

# Rate limiting can be disabled for testing
DISABLE_RATE_LIMITING = config("DISABLE_RATE_LIMITING", default=False, cast=bool)

ROOT_URLCONF = "welspring.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.media",
            ],
        },
    },
]

WSGI_APPLICATION = "welspring.wsgi.application"

# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

# Use SQLite for development, PostgreSQL for production
if config("DATABASE_URL", default=""):
    import dj_database_url

    DATABASES = {
        "default": dj_database_url.config(
            default=config("DATABASE_URL"),
            conn_max_age=600,
            conn_health_checks=True,
        )
    }
else:
    # No DATABASE_URL set. SQLite is fine for development, but refusing it in
    # production prevents a catastrophic footgun: silently running on an ephemeral
    # SQLite file that is wiped on every container restart (total data loss).
    if not DEBUG:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            "DATABASE_URL must be set when DEBUG=False. Refusing to start on a "
            "SQLite fallback in production to avoid silent data loss."
        )
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# Custom User Model
AUTH_USER_MODEL = "accounts.User"

# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {
            "min_length": 8,
        },
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Password expiry (90 days)
PASSWORD_EXPIRY_DAYS = 90

# Session settings
SESSION_COOKIE_AGE = config("SESSION_COOKIE_AGE", default=1800, cast=int)  # 30 minutes
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = config(
    "SESSION_COOKIE_SECURE", default=True, cast=bool
)  # Default secure
SESSION_COOKIE_SAMESITE = "Lax"

# CSRF settings
CSRF_COOKIE_SECURE = config(
    "CSRF_COOKIE_SECURE", default=True, cast=bool
)  # Default secure
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_TRUSTED_ORIGINS = config(
    "CSRF_TRUSTED_ORIGINS",
    default="http://localhost:8000,http://127.0.0.1:8000",
    cast=Csv(),
)

# Security settings (apply in all environments, with stricter settings in production)
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# Only trust the X-Forwarded-For header when running behind a trusted reverse proxy
# (nginx / load balancer). Leave False when gunicorn is exposed directly, so that
# rate-limit buckets and audit-log IPs can't be spoofed via a forged header.
USE_X_FORWARDED_FOR = config("USE_X_FORWARDED_FOR", default=False, cast=bool)

# Production-only security settings
if not DEBUG:
    SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=False, cast=bool)
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Harare"  # Zimbabwe timezone
USE_I18N = True
USE_L10N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

# Whitenoise configuration for static files
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

# Media files (User uploads)
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# File upload settings
FILE_UPLOAD_MAX_MEMORY_SIZE = config(
    "MAX_UPLOAD_SIZE", default=5242880, cast=int
)  # 5MB
DATA_UPLOAD_MAX_MEMORY_SIZE = FILE_UPLOAD_MAX_MEMORY_SIZE

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Django REST Framework settings
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    # API Versioning
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.URLPathVersioning",
    "DEFAULT_VERSION": "v1",
    "ALLOWED_VERSIONS": ["v1"],
    # Remove BrowsableAPIRenderer in production for security
    "DEFAULT_RENDERER_CLASSES": (
        [
            "rest_framework.renderers.JSONRenderer",
        ]
        if not DEBUG
        else [
            "rest_framework.renderers.JSONRenderer",
            "rest_framework.renderers.BrowsableAPIRenderer",
        ]
    ),
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "20/minute",
        "user": "100/minute",
        "login": "5/minute",
    },
    "DATETIME_FORMAT": "%Y-%m-%d %H:%M:%S",
    "DATE_FORMAT": "%Y-%m-%d",
    "EXCEPTION_HANDLER": "welspring.exception_handlers.custom_exception_handler",
}

# SimpleJWT Configuration
from datetime import timedelta

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    # Custom User uses a UUID primary key named `user_id` (not the default `id`)
    "USER_ID_FIELD": "user_id",
    "USER_ID_CLAIM": "user_id",
}

# DRF Spectacular (API Documentation) settings
SPECTACULAR_SETTINGS = {
    "TITLE": "Wellspring Clinic Management API",
    "DESCRIPTION": "Complete API documentation for Wellspring Clinic Management System",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/",
}

# CORS settings (for frontend)
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="http://localhost:3000,http://127.0.0.1:3000",
    cast=Csv(),
)
CORS_ALLOW_CREDENTIALS = True

# Celery Configuration
CELERY_BROKER_URL = config("REDIS_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = config("REDIS_URL", default="redis://localhost:6379/0")
CELERY_ACCEPT_CONTENT = ["application/json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"

# Scheduled tasks (synced into django-celery-beat's DB scheduler on startup).
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    "daily-database-backup": {
        "task": "apps.accounts.tasks.backup_database_task",
        "schedule": crontab(hour=2, minute=0),  # 02:00 daily
    },
    "daily-low-stock-check": {
        "task": "apps.inventory.tasks.check_low_stock_alerts",
        "schedule": crontab(hour=6, minute=0),  # 06:00 daily
    },
    "daily-expiry-check": {
        "task": "apps.inventory.tasks.check_expiring_batches",
        "schedule": crontab(hour=6, minute=15),  # 06:15 daily
    },
}

# Cache Configuration
# Use dummy cache for development, Redis for production
if DEBUG:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "unique-snowflake",
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": config("REDIS_URL", default="redis://localhost:6379/1"),
            "KEY_PREFIX": "welspring",
            "TIMEOUT": 300,  # 5 minutes default
        }
    }

# Email Configuration
EMAIL_BACKEND = config(
    "EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = config("EMAIL_HOST", default="smtp.gmail.com")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
DEFAULT_FROM_EMAIL = config(
    "DEFAULT_FROM_EMAIL", default="noreply@welspringclinic.co.zw"
)

# SMS Configuration (Africa's Talking)
AT_USERNAME = config("AT_USERNAME", default="sandbox")
AT_API_KEY = config("AT_API_KEY", default="")
AT_SENDER_ID = config("AT_SENDER_ID", default="WELSPRING")
SMS_ENABLED = config("SMS_ENABLED", default=True, cast=bool)
SMS_DAILY_LIMIT = config("SMS_DAILY_LIMIT", default=1000, cast=int)

# Paynow Configuration
PAYNOW_INTEGRATION_ID = config("PAYNOW_INTEGRATION_ID", default="")
PAYNOW_INTEGRATION_KEY = config("PAYNOW_INTEGRATION_KEY", default="")
PAYNOW_RETURN_URL = config(
    "PAYNOW_RETURN_URL", default="http://localhost:8000/payments/return/"
)
PAYNOW_RESULT_URL = config(
    "PAYNOW_RESULT_URL", default="http://localhost:8000/payments/webhook/"
)

# Clinic / Invoice details (shown on printed invoices). Configure per deployment in .env.
# Defaults are Zimbabwe-oriented (the clinic's operating jurisdiction); private
# clinics in Zimbabwe commonly bill in USD.
CLINIC_NAME = config("CLINIC_NAME", default="WelSpring Medical Centre")
CLINIC_TAGLINE = config("CLINIC_TAGLINE", default="Quality Healthcare for Everyone")
CLINIC_PHONE = config("CLINIC_PHONE", default="+263 24 2123456")
CLINIC_EMAIL = config("CLINIC_EMAIL", default="billing@welspringclinic.co.zw")
CLINIC_VAT_NO = config("CLINIC_VAT_NO", default="")  # ZIMRA VAT / BP number
CLINIC_BANK_DETAILS = config(
    "CLINIC_BANK_DETAILS", default=""
)  # e.g. "CBZ | Acc: 1234567890 | Branch: ..."
CLINIC_CURRENCY_SYMBOL = config("CLINIC_CURRENCY_SYMBOL", default="US$")

# Logging Configuration
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} [{correlation_id}] {module} {process:d} {thread:d} {message}",
            "style": "{",
        },
        "simple": {
            "format": "{levelname} [{correlation_id}] {message}",
            "style": "{",
        },
        "json": {
            "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
            "format": "%(asctime)s %(name)s %(levelname)s %(correlation_id)s %(message)s %(pathname)s %(lineno)d",
        },
    },
    "filters": {
        "require_debug_true": {
            "()": "django.utils.log.RequireDebugTrue",
        },
        "correlation_id": {
            "()": "welspring.correlation.CorrelationIdFilter",
        },
        "redact_phi": {
            "()": "welspring.logging_filters.RedactPHIFilter",
        },
    },
    "handlers": {
        "console": {
            "level": "INFO",
            "class": "logging.StreamHandler",
            "formatter": "simple",
            "filters": ["correlation_id", "redact_phi"],
        },
        "file": {
            "level": "INFO",
            "class": "logging.handlers.RotatingFileHandler",
            "filename": BASE_DIR / "logs" / "welspring.log",
            "maxBytes": 1024 * 1024 * 15,  # 15MB
            "backupCount": 10,
            "formatter": "json" if not DEBUG else "verbose",
            "filters": ["correlation_id", "redact_phi"],
        },
    },
    "root": {
        "handlers": ["console", "file"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": ["console", "file"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console", "file"],
            "level": "ERROR",
            "propagate": False,
        },
        "welspring": {
            "handlers": ["console", "file"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

# Create logs directory if it doesn't exist
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

# Backup Configuration
BACKUP_DIR = config("BACKUP_DIR", default=str(BASE_DIR / "backups"))
BACKUP_RETENTION_DAYS = config("BACKUP_RETENTION_DAYS", default=30, cast=int)

# Create backups directory if it doesn't exist
Path(BACKUP_DIR).mkdir(exist_ok=True)

# Sentry Configuration (Error Monitoring - Optional)
SENTRY_DSN = config("SENTRY_DSN", default="")
if SENTRY_DSN and not DEBUG:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[DjangoIntegration()],
        traces_sample_rate=0.1,
        send_default_pii=False,
        environment="production" if not DEBUG else "development",
    )
