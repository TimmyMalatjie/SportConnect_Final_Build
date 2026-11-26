from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from challenges.models import Challenge, ChallengeEntry, ChallengeParticipation

User = get_user_model()


class ChallengeProgressFlowTests(TestCase):
    """Flow 4: fitness enthusiast joins a challenge and tracks progress."""

    def setUp(self):
        self.owner = User.objects.create_user(username="challowner", password="pw")
        self.user = User.objects.create_user(username="enthusiast", password="pw")
        self.challenge = Challenge.objects.create(
            title="100K October", owner=self.owner,
            challenge_type="distance", goal_value="100000", goal_unit="meters",
            starts_on=timezone.now().date(),
        )

    def test_join_challenge_creates_participation(self):
        p = ChallengeParticipation.objects.create(
            challenge=self.challenge, user=self.user,
        )
        self.assertEqual(p.status, "joined")
        self.assertEqual(self.challenge.participations.count(), 1)

    def test_log_entries_accumulate_progress(self):
        p = ChallengeParticipation.objects.create(
            challenge=self.challenge, user=self.user,
        )
        ChallengeEntry.objects.create(
            participation=p, logged_on=timezone.now().date(),
            value="30000", unit="meters", note="week 1",
        )
        ChallengeEntry.objects.create(
            participation=p, logged_on=timezone.now().date(),
            value="25000", unit="meters", note="week 2",
        )
        total = sum(e.value for e in p.entries.all())
        self.assertEqual(float(total), 55000.0)
        p.progress_value = total
        p.progress_unit = "meters"
        p.save()
        p.refresh_from_db()
        self.assertEqual(float(p.progress_value), 55000.0)

    def test_participation_unique_per_challenge(self):
        ChallengeParticipation.objects.create(challenge=self.challenge, user=self.user)
        with self.assertRaises(Exception):
            ChallengeParticipation.objects.create(challenge=self.challenge, user=self.user)
