from .base import BaseStreamProvider


class ManualProvider(BaseStreamProvider):
    """No managed provider — the host pastes an external stream/embed URL."""

    name = "manual"

    def create_broadcast(self, stream):
        # Nothing to provision; stream_url is supplied by the host.
        return stream

    def verify_webhook(self, request):
        return False
