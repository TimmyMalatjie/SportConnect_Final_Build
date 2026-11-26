"""Encrypted model fields backed by Fernet symmetric encryption.

The key is read from ``settings.SPORTCONNECT_FERNET_KEY``. When unset, a
stable key is derived from ``settings.SECRET_KEY`` so local development works
without extra configuration; production should set an explicit key.
"""

import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models

logger = logging.getLogger("sportconnect.core")

_fernet = None


def _get_fernet():
    global _fernet
    if _fernet is None:
        key = getattr(settings, "SPORTCONNECT_FERNET_KEY", "") or ""
        if not key:
            digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
            key = base64.urlsafe_b64encode(digest).decode()
            logger.warning(
                "SPORTCONNECT_FERNET_KEY not set; deriving Fernet key from SECRET_KEY"
            )
        elif isinstance(key, str) and not key.startswith("gAAAA"):
            digest = hashlib.sha256(key.encode()).digest()
            key = base64.urlsafe_b64encode(digest).decode()
        _fernet = Fernet(key.encode() if isinstance(key, str) else key)
    return _fernet


def _encrypt(value):
    if value in (None, ""):
        return value
    token = _get_fernet().encrypt(value.encode())
    return token.decode()


def _decrypt(value):
    if value in (None, ""):
        return value
    try:
        return _get_fernet().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError):
        # Legacy plaintext value (pre-encryption rows)
        return value


class EncryptedTextField(models.TextField):
    """TextField that transparently encrypts at rest.

    Values are encrypted on write and decrypted on read; existing plaintext
    rows continue to read correctly and are re-encrypted on next save.
    """

    description = "Encrypted text"

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value in (None, ""):
            return value
        # If the value looks already-encrypted (e.g. assigned from DB), don't
        # double-encrypt. from_db_value already decrypts, so a plaintext-looking
        # value here is plaintext.
        return _encrypt(value)

    def from_db_value(self, value, expression, connection):
        if value in (None, ""):
            return value
        return _decrypt(value)

    def value_to_string(self, obj):
        return self.value_from_object(obj) or ""
