from django.contrib.auth import get_user_model
from django.test import TestCase

from connections.models import Block, Connection, Follow, MutedKeyword, TrainingCircle
from connections.services import are_connected, follow_target
from profiles.models import Profile

User = get_user_model()


class ConnectionsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="conn1", password="pw")
        self.other = User.objects.create_user(username="conn2", password="pw")
        self.other_profile = Profile.objects.get(user=self.other)

    def test_follow_target_creates_follow(self):
        follow = follow_target(self.user, self.other_profile)
        self.assertEqual(follow.target, self.other_profile)

    def test_follow_unique_per_target(self):
        follow_target(self.user, self.other_profile)
        follow_target(self.user, self.other_profile)
        self.assertEqual(Follow.objects.count(), 1)

    def test_connection_pair(self):
        Connection.objects.create(user=self.user, partner=self.other)
        Connection.objects.create(user=self.other, partner=self.user)
        self.assertTrue(are_connected(self.user, self.other))

    def test_block_unique(self):
        Block.objects.create(blocker=self.user, blocked=self.other)
        with self.assertRaises(Exception):
            Block.objects.create(blocker=self.user, blocked=self.other)

    def test_muted_keyword_unique(self):
        MutedKeyword.objects.create(user=self.user, keyword="spam")
        with self.assertRaises(Exception):
            MutedKeyword.objects.create(user=self.user, keyword="spam")

    def test_training_circle_slug(self):
        circle = TrainingCircle.objects.create(name="Cape Town Runners", owner=self.user)
        self.assertEqual(circle.slug, "cape-town-runners")
