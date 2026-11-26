from django.contrib.auth import get_user_model
from django.test import TestCase

from analytics.models import ContentImpression, TrafficSource
from analytics.services import (
    classify_traffic_source,
    record_conversion,
    record_impression,
    record_profile_view,
)
from events.models import Event
from posts.models import Post
from profiles.models import Profile
from teams.models import Team
from django.utils import timezone

User = get_user_model()


class AnalyticsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="viewer", password="pw")
        self.other = User.objects.create_user(username="other", password="pw")
        self.profile = Profile.objects.get(user=self.other)

    def test_record_profile_view(self):
        event = record_profile_view(self.profile, viewer=self.user)
        self.assertIsNotNone(event)
        self.assertEqual(event.profile, self.profile)

    def test_classifies_known_referrers_without_retaining_referrer_urls(self):
        self.assertEqual(
            classify_traffic_source("https://www.google.com/search?q=running"),
            TrafficSource.SEARCH,
        )
        self.assertEqual(
            classify_traffic_source("https://social.example/article"),
            TrafficSource.REFERRAL,
        )
        self.assertEqual(
            classify_traffic_source("https://sportconnect.test/posts/1", "sportconnect.test"),
            TrafficSource.INTERNAL,
        )
        self.assertEqual(classify_traffic_source(""), TrafficSource.DIRECT)

    def test_record_conversion(self):
        conv = record_conversion(self.user, "signup", owner=self.other)
        self.assertEqual(conv.user, self.user)
        self.assertEqual(conv.owner, self.other)

    def test_record_impression_attributes_owner_and_ignores_self_views(self):
        post = Post.objects.create(
            author=self.other,
            body="A public post",
            post_type=Post.PostType.TRAINING_UPDATE,
        )

        impression = record_impression(post, user=self.user, surface="post_detail")
        self_view = record_impression(post, user=self.other, surface="post_detail")

        self.assertIsNotNone(impression)
        self.assertEqual(impression.owner, self.other)
        self.assertIsNone(self_view)
        self.assertEqual(ContentImpression.objects.count(), 1)

    def test_event_impression_is_attributed_to_organizer_and_team(self):
        team = Team.objects.create(name="Training Team", manager=self.other)
        event = Event.objects.create(
            title="Team workout",
            event_type=Event.EventType.TRAINING,
            organizer=self.other,
            team=team,
            starts_at=timezone.now(),
        )

        impression = record_impression(event, user=self.user)

        self.assertEqual(impression.owner, self.other)
        self.assertEqual(impression.team, team)
