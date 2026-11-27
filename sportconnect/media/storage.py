"""Custom storage backends for media delivery."""

from django.conf import settings


try:
    from storages.backends.s3boto3 import S3Boto3Storage
except ImportError:  # pragma: no cover - storages is a hard dep in prod
    S3Boto3Storage = object


class CDNS3Storage(S3Boto3Storage):
    """S3 storage that rewrites public URLs through a CDN base URL.

    Active only when ``SPORTCONNECT_CDN_BASE_URL`` is set; the object key is
    unchanged so presigned/confirm flows keep working.
    """

    def url(self, name, parameters=None):
        base = getattr(settings, "SPORTCONNECT_CDN_BASE_URL", "") or ""
        if base:
            from .services import _storage_object_key

            return f"{base.rstrip('/')}/{_storage_object_key(name)}"
        return super().url(name, parameters)
