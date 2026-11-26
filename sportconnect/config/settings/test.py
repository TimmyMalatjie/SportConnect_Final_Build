import os

os.environ.setdefault("SPORTCONNECT_SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("SPORTCONNECT_DEBUG", "0")
os.environ.setdefault("SPORTCONNECT_ALLOWED_HOSTS", "localhost")
os.environ.setdefault("SPORTCONNECT_ALLOW_SQLITE", "1")

from config.settings.base import *  # noqa: F401, F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Tests must not require Redis or a live broker.
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
PUSH_PROVIDER = ""
