from django.contrib.auth import get_user_model
from django.test import TestCase

from communities.models import Community
from communities.services import join_community, leave_community

User = get_user_model()


class CommunitiesTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner1", password="pw")
        self.community = Community.objects.create(
            name="Joburg Runners", community_type="location",
            join_policy="public", owner=self.owner,
        )

    def test_slug_generated(self):
        self.assertEqual(self.community.slug, "joburg-runners")

    def test_public_join_activates_and_counts(self):
        user = User.objects.create_user(username="joiner1", password="pw")
        membership = join_community(user, self.community)
        self.assertEqual(membership.status, "active")
        self.community.refresh_from_db()
        self.assertEqual(self.community.member_count, 1)

    def test_request_join_stays_pending(self):
        self.community.join_policy = "request"
        self.community.save()
        user = User.objects.create_user(username="joiner2", password="pw")
        self.assertEqual(join_community(user, self.community).status, "pending")

    def test_leave_decrements_count(self):
        user = User.objects.create_user(username="leaver1", password="pw")
        join_community(user, self.community)
        leave_community(user, self.community)
        self.community.refresh_from_db()
        self.assertEqual(self.community.member_count, 0)
