from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from organizations.models import Organization, OrganizationMembership

User = get_user_model()


class OrganizationMemberManagementTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="orgowner", password="pw")
        self.admin = User.objects.create_user(username="orgadmin", password="pw")
        self.member = User.objects.create_user(username="member", password="pw")
        self.outsider = User.objects.create_user(username="outsider", password="pw")
        self.organization = Organization.objects.create(
            name="Cape Athletics",
            organization_type=Organization.OrganizationType.CLUB,
            owner=self.owner,
        )
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.owner,
            role=OrganizationMembership.Role.ADMIN,
            status=OrganizationMembership.Status.ACTIVE,
        )
        self.admin_membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.admin,
            role=OrganizationMembership.Role.ADMIN,
            status=OrganizationMembership.Status.ACTIVE,
        )
        self.member_membership = OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.member,
            role=OrganizationMembership.Role.MEMBER,
            status=OrganizationMembership.Status.ACTIVE,
        )

    def _role_url(self):
        return reverse(
            "organizations:organization_member_role",
            kwargs={"slug": self.organization.slug, "pk": self.member_membership.pk},
        )

    def _remove_url(self):
        return reverse(
            "organizations:organization_member_remove",
            kwargs={"slug": self.organization.slug, "pk": self.member_membership.pk},
        )

    def test_owner_can_change_member_role(self):
        self.client.force_login(self.owner)
        response = self.client.post(self._role_url(), {"role": "coach"})
        self.assertEqual(response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.assertEqual(self.member_membership.role, "coach")

    def test_admin_member_can_remove_member(self):
        self.client.force_login(self.admin)
        response = self.client.post(self._remove_url())
        self.assertEqual(response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.assertEqual(
            self.member_membership.status, OrganizationMembership.Status.REMOVED
        )

    def test_outsider_cannot_manage_members(self):
        self.client.force_login(self.outsider)
        response = self.client.post(self._role_url(), {"role": "admin"})
        self.assertEqual(response.status_code, 302)
        self.member_membership.refresh_from_db()
        self.assertEqual(self.member_membership.role, "member")

    def test_owner_membership_cannot_be_removed(self):
        owner_membership = OrganizationMembership.objects.get(
            organization=self.organization, user=self.owner
        )
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse(
                "organizations:organization_member_remove",
                kwargs={
                    "slug": self.organization.slug,
                    "pk": owner_membership.pk,
                },
            )
        )
        self.assertEqual(response.status_code, 302)
        owner_membership.refresh_from_db()
        self.assertEqual(owner_membership.status, "active")

    def test_admin_cannot_change_own_role(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse(
                "organizations:organization_member_role",
                kwargs={
                    "slug": self.organization.slug,
                    "pk": self.admin_membership.pk,
                },
            ),
            {"role": "member"},
        )
        self.assertEqual(response.status_code, 302)
        self.admin_membership.refresh_from_db()
        self.assertEqual(self.admin_membership.role, "admin")
