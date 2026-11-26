from django.contrib.auth import get_user_model
from django.test import TestCase

from reputation.models import Endorsement, ReputationScore, Review
from reputation.services import (
    calculate_reputation_for_profile,
    most_endorsed_skills,
    update_reputation_score,
)

User = get_user_model()


class ReputationServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="rep_user", password="x")
        self.other = User.objects.create_user(username="rep_other", password="x")
        self.profile = self.user.profile

    def test_update_reputation_score_creates_and_adjusts(self):
        rep = update_reputation_score(self.profile, 10)
        self.assertEqual(rep.score, 10)
        rep = update_reputation_score(self.profile, -3)
        self.assertEqual(rep.score, 7)

    def test_calculate_reputation_weights_reviews_and_endorsements(self):
        third = User.objects.create_user(username="rep_third", password="x")
        Review.objects.create(
            reviewer=self.other, reviewee=self.user, rating=5, body="great"
        )
        Review.objects.create(
            reviewer=third, reviewee=self.user, rating=2, body="meh"
        )
        Endorsement.objects.create(
            endorser=self.other,
            endorsee=self.user,
            skill=Endorsement.Skill.COACHING,
        )
        rep = calculate_reputation_for_profile(self.profile)
        # 1 positive review (>=4) * 5 + 1 endorsement * 2 = 7
        self.assertEqual(rep.score, 7)
        self.assertEqual(rep.review_count, 2)
        self.assertEqual(rep.endorsement_count, 1)

    def test_most_endorsed_skills_ranks_by_count(self):
        third = User.objects.create_user(username="rep_third", password="x")
        Endorsement.objects.create(
            endorser=self.other, endorsee=self.user,
            skill=Endorsement.Skill.COACHING,
        )
        Endorsement.objects.create(
            endorser=third, endorsee=self.user,
            skill=Endorsement.Skill.COACHING,
        )
        Endorsement.objects.create(
            endorser=self.other, endorsee=self.user,
            skill=Endorsement.Skill.TRAINING,
        )
        skills = list(most_endorsed_skills(self.user))
        self.assertEqual(skills[0]["skill"], Endorsement.Skill.COACHING)
        self.assertEqual(skills[0]["count"], 2)
