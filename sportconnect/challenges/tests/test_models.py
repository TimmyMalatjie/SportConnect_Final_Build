from django.contrib.auth import get_user_model
from django.test import TestCase

from challenges.models import Challenge, ChallengeParticipation

User = get_user_model()


class ChallengesTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="challowner", password="pw")
        self.challenge = Challenge.objects.create(
            title="50K in March", challenge_type="distance",
            owner=self.owner, goal_value="50000", goal_unit="meters",
        )

    def test_slug_generated(self):
        self.assertEqual(self.challenge.slug, "50k-in-march")

    def test_participation_unique(self):
        user = User.objects.create_user(username="participant1", password="pw")
        ChallengeParticipation.objects.create(challenge=self.challenge, user=user)
        with self.assertRaises(Exception):
            ChallengeParticipation.objects.create(challenge=self.challenge, user=user)
