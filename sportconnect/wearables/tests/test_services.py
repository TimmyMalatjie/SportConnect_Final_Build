from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from athletes.models import TrainingLoadSnapshot
from challenges.models import Challenge, ChallengeEntry, ChallengeParticipation
from gamification.models import UserStreak
from posts.models import Post
from wearables.models import ImportedActivity, WearableConnection
from wearables.services import (
    connect_wearable_stub,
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
