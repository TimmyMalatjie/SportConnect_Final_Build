from django.contrib.auth import get_user_model
from django.test import TestCase

from organizations.models import Organization, OrganizationMembership

User = get_user_model()


class OrganizationTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="clubowner", password="pw")
        self.org = Organization.objects.create(
            name="Sandton Runners Club",
            organization_type=Organization.OrganizationType.CLUB,
            owner=self.owner,
        )

    def test_slug_generated_from_name(self):
        self.assertEqual(self.org.slug, "sandton-runners-club")

    def test_membership_unique_per_user(self):
        member = User.objects.create_user(username="member1", password="pw")
        OrganizationMembership.objects.create(
            organization=self.org, user=member, status="active"
        )
        with self.assertRaises(Exception):
            OrganizationMembership.objects.create(
                organization=self.org, user=member
            )

    def test_membership_status_values(self):
        member = User.objects.create_user(username="member2", password="pw")
        m = OrganizationMembership.objects.create(
            organization=self.org, user=member, status="pending"
        )
        self.assertEqual(m.status, "pending")
