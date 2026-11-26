"""Livestream provider abstraction — base class and registry."""


class BaseStreamProvider:
    name = "base"

    def create_broadcast(self, stream):
        """Provision the broadcast. Must set stream.provider_stream_id and,
        when applicable, stream.stream_url (playback) and stream.ingest_url
        (RTMPS/SRT ingest for the broadcaster)."""
        raise NotImplementedError

    def playback_url(self, stream):
        return stream.stream_url

    def verify_webhook(self, request):
        """Return True when the inbound webhook is authentic."""
        return False

    def handle_webhook(self, stream, payload):
        """Apply a provider event to the stream. Return True if state changed."""
        return False


def get_stream_provider(name):
    from . import livekit, manual, mux

    providers = {
        manual.ManualProvider.name: manual.ManualProvider,
        livekit.LiveKitProvider.name: livekit.LiveKitProvider,
        mux.MuxProvider.name: mux.MuxProvider,
    }
    cls = providers.get(name or "manual", manual.ManualProvider)
    return cls()
