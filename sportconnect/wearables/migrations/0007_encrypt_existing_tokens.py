"""Encrypt existing plaintext wearable tokens at rest."""

from django.db import migrations


def encrypt_tokens(apps, schema_editor):
    WearableConnection = apps.get_model("wearables", "WearableConnection")
    for connection in WearableConnection.objects.exclude(access_token=""):
        for field in ("access_token", "refresh_token"):
            value = getattr(connection, field)
            if value:
                # Historical model uses plain TextField; encrypt manually.
                from cryptography.fernet import Fernet
                import base64, hashlib
                from django.conf import settings
                key = getattr(settings, "SPORTCONNECT_FERNET_KEY", "") or ""
                if not key:
                    digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
                    key = base64.urlsafe_b64encode(digest).decode()
                elif not key.startswith("gAAAA"):
                    digest = hashlib.sha256(key.encode()).digest()
                    key = base64.urlsafe_b64encode(digest).decode()
                token = Fernet(key.encode()).encrypt(value.encode()).decode()
                # Only write if the stored value differs (not already encrypted)
                if not value.startswith("gAAAA"):
                    setattr(connection, field, token)
        connection.save(update_fields=["access_token", "refresh_token", "updated_at"])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("wearables", "0006_alter_wearableconnection_access_token_and_more"),
    ]

    operations = [
        migrations.RunPython(encrypt_tokens, noop),
    ]
