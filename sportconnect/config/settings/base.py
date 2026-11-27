import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    SPORTCONNECT_DEBUG=(bool, False),
    SPORTCONNECT_SECURE_SSL_REDIRECT=(bool, False),
    SPORTCONNECT_SECURE_HSTS_SECONDS=(int, 0),
    SPORTCONNECT_SESSION_COOKIE_SECURE=(bool, False),
    SPORTCONNECT_CSRF_COOKIE_SECURE=(bool, False),
    SPORTCONNECT_CELERY_EAGER=(bool, False),
    SPORTCONNECT_CELERY_TASK_TIME_LIMIT=(int, 600),
    SPORTCONNECT_GOOGLE_CALENDAR=(bool, False),
    SPORTCONNECT_S3_BUCKET=(str, ""),
    SPORTCONNECT_S3_MEDIA_URL=(str, ""),
    SPORTCONNECT_CDN_BASE_URL=(str, ""),
    SPORTCONNECT_ADSENSE_CLIENT=(str, ""),
    SPORTCONNECT_ADSENSE_SLOT=(str, ""),
    SPORTCONNECT_PAYMENT_PROVIDER=(str, "stub"),
    SPORTCONNECT_PAYFAST_SANDBOX=(bool, True),
    SPORTCONNECT_PAYFAST_VALIDATE_ITN=(bool, True),
    SPORTCONNECT_OZOW_SITE_CODE=(str, ""),
    SPORTCONNECT_OZOW_SANDBOX=(bool, True),
    SPORTCONNECT_BOOKING_PAYMENT_MODE=(str, "pay_later"),
    SPORTCONNECT_SUBSCRIPTION_AUTO_RENEW=(bool, False),
    SPORTCONNECT_SA_VAT_RATE_PERCENT=(float, 15.0),
    SPORTCONNECT_PLATFORM_COMMISSION_RATE_PERCENT=(float, 0.0),
    SPORTCONNECT_STRAVA_WEBHOOK_VERIFY_TOKEN=(str, ""),
    SPORTCONNECT_WEATHER_PROVIDER=(str, "open_meteo"),
    SPORTCONNECT_OPENWEATHER_API_KEY=(str, ""),
    SPORTCONNECT_MODERATION_AI_ENDPOINT=(str, ""),
    SPORTCONNECT_MODERATION_AI_API_KEY=(str, ""),
    SPORTCONNECT_MODERATION_AI_TIMEOUT=(int, 5),
    SPORTCONNECT_LIVEKIT_URL=(str, ""),
    SPORTCONNECT_LIVEKIT_API_KEY=(str, ""),
    SPORTCONNECT_LIVEKIT_API_SECRET=(str, ""),
    SPORTCONNECT_MUX_TOKEN_ID=(str, ""),
    SPORTCONNECT_MUX_TOKEN_SECRET=(str, ""),
    SPORTCONNECT_MUX_WEBHOOK_SECRET=(str, ""),
    SPORTCONNECT_FCM_SERVICE_ACCOUNT_FILE=(str, ""),
    SPORTCONNECT_SOFT_DELETE_RETENTION_DAYS=(int, 30),
    SPORTCONNECT_MAINTENANCE_MODE=(bool, False),
    SPORTCONNECT_FERNET_KEY=(str, ""),
    SPORTCONNECT_ALLOW_SQLITE=(bool, False),
    REDIS_URL=(str, "redis://localhost:6379/0"),
    CELERY_BROKER_URL=(str, ""),
    CELERY_RESULT_BACKEND=(str, ""),
    SPORTCONNECT_PUSH_PROVIDER=(str, "expo"),
    EMAIL_USE_TLS=(bool, False),
)

# Load .env if present (local development); real env vars always win.
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SPORTCONNECT_SECRET_KEY")
DEBUG = env("SPORTCONNECT_DEBUG")
SPORTCONNECT_MAINTENANCE_MODE = env("SPORTCONNECT_MAINTENANCE_MODE")
ALLOWED_HOSTS = [
    h for h in env("SPORTCONNECT_ALLOWED_HOSTS", default="").split(",") if h
]
SECURE_SSL_REDIRECT = env("SPORTCONNECT_SECURE_SSL_REDIRECT")
SECURE_HSTS_SECONDS = env("SPORTCONNECT_SECURE_HSTS_SECONDS")
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = SECURE_HSTS_SECONDS > 0
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
GOOGLE_MAPS_API_KEY = env("SPORTCONNECT_GOOGLE_MAPS_API_KEY", default="")
SESSION_COOKIE_SECURE = env("SPORTCONNECT_SESSION_COOKIE_SECURE")
CSRF_COOKIE_SECURE = env("SPORTCONNECT_CSRF_COOKIE_SECURE")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "channels",
    "django_filters",
    "django_celery_beat",
    # project apps
    "core",
    "accounts",
    "profiles",
    "taxonomy",
    "locations",
    "media",
    "privacy",
    "verification",
    "organizations",
    "events",
    "athletes",
    "training",
    "health",
    "wearables",
    "posts",
    "connections",
    "messaging",
    "communities",
    "teams",
    "challenges",
    "recruitment",
    "coaching",
    "payments",
    "jobs",
    "education",
    "videos",
    "music",
    "notifications",
    "discovery",
    "reputation",
    "gamification",
    "analytics",
    "moderation",
    "marketing",
    "api",
    "bookings",
    "shop",
    "releases",
    "rest_framework",
    "rest_framework_simplejwt",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.LoginWallMiddleware",
    "moderation.middleware.SuspensionCheckMiddleware",
    "accounts.middleware.AccountStateMiddleware",
    "accounts.middleware.OnboardingRequiredMiddleware",
    "core.middleware.MaintenanceModeMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "api.middleware.ApiUsageMiddleware",
]

ROOT_URLCONF = "config.urls"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": False,
    "SIGNING_KEY": SECRET_KEY,
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "TOKEN_OBTAIN_SERIALIZER": "api.v2.SportConnectTokenObtainPairSerializer",
}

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
                "notifications.context_processors.unread_notifications",
                "messaging.context_processors.pending_message_requests",
                "connections.context_processors.pending_connection_requests",
                "releases.context_processors.unread_releases",
            ],
        },
    },
]

ASGI_APPLICATION = "config.asgi.application"
WSGI_APPLICATION = "config.wsgi.application"

# DATABASE_URL env var (e.g. postgres://user:pass@host/db) wins; sqlite fallback for dev/test.
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

# Optional read replica — set DATABASE_REPLICA_URL to a Postgres
# connection string. Reads for apps in REPLICA_READ_APPS are routed
# there by core.db_routers.ReplicaReadRouter; writes always hit default.
REPLICA_URL = env("DATABASE_REPLICA_URL", default="")
if REPLICA_URL:
    DATABASES["replica"] = dj_database_url.parse(REPLICA_URL, conn_max_age=600)

# Lag-tolerant apps whose reads may hit the replica. Analytics/impressions
# are the safe default; do NOT add bookings/payments/auth/messaging.
REPLICA_READ_APPS = env.list(
    "SPORTCONNECT_REPLICA_READ_APPS", default=["analytics"]
)
DATABASE_ROUTERS = ["core.db_routers.ReplicaReadRouter"]

if (
    not DEBUG
    and not env("SPORTCONNECT_ALLOW_SQLITE")
    and "sqlite" in DATABASES["default"]["ENGINE"]
):
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "SQLite is not supported outside DEBUG. Set DATABASE_URL to a "
        "PostgreSQL (or other production) connection string."
    )

AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "discovery:feed"
LOGOUT_REDIRECT_URL = "core:home"

# Anonymous users may only reach these paths; everything else redirects to
# LOGIN_URL. Detail pages stay public for shareable links and SEO.
LOGIN_EXEMPT_URLS = [
    r"^/?$",  # public landing page
    r"^/admin/",  # Django admin has its own auth
    r"^/static/",
    r"^/media/",
    r"^/sitemap\.xml$",
    r"^/robots\.txt$",
    r"^/ads\.txt$",
    # auth flow only — security, settings, 2fa, users, onboarding stay protected
    r"^/accounts/(login|logout|signup|password-|verify-email|account-locked|account-deleted)",
    r"^/maintenance/",
    r"^/access-denied/",  # error pages must render for anyone
    # public detail pages (shareable links + SEO; sitemaps cover these)
    r"^/profiles/[^/]+/?$",
    r"^/profiles/[^/]+/embed/$",
    r"^/posts/\d+/$",
    r"^/events/[^/]+/$",
    r"^/events/[^/]+/calendar/$",  # ICS "add to calendar" for public events
    r"^/education/articles/[^/]+/$",
    # machine endpoints with their own auth/signature checks
    r"^/api/",
    r"^/payments/payfast/itn/",
    r"^/wearables/webhook/",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Argon2 first (memory-hard); PBKDF2 kept as fallback so existing hashes verify
# and are transparently upgraded on next login.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

LANGUAGE_CODE = "en-za"
TIME_ZONE = "Africa/Johannesburg"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
# Public uploads live inside the media app package to avoid a folder-name clash.
MEDIA_ROOT = BASE_DIR / "media" / "public"

PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"

# ---------------------------------------------------------------------------
# Cache — Redis so API rate limits and shared keys work across processes.
# ---------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

# Object storage (S3-compatible) — enabled when SPORTCONNECT_S3_BUCKET is set.
# Private verification documents always use PrivateMediaStorage (see core/storage.py)
# and are delivered through authorised views, never via public URLs.
S3_BUCKET = env("SPORTCONNECT_S3_BUCKET")
if S3_BUCKET:
    AWS_STORAGE_BUCKET_NAME = S3_BUCKET
    AWS_S3_REGION_NAME = env("AWS_S3_REGION_NAME", default="af-south-1")
    AWS_ACCESS_KEY_ID = env("AWS_ACCESS_KEY_ID", default="")
    AWS_SECRET_ACCESS_KEY = env("AWS_SECRET_ACCESS_KEY", default="")
    AWS_S3_ENDPOINT_URL = env("AWS_S3_ENDPOINT_URL", default="")
    AWS_DEFAULT_ACL = "public-read"
    AWS_QUERYSTRING_AUTH = False
    MEDIA_URL = env(
        "SPORTCONNECT_S3_MEDIA_URL",
        default=f"https://{S3_BUCKET}.s3.{AWS_S3_REGION_NAME}.amazonaws.com/",
    )
    STORAGES = {
        "default": {
            "BACKEND": (
                "media.storage.CDNS3Storage"
                if env("SPORTCONNECT_CDN_BASE_URL", default="")
                else "storages.backends.s3boto3.S3Boto3Storage"
            ),
            "OPTIONS": {
                "location": "media",
                "default_acl": "public-read",
                "querystring_auth": False,
            },
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
        # Private files (verification documents etc.): private ACL, served
        # only through authorised views or short-lived presigned URLs.
        "private": {
            "BACKEND": "storages.backends.s3boto3.S3Boto3Storage",
            "OPTIONS": {
                "bucket_name": AWS_STORAGE_BUCKET_NAME,
                "location": "private",
                "default_acl": "private",
                "querystring_auth": True,
                "file_overwrite": False,
            },
        },
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
        "private": {
            "BACKEND": "core.storage.PrivateMediaStorage",
        },
    }

# Google AdSense (leave empty to disable all AdSense output)
ADSENSE_CLIENT = env("SPORTCONNECT_ADSENSE_CLIENT")
ADSENSE_SLOT = env("SPORTCONNECT_ADSENSE_SLOT")

# Payments — provider selection and PayFast credentials
PAYMENT_PROVIDER = env("SPORTCONNECT_PAYMENT_PROVIDER")
PAYFAST_MERCHANT_ID = env("SPORTCONNECT_PAYFAST_MERCHANT_ID", default="")
PAYFAST_MERCHANT_KEY = env("SPORTCONNECT_PAYFAST_MERCHANT_KEY", default="")
PAYFAST_PASSPHRASE = env("SPORTCONNECT_PAYFAST_PASSPHRASE", default="")
PAYFAST_SANDBOX = env("SPORTCONNECT_PAYFAST_SANDBOX")
PAYFAST_VALIDATE_ITN = env("SPORTCONNECT_PAYFAST_VALIDATE_ITN")
OZOW_SITE_CODE = env("SPORTCONNECT_OZOW_SITE_CODE", default="")
OZOW_SANDBOX = env("SPORTCONNECT_OZOW_SANDBOX")
BOOKING_PAYMENT_MODE = env("SPORTCONNECT_BOOKING_PAYMENT_MODE")
SUBSCRIPTION_AUTO_RENEW = env("SPORTCONNECT_SUBSCRIPTION_AUTO_RENEW")
SA_VAT_RATE_PERCENT = env("SPORTCONNECT_SA_VAT_RATE_PERCENT")
PLATFORM_COMMISSION_RATE_PERCENT = env(
    "SPORTCONNECT_PLATFORM_COMMISSION_RATE_PERCENT"
)

# Wearable integrations (Strava OAuth + webhook verification)
STRAVA_CLIENT_ID = env("SPORTCONNECT_STRAVA_CLIENT_ID", default="")
STRAVA_CLIENT_SECRET = env("SPORTCONNECT_STRAVA_CLIENT_SECRET", default="")
STRAVA_WEBHOOK_VERIFY_TOKEN = env("SPORTCONNECT_STRAVA_WEBHOOK_VERIFY_TOKEN")

# Weather provider for venue snapshots ("open_meteo" default, "openweathermap")
SPORTCONNECT_WEATHER_PROVIDER = env("SPORTCONNECT_WEATHER_PROVIDER")
SPORTCONNECT_OPENWEATHER_API_KEY = env("SPORTCONNECT_OPENWEATHER_API_KEY")

# Optional external AI content classifier for moderation (fail-open).
# Endpoint must accept POST {"text": ..., "scope": ...} and return
# {"action": "allow|flag|auto_hide|block", "categories": [...], "confidence": 0-1}.
MODERATION_AI_ENDPOINT = env("SPORTCONNECT_MODERATION_AI_ENDPOINT", default="")
MODERATION_AI_API_KEY = env("SPORTCONNECT_MODERATION_AI_API_KEY", default="")
MODERATION_AI_TIMEOUT = env("SPORTCONNECT_MODERATION_AI_TIMEOUT")

# Livestream providers (Phase 3). "manual" needs no credentials.
LIVEKIT_URL = env("SPORTCONNECT_LIVEKIT_URL", default="")
LIVEKIT_API_KEY = env("SPORTCONNECT_LIVEKIT_API_KEY", default="")
LIVEKIT_API_SECRET = env("SPORTCONNECT_LIVEKIT_API_SECRET", default="")
MUX_TOKEN_ID = env("SPORTCONNECT_MUX_TOKEN_ID", default="")
MUX_TOKEN_SECRET = env("SPORTCONNECT_MUX_TOKEN_SECRET", default="")
MUX_WEBHOOK_SECRET = env("SPORTCONNECT_MUX_WEBHOOK_SECRET", default="")

SOFT_DELETE_RETENTION_DAYS = env("SPORTCONNECT_SOFT_DELETE_RETENTION_DAYS")

# ---------------------------------------------------------------------------
# Async / realtime infrastructure
# ---------------------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=CELERY_BROKER_URL)
CELERY_TASK_ALWAYS_EAGER = env("SPORTCONNECT_CELERY_EAGER")
CELERY_TASK_TIME_LIMIT = env("SPORTCONNECT_CELERY_TASK_TIME_LIMIT")

from celery.schedules import crontab  # noqa: E402

CELERY_BEAT_SCHEDULE = {
    "notifications-deliver-pending": {
        "task": "notifications.tasks.deliver_notifications_task",
        "schedule": 60.0,
    },
    "notifications-daily-digests": {
        "task": "notifications.tasks.send_notification_digests_task",
        "schedule": crontab(hour=7, minute=0),
    },
    "payments-expire-subscriptions": {
        "task": "payments.tasks.expire_subscriptions_task",
        "schedule": crontab(minute=5),
    },
    "payments-charge-due-subscriptions": {
        "task": "payments.tasks.charge_due_subscriptions_task",
        "schedule": 3600.0,
    },
    "payments-generate-payouts": {
        "task": "payments.tasks.generate_payouts_task",
        "schedule": crontab(day_of_week=1, hour=5, minute=30),
    },
    "bookings-send-reminders": {
        "task": "bookings.tasks.send_booking_reminders_task",
        "schedule": crontab(minute="*/15"),
    },
    "messaging-purge-expired": {
        "task": "messaging.tasks.purge_expired_messages_task",
        "schedule": 300.0,
    },
    "jobs-expire-listings": {
        "task": "jobs.tasks.expire_job_listings_task",
        "schedule": crontab(hour=3, minute=30),
    },
    "moderation-deactivate-suspensions": {
        "task": "moderation.tasks.deactivate_expired_suspensions_task",
        "schedule": crontab(minute=15),
    },
    "media-process-jobs": {
        "task": "media.tasks.process_media_jobs_task",
        "schedule": 300.0,
    },
    "media-cleanup-stale": {
        "task": "media.tasks.cleanup_stale_media_task",
        "schedule": crontab(hour=4, minute=0),
    },
    "wearables-sync-all": {
        "task": "wearables.tasks.run_wearable_sync_task",
        "schedule": crontab(minute=20),
    },
    "wearables-process-webhooks": {
        "task": "wearables.tasks.process_webhook_events_task",
        "schedule": 300.0,
    },
    "posts-publish-scheduled": {
        "task": "posts.tasks.publish_scheduled_posts_task",
        "schedule": 300.0,
    },
    "discovery-saved-search-alerts": {
        "task": "discovery.tasks.send_saved_search_alerts_task",
        "schedule": crontab(hour=6, minute=30),
    },
    "locations-safety-advisories": {
        "task": "locations.tasks.send_safety_advisories_task",
        "schedule": crontab(hour=6, minute=0),
    },
    "locations-sync-weather": {
        "task": "locations.tasks.sync_weather_snapshots_task",
        "schedule": 1800.0,
    },
    "analytics-record-daily-metrics": {
        "task": "analytics.tasks.record_daily_metrics_task",
        "schedule": crontab(hour=1, minute=0),
    },
    "core-purge-soft-deleted": {
        "task": "core.tasks.purge_soft_deleted_task",
        "schedule": crontab(hour=2, minute=0),
    },
    "privacy-cleanup-data": {
        "task": "privacy.tasks.cleanup_privacy_data_task",
        "schedule": crontab(day_of_week="sun", hour=5, minute=0),
    },
    "api-cleanup-data": {
        "task": "api.tasks.cleanup_api_data_task",
        "schedule": crontab(day_of_week="sat", hour=5, minute=30),
    },
}

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_URL]},
    }
}

# Encryption key for EncryptedTextField (Fernet). Generate with:
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
SPORTCONNECT_FERNET_KEY = env("SPORTCONNECT_FERNET_KEY")

# Push notifications — "expo" (default), "fcm" (future), or "" to disable.
PUSH_PROVIDER = env("SPORTCONNECT_PUSH_PROVIDER")
EXPO_ACCESS_TOKEN = env("SPORTCONNECT_EXPO_ACCESS_TOKEN", default="")
# FCM HTTP v1 (used when PUSH_PROVIDER="fcm"). ACCESS_TOKEN is a short-lived
# OAuth2 token; FCM_SERVICE_ACCOUNT_FILE points at a Google service-account
# JSON key and takes precedence when set (token minted + cached automatically).
FCM_PROJECT_ID = env("SPORTCONNECT_FCM_PROJECT_ID", default="")
FCM_ACCESS_TOKEN = env("SPORTCONNECT_FCM_ACCESS_TOKEN", default="")
FCM_SERVICE_ACCOUNT_FILE = env("SPORTCONNECT_FCM_SERVICE_ACCOUNT_FILE", default="")

# Optional third-party feature flags
SPORTCONNECT_GOOGLE_CALENDAR = env.bool("SPORTCONNECT_GOOGLE_CALENDAR", default=False)
SPOTIFY_CLIENT_ID = env("SPORTCONNECT_SPOTIFY_CLIENT_ID", default="")
SPOTIFY_CLIENT_SECRET = env("SPORTCONNECT_SPOTIFY_CLIENT_SECRET", default="")

# Email (SMTP/SES via env; local.py overrides to console backend)
EMAIL_BACKEND = env(
    "EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=25)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env("EMAIL_USE_TLS")
DEFAULT_FROM_EMAIL = env(
    "DEFAULT_FROM_EMAIL", default="SportConnect <noreply@sportconnect.local>"
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
    },
    "loggers": {
        "sportconnect": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "celery": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
