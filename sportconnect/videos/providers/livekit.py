import json
import logging

from django.conf import settings
from django.utils import timezone

from .base import BaseStreamProvider

logger = logging.getLogger("sportconnect.videos")


def livekit_settings():
    return {
        "url": getattr(settings, "LIVEKIT_URL", ""),
        "api_key": getattr(settings, "LIVEKIT_API_KEY", ""),
        "api_secret": getattr(settings, "LIVEKIT_API_SECRET", ""),
    }


def livekit_configured():
    return all(livekit_settings().values())


def _b64url(data: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _sign_jwt(payload: dict, secret: str) -> str:
    """Minimal HS256 JWT — avoids a hard dependency on PyJWT."""
    import hashlib
    import hmac
    import json
    import time as _time

    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64url(json.dumps(payload).encode())
    signing_input = f"{header}.{body}".encode()
    signature = _b64url(
        hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    )
    return f"{header}.{body}.{signature}"


def mint_access_token(identity, name="", video_grants=None, ttl=3600):
    """Mint a LiveKit access-token JWT for a participant."""
    import time

    cfg = livekit_settings()
    if not all(cfg.values()):
        raise RuntimeError("LiveKit is not configured.")
    now = int(time.time())
    payload = {
        "iss": cfg["api_key"],
        "sub": str(identity),
        "name": name or str(identity),
        "nbf": now - 10,
        "exp": now + ttl,
        "video": video_grants or {"roomJoin": True},
    }
    return _sign_jwt(payload, cfg["api_secret"])


class LiveKitProvider(BaseStreamProvider):
    """LiveKit Cloud provider.

    Requires ``LIVEKIT_URL``, ``LIVEKIT_API_KEY`` and ``LIVEKIT_API_SECRET``.
    Uses the LiveKit Server API (access-token JWT) over plain HTTPS — no
    extra dependency. Webhooks are verified with the same JWT mechanism
    used for room/participant tokens when ``LIVEKIT_WEBHOOK_SECRET`` is set.
    """

    name = "livekit"

    def _settings(self):
        return {
            "url": getattr(settings, "LIVEKIT_URL", ""),
            "api_key": getattr(settings, "LIVEKIT_API_KEY", ""),
            "api_secret": getattr(settings, "LIVEKIT_API_SECRET", ""),
        }

    def _configured(self):
        cfg = self._settings()
        return all(cfg.values())

    def _access_token(self):
        """Mint a short-lived LiveKit access token (video grant, room create)."""
        return mint_access_token(
            identity="sportconnect-server",
            name="SportConnect",
            video_grants={"roomCreate": True, "roomAdmin": True, "room": "*"},
            ttl=600,
        )

    def create_broadcast(self, stream):
        if not self._configured():
            raise RuntimeError(
                "LiveKit is not configured (LIVEKIT_URL/API_KEY/API_SECRET)."
            )
        import requests

        cfg = self._settings()
        room_name = f"sc-stream-{stream.pk}"
        response = requests.post(
            f"{cfg['url'].rstrip('/')}/twirp/livekit.RoomService/CreateRoom",
            json={"name": room_name, "emptyTimeout": 600, "maxParticipants": 0},
            headers={
                "Authorization": f"Bearer {self._access_token()}",
                "Content-Type": "application/json",
            },
            timeout=15,
        )
        response.raise_for_status()
        stream.provider_stream_id = room_name
        stream.ingest_url = f"{cfg['url'].rstrip('/')}/rtc?room={room_name}"
        # Playback uses the same URL with a per-viewer token minted on demand.
        stream.stream_url = f"{cfg['url'].rstrip('/')}/rtc?room={room_name}"
        stream.save(
            update_fields=[
                "provider_stream_id", "ingest_url", "stream_url", "updated_at"
            ]
        )
        return stream

    def playback_url(self, stream):
        """Playback requires a per-user token; return the room URL and let the
        watch view mint tokens via ``create_viewer_token``."""
        return stream.stream_url

    def create_viewer_token(self, stream, identity, name=""):
        return mint_access_token(
            identity=identity,
            name=name,
            video_grants={
                "room": stream.provider_stream_id,
                "roomJoin": True,
                "canPublish": False,
                "canSubscribe": True,
            },
        )

    def verify_webhook(self, request):
        # LiveKit webhook auth uses an Authorization bearer JWT signed with
        # the API secret; verify signature + expiry without extra deps.
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return False
        token = auth.split(" ", 1)[1]
        try:
            import base64
            import hashlib
            import hmac
            import json
            import time as _time

            parts = token.split(".")
            if len(parts) != 3:
                return False
            signing_input = f"{parts[0]}.{parts[1]}".encode()
            expected = _b64url(
                hmac.new(
                    livekit_settings()["api_secret"].encode(),
                    signing_input,
                    hashlib.sha256,
                ).digest()
            )
            if not hmac.compare_digest(expected, parts[2]):
                return False
            payload = json.loads(
                base64.urlsafe_b64decode(parts[1] + "==")
            )
            return _time.time() < payload.get("exp", 0)
        except Exception:
            logger.warning("LiveKit webhook verification failed")
            return False

    def handle_webhook(self, stream, payload):
        from ..models import LiveStream

        event = payload.get("event") or ""
        room = (payload.get("room") or {}).get("name", "")
        if room and room != stream.provider_stream_id:
            return False
        if event == "room_started" and stream.status == LiveStream.Status.SCHEDULED:
            from ..services import start_livestream

            start_livestream(stream)
            return True
        if event == "room_finished" and stream.status == LiveStream.Status.LIVE:
            from ..services import end_livestream

            end_livestream(stream)
            return True
        if event == "ingress_started" and stream.status == LiveStream.Status.SCHEDULED:
            stream.status = LiveStream.Status.LIVE
            stream.started_at = timezone.now()
            stream.save(update_fields=["status", "started_at", "updated_at"])
            return True
        if event == "egress_ended":
            info = payload.get("egress_info") or {}
            location = ""
            for result in info.get("file_results") or []:
                location = result.get("filename") or result.get("location") or ""
                if location:
                    break
            if not location:
                for segment in info.get("segments") or []:
                    location = (
                        segment.get("filename")
                        or segment.get("playlist")
                        or ""
                    )
                    if location:
                        break
            if not location:
                return False
            from ..services import promote_recording_to_replay

            promote_recording_to_replay(stream, location)
            return True
        return False
