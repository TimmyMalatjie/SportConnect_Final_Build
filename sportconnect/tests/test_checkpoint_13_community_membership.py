from django.contrib.auth import get_user_model
from django.test import TestCase

from communities.models import Community, CommunityMembership
from communities.services import join_community, leave_community

User = get_user_model()


class CommunityMembershipTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="comowner", password="pw")
        self.community = Community.objects.create(
            name="Durban Cyclists", community_type="location",
            join_policy="public", owner=self.owner,
        )

    def test_join_increments_member_count(self):
        user = User.objects.create_user(username="newmember", password="pw")
        m = join_community(user, self.community)
        self.assertEqual(m.status, "active")
        self.community.refresh_from_db()
        self.assertEqual(self.community.member_count, 1)

    def test_leave_decrements_and_marks_left(self):
        user = User.objects.create_user(username="leaving", password="pw")
        join_community(user, self.community)
        leave_community(user, self.community)
        self.community.refresh_from_db()
        self.assertEqual(self.community.member_count, 0)
        self.assertEqual(
            CommunityMembership.objects.get(user=user, community=self.community).status,
            "left",
        )

    def test_duplicate_active_membership_blocked(self):
        user = User.objects.create_user(username="dupjoin", password="pw")
        join_community(user, self.community)
        m = join_community(user, self.community)
        self.assertEqual(CommunityMembership.objects.filter(user=user, community=self.community).count(), 1)
