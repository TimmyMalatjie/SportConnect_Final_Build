from django.contrib.auth import get_user_model
from django.test import TestCase

from discovery.models import FeedPreference, Recommendation
from discovery.selectors import feed_for_user

User = get_user_model()


class FeedDeliveryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="feeduser", password="pw")

    def test_recommendations_ranked_by_score(self):
        Recommendation.objects.create(user=self.user, kind="user", content_type_id=1, object_id=1, score=0.5)
        Recommendation.objects.create(user=self.user, kind="event", content_type_id=1, object_id=2, score=0.9)
        feed = list(feed_for_user(self.user))
        self.assertEqual(feed[0].score, 0.9)

    def test_feed_preference_weights_stored(self):
        FeedPreference.objects.create(user=self.user, interests_weight=70, following_weight=20, recency_weight=10)
        pref = FeedPreference.objects.get(user=self.user)
        self.assertEqual(pref.interests_weight, 70)

    def test_feed_limited_to_user(self):
        other = User.objects.create_user(username="otherfeed", password="pw")
        Recommendation.objects.create(user=other, kind="user", content_type_id=1, object_id=9, score=1.0)
        self.assertEqual(len(feed_for_user(self.user)), 0)
