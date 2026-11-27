from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from athletes.models import TrainingLoadSnapshot
from challenges.models import Challenge, ChallengeEntry, ChallengeParticipation
from gamification.models import UserStreak
from posts.models import Post
from wearables.models import ImportedActivity, WearableConnection
from wearables.providers.strava import StravaError
from wearables.services import (
    STRAVA_PUSH_SUBSCRIPTIONS_URL,
    connect_wearable_stub,
    create_strava_subscription,
    delete_strava_subscription,
    list_strava_subscriptions,
    run_sync_for_connection,
    set_activity_auto_post,
)

User = get_user_model()


class WearableServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="wearer", password="pw")

    def test_connect_and_sync_stub(self):
        conn = connect_wearable_stub(self.user, WearableConnection.Provider.STRAVA)
        self.assertEqual(conn.status, WearableConnection.Status.CONNECTED)
        run = run_sync_for_connection(conn)
        self.assertEqual(run.status, run.Status.SUCCEEDED)

    def test_sync_fans_out_to_athletes_gamification_and_challenges(self):
        conn = connect_wearable_stub(self.user, WearableConnection.Provider.STRAVA)
        challenge = Challenge.objects.create(
            title="Run 10k",
            challenge_type=Challenge.ChallengeType.DISTANCE,
            status=Challenge.Status.ACTIVE,
            starts_on=timezone.localdate() - timezone.timedelta(days=1),
            ends_on=timezone.localdate() + timezone.timedelta(days=7),
            owner=self.user,
        )
        participation = ChallengeParticipation.objects.create(
            challenge=challenge,
            user=self.user,
            status=ChallengeParticipation.Status.JOINED,
            progress_value=0,
        )
        ImportedActivity.objects.create(
            connection=conn,
            external_id="act-1",
            activity_type="run",
            name="Morning run",
            started_at=timezone.now(),
            duration_seconds=1800,
            distance_m="5000",
        )
        # Fan-out is invoked by run_sync_for_connection; emulate a fresh import
        # by calling it directly with the new activity.
        from wearables.services import fan_out_imported_activities

        activity = conn.imported_activities.get(external_id="act-1")
        fan_out_imported_activities(conn, [activity])

        snapshot = TrainingLoadSnapshot.objects.get(
            profile=self.user.profile,
            recorded_on=activity.started_at.date(),
        )
        self.assertEqual(snapshot.unit, "minutes")
        self.assertEqual(float(snapshot.value), 30)
        self.assertEqual(snapshot.source, "Strava")

        streak = UserStreak.objects.get(user=self.user)
        self.assertEqual(streak.current_streak, 1)
        self.assertEqual(streak.last_activity_on, activity.started_at.date())

        # Stub activity has distance 0 -> still creates a consistency-style
        # entry only for distance challenges when distance_m is set; the
        # 5000 m activity should produce a 5 km entry.
        entry = ChallengeEntry.objects.get(participation=participation)
        self.assertEqual(float(entry.value), 5)
        participation.refresh_from_db()
        self.assertEqual(float(participation.progress_value), 5)

    def test_sync_dedupes_challenge_entries(self):
        conn = connect_wearable_stub(self.user, WearableConnection.Provider.STRAVA)
        challenge = Challenge.objects.create(
            title="Consistent",
            challenge_type=Challenge.ChallengeType.CONSISTENCY,
            status=Challenge.Status.ACTIVE,
            starts_on=timezone.localdate() - timezone.timedelta(days=1),
            ends_on=timezone.localdate() + timezone.timedelta(days=7),
            owner=self.user,
        )
        participation = ChallengeParticipation.objects.create(
            challenge=challenge,
            user=self.user,
            status=ChallengeParticipation.Status.JOINED,
            progress_value=0,
        )
        activity = ImportedActivity.objects.create(
            connection=conn,
            external_id="act-2",
            activity_type="run",
            started_at=timezone.now(),
            duration_seconds=600,
        )
        from wearables.services import fan_out_imported_activities

        fan_out_imported_activities(conn, [activity])
        fan_out_imported_activities(conn, [activity])
        self.assertEqual(
            ChallengeEntry.objects.filter(participation=participation).count(), 1
        )

    def test_auto_post_creates_published_post(self):
        conn = connect_wearable_stub(self.user, WearableConnection.Provider.STRAVA)
        set_activity_auto_post(conn, True)
        conn.refresh_from_db()
        self.assertTrue(conn.auto_post_activities)

        activity = ImportedActivity.objects.create(
            connection=conn,
            external_id="act-3",
            activity_type="ride",
            name="Evening ride",
            started_at=timezone.now(),
            duration_seconds=3600,
            distance_m="20000",
        )
        from wearables.services import fan_out_imported_activities

        fan_out_imported_activities(conn, [activity])
        post = Post.objects.get(author=self.user)
        self.assertEqual(post.status, Post.Status.PUBLISHED)
        self.assertEqual(post.post_type, Post.PostType.TRAINING_UPDATE)
        self.assertIn("Evening ride", post.body)
        metric_labels = {m["label"] for m in post.metrics}
        self.assertEqual(metric_labels, {"Time", "Distance"})
        distance = next(m for m in post.metrics if m["label"] == "Distance")
        self.assertEqual(distance["value"], 20.0)
        self.assertEqual(distance["unit"], "kilometers")


class StravaSubscriptionServiceTests(TestCase):
    """App-level Strava push-subscription management (staff tooling)."""

    def _env(self):
        return {
            "SPORTCONNECT_STRAVA_CLIENT_ID": "cid",
            "SPORTCONNECT_STRAVA_CLIENT_SECRET": "csec",
        }

    @mock.patch("wearables.providers.http.request_with_backoff")
    def test_list_subscriptions(self, mock_req):
        mock_req.return_value.json.return_value = [
            {"id": 1, "callback_url": "https://x/cb", "created_at": "2026-01-01"}
        ]
        mock_req.return_value.raise_for_status.return_value = None
        with mock.patch.dict("os.environ", self._env()):
            subs = list_strava_subscriptions()
        self.assertEqual(subs[0]["id"], 1)
        self.assertEqual(
            mock_req.call_args.args[1], STRAVA_PUSH_SUBSCRIPTIONS_URL
        )

    @mock.patch("wearables.providers.http.request_with_backoff")
    def test_create_subscription_posts_params(self, mock_req):
        mock_req.return_value.json.return_value = {"id": 2}
        mock_req.return_value.raise_for_status.return_value = None
        with mock.patch.dict("os.environ", self._env()):
            result = create_strava_subscription(
                "https://x/cb", "verify-token"
            )
        self.assertEqual(result["id"], 2)
        data = mock_req.call_args.kwargs["data"]
        self.assertEqual(data["callback_url"], "https://x/cb")
        self.assertEqual(data["verify_token"], "verify-token")
        self.assertEqual(data["client_id"], "cid")

    @mock.patch("wearables.providers.http.request_with_backoff")
    def test_delete_subscription(self, mock_req):
        mock_req.return_value.raise_for_status.return_value = None
        with mock.patch.dict("os.environ", self._env()):
            self.assertTrue(delete_strava_subscription(7))
        self.assertTrue(
            mock_req.call_args.args[1].endswith("/7")
        )

    def test_unconfigured_raises(self):
        with mock.patch.dict("os.environ", {}, clear=False):
            import os
            os.environ.pop("SPORTCONNECT_STRAVA_CLIENT_ID", None)
            os.environ.pop("SPORTCONNECT_STRAVA_CLIENT_SECRET", None)
            with self.assertRaises(StravaError):
                list_strava_subscriptions()
