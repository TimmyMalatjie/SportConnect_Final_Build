import logging

from django.conf import settings
from django.utils import timezone

from .base import BaseStreamProvider

logger = logging.getLogger("sportconnect.videos")


class MuxProvider(BaseStreamProvider):
    """Mux provider for hosted live streams + automatic recordings.

    Requires ``MUX_TOKEN_ID`` and ``MUX_TOKEN_SECRET``. Uses Mux's REST API
    (HTTP basic auth). Webhooks are Mux-signed; verification uses the
    configured ``MUX_WEBHOOK_SECRET`` when present (Mux signs with a
    timestamped HMAC — full svix verification can be layered on later).
    """

    name = "mux"

    def _auth(self):
        token_id = getattr(settings, "MUX_TOKEN_ID", "")
        token_secret = getattr(settings, "MUX_TOKEN_SECRET", "")
        if not (token_id and token_secret):
            raise RuntimeError("Mux is not configured (MUX_TOKEN_ID/SECRET).")
        return (token_id, token_secret)

    def create_broadcast(self, stream):
        import requests

        response = requests.post(
            "https://api.mux.com/video/v1/live-streams",
            auth=self._auth(),
            json={
                "playback_policy": ["public"],
                "new_asset_settings": {"playback_policy": ["public"]},
                "latency_mode": "low",
                "reconnect_window": 60,
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json().get("data", {})
        stream.provider_stream_id = data.get("id", "")
        stream.stream_url = (data.get("playback_ids") or [{}])[0].get(
            "id", ""
        )
        stream.ingest_url = data.get("rtmps", {}).get("url", "")
        stream.save(
            update_fields=[
                "provider_stream_id", "ingest_url", "stream_url", "updated_at"
            ]
        )
        return stream

    def playback_url(self, stream):
        if stream.stream_url:
            return f"https://stream.mux.com/{stream.stream_url}.m3u8"
        return stream.stream_url

    def verify_webhook(self, request):
        secret = getattr(settings, "MUX_WEBHOOK_SECRET", "")
        if not secret:
            # Without a secret we cannot authenticate the webhook; reject.
            return False
        # Mux delivers Standard Webhooks (svix): verify mux-signature header.
        import base64
        import hashlib
        import hmac
        import time

        header = request.headers.get("mux-signature", "")
        try:
            parts = dict(
                p.split("=", 1) for p in header.split(",") if "=" in p
            )
            timestamp = parts.get("t", "")
            signatures = parts.get("v1", "").split()
        except Exception:
            return False
        if not timestamp or abs(time.time() - int(timestamp)) > 300:
            return False
        body = request.body.decode("utf-8", errors="replace")
        signed = f"{timestamp}.{body}".encode()
        expected = base64.b64encode(
            hmac.new(secret.encode(), signed, hashlib.sha256).digest()
        ).decode()
        return any(hmac.compare_digest(expected, sig) for sig in signatures)

    def handle_webhook(self, stream, payload):
        from ..models import LiveStream

        data = payload.get("data", {})
        stream_id = data.get("id") or (data.get("livestream_id") or "")
        if stream_id and stream_id != stream.provider_stream_id:
            # Mux webhook payloads for live streams carry the live stream id.
            return False
        event_type = payload.get("type", "")
        if event_type == "video.live_stream.active" and stream.status in {
            LiveStream.Status.SCHEDULED,
            LiveStream.Status.ENDED,
        }:
            stream.status = LiveStream.Status.LIVE
            stream.started_at = stream.started_at or timezone.now()
            stream.save(update_fields=["status", "started_at", "updated_at"])
            return True
        if event_type == "video.live_stream.idle" and stream.status == LiveStream.Status.LIVE:
            from ..services import end_livestream

            end_livestream(stream)
            return True
        if event_type == "video.asset.ready":
            playback_id = data.get("playback_ids", [{}])[0].get("id")
            logger.info(
                "mux replay asset %s ready for stream %s", playback_id, stream.pk
            )
            if playback_id:
                from ..services import promote_recording_to_replay

                promote_recording_to_replay(
                    stream, f"https://stream.mux.com/{playback_id}.m3u8"
                )
            return True
        return False
