from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateMediaStorage(FileSystemStorage):
    """Storage rooted at PRIVATE_MEDIA_ROOT with no public base URL.

    Files stored here can never be served through MEDIA_URL; they must be
    delivered through an authorised view instead.
    """

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("location", settings.PRIVATE_MEDIA_ROOT)
        kwargs.setdefault("base_url", None)
        super().__init__(*args, **kwargs)


private_media_storage = PrivateMediaStorage()
