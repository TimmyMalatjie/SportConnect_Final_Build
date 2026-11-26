"""Encrypt existing plaintext 2FA secrets at rest."""

import base64
import hashlib

from cryptography.fernet import Fernet
from django.conf import settings
from django.db import migrations


def _fernet():
    key = getattr(settings, "SPORTCONNECT_FERNET_KEY", "") or ""
    if not key:
        digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        key = base64.urlsafe_b64encode(digest).decode()
    elif not key.startswith("gAAAA"):
        digest = hashlib.sha256(key.encode()).digest()
        key = base64.urlsafe_b64encode(digest).decode()
    return Fernet(key.encode())


def encrypt_secrets(apps, schema_editor):
    TwoFactorDevice = apps.get_model("accounts", "TwoFactorDevice")
    fernet = _fernet()
    for device in TwoFactorDevice.objects.all():
        value = device.secret
        if value and not value.startswith("gAAAA"):
            device.secret = fernet.encrypt(value.encode()).decode()
            device.save(update_fields=["secret", "updated_at"])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0005_alter_twofactordevice_secret"),
    ]

    operations = [
        migrations.RunPython(encrypt_secrets, noop),
    ]
