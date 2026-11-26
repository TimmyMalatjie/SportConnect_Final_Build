from django.contrib.auth import get_user_model
from django.test import TestCase

from wearables.models import WearableConnection, WearableSyncRun, WearableWebhookEvent

User = get_user_model()


class ThirdPartySyncTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="syncuser", password="pw")

    def test_connection_tracks_provider_and_status(self):
        conn = WearableConnection.objects.create(
            user=self.user, provider="strava", external_id="12345",
        )
        self.assertEqual(conn.provider, "strava")
        self.assertEqual(conn.status, "connected")

    def test_sync_run_records_failure_for_graceful_degradation(self):
        conn = WearableConnection.objects.create(
            user=self.user, provider="garmin", external_id="g1",
        )
        run = WearableSyncRun.objects.create(
            connection=conn, status="failed", error_message="token expired",
        )
        self.assertEqual(run.status, "failed")
        self.assertIn("token", run.error_message)

    def test_webhook_event_dedup_by_provider_external_id(self):
        WearableWebhookEvent.objects.create(
            provider="strava", external_id="evt-1", event_type="activity.create", payload={},
        )
        with self.assertRaises(Exception):
            WearableWebhookEvent.objects.create(
                provider="strava", external_id="evt-1", event_type="activity.create", payload={},
            )

    def test_expired_connection_status_available(self):
        conn = WearableConnection.objects.create(
            user=self.user, provider="fitbit", external_id="f1", status="expired",
        )
        conn.refresh_from_db()
        self.assertEqual(conn.status, "expired")
