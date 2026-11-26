from config.settings.base import *  # noqa: F401, F403

DEBUG = True

# Plain-text logs for local development (base.py uses JSON).
LOGGING["formatters"] = {
    "plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}
}
for _handler in LOGGING["handlers"].values():
    _handler["formatter"] = "plain"

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
