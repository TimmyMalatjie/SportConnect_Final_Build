import os

os.environ.setdefault("SPORTCONNECT_DEBUG", "0")

from config.settings.base import *  # noqa: F401, F403

DEBUG = False

ALLOWED_HOSTS = [
    h for h in os.environ.get("SPORTCONNECT_ALLOWED_HOSTS", "").split(",") if h
]

if not SECRET_KEY or SECRET_KEY == "change-me-to-a-long-random-string":  # noqa: F405
    raise RuntimeError("SPORTCONNECT_SECRET_KEY must be set for production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# Media and private files must never be served publicly in production.
PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"  # noqa: F405

# Compressed, hashed static assets via WhiteNoise.
MIDDLEWARE.insert(  # noqa: F405
    MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,  # noqa: F405
    "whitenoise.middleware.WhiteNoiseMiddleware",
)
STORAGES = dict(globals().get("STORAGES") or {})  # noqa: F405
STORAGES["staticfiles"] = {
    "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
}

# Optional error tracking — set SPORTCONNECT_SENTRY_DSN to enable.
SENTRY_DSN = os.environ.get("SPORTCONNECT_SENTRY_DSN", "")
if SENTRY_DSN:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.django import DjangoIntegration

        sentry_sdk.init(
            dsn=SENTRY_DSN,
            integrations=[DjangoIntegration()],
            traces_sample_rate=0.1,
            send_default_pii=False,
        )
    except ImportError:
        pass
