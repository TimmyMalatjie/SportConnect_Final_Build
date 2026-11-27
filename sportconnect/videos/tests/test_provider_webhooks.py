import base64
import hashlib
import hmac
import json
import time

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings

from videos.models import LiveStream
from videos.providers.livekit import LiveKitProvider
from videos.providers.mux import MuxProvider
from videos.services import create_livestream

User = get_user_model()


def _mux_signature(secret, body, timestamp=None):
    timestamp = timestamp or str(int(time.time()))
    signed = f"{timestamp}.{body}".encode()
    digest = hmac.new(secret.encode(), signed, hashlib.sha256).digest()
    sig = base64.b64encode(digest).decode()
    return f"t={timestamp},v1={sig}", body


class MuxWebhookVerificationTests(TestCase):
    def setUp(self):
        self.rf = RequestFactory()
        self.provider = MuxProvider()

    def _request(self, body, signature=""):
        return self.rf.post(
            "/videos/streams/webhook/mux/",
            data=body,
            content_type="application/json",
            HTTP_MUX_SIGNATURE=signature,
        )

    @override_settings(MUX_WEBHOOK_SECRET="whsec_test")
    def test_valid_signature_accepted(self):
        body = json.dumps({"type": "video.live_stream.active", "data": {}})
        sig, raw = _mux_signature("whsec_test", body)
        request = self._request(raw, sig)
        self.assertTrue(self.provider.verify_webhook(request))

    @override_settings(MUX_WEBHOOK_SECRET="whsec_test")
    def test_bad_signature_rejected(self):
        body = json.dumps({"type": "video.live_stream.active", "data": {}})
        sig, raw = _mux_signature("wrong-secret", body)
        request = self._request(raw, sig)
        self.assertFalse(self.provider.verify_webhook(request))

    @override_settings(MUX_WEBHOOK_SECRET="whsec_test")
    def test_stale_timestamp_rejected(self):
        body = json.dumps({"type": "x", "data": {}})
        sig, raw = _mux_signature(
            "whsec_test", body, timestamp=str(int(time.time()) - 600)
        )
        request = self._request(raw, sig)
        self.assertFalse(self.provider.verify_webhook(request))

    @override_settings(MUX_WEBHOOK_SECRET="")
    def test_missing_secret_rejects_everything(self):
        body = json.dumps({"type": "x", "data": {}})
        sig, raw = _mux_signature("anything", body)
        request = self._request(raw, sig)
        self.assertFalse(self.provider.verify_webhook(request))


class MuxWebhookHandlingTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(username="mux_host", password="x")
        self.stream = create_livestream(
            self.host,
            title="Mux stream",
            provider=LiveStream.Provider.MUX,
            provider_stream_id="live_123",
        )
        self.provider = MuxProvider()

    def test_active_event_marks_stream_live(self):
        payload = {
            "type": "video.live_stream.active",
            "data": {"id": "live_123"},
        }
        self.assertTrue(self.provider.handle_webhook(self.stream, payload))
        self.stream.refresh_from_db()
        self.assertEqual(self.stream.status, LiveStream.Status.LIVE)
        self.assertIsNotNone(self.stream.started_at)

    def test_asset_ready_promotes_recording(self):
        payload = {
            "type": "video.asset.ready",
            "data": {
                "id": "live_123",
                "playback_ids": [{"id": "pb_abc"}],
            },
        }
        self.assertTrue(self.provider.handle_webhook(self.stream, payload))
        self.stream.refresh_from_db()
        self.assertEqual(
            self.stream.recording_url,
            "https://stream.mux.com/pb_abc.m3u8",
        )
        self.assertIsNotNone(self.stream.replay_video_id)

    def test_mismatched_stream_id_ignored(self):
        payload = {
            "type": "video.live_stream.active",
            "data": {"id": "live_other"},
        }
        self.assertFalse(self.provider.handle_webhook(self.stream, payload))


class LiveKitEgressTests(TestCase):
    def setUp(self):
        self.host = User.objects.create_user(username="lk_host", password="x")
        self.stream = create_livestream(
            self.host,
            title="LK stream",
            provider=LiveStream.Provider.LIVEKIT,
            provider_stream_id="room-1",
        )
        self.provider = LiveKitProvider()

    def test_egress_ended_promotes_recording(self):
        payload = {
            "event": "egress_ended",
            "room": {"name": "room-1"},
            "egress_info": {
                "file_results": [
                    {"filename": "https://cdn.example.com/rec.mp4"}
                ]
            },
        }
        self.assertTrue(self.provider.handle_webhook(self.stream, payload))
        self.stream.refresh_from_db()
        self.assertEqual(
            self.stream.recording_url, "https://cdn.example.com/rec.mp4"
        )
        self.assertIsNotNone(self.stream.replay_video_id)

    def test_egress_without_file_results_noop(self):
        payload = {
            "event": "egress_ended",
            "room": {"name": "room-1"},
            "egress_info": {},
        }
        self.assertFalse(self.provider.handle_webhook(self.stream, payload))
        self.stream.refresh_from_db()
        self.assertEqual(self.stream.recording_url, "")
