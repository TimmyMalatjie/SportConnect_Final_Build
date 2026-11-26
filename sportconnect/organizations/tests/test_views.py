from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from organizations.models import Organization, OrganizationMembership

User = get_user_model()


class OrganizationCrudViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="orgowner", password="pw")
        self.other_user = User.objects.create_user(username="other", password="pw")
        self.organization = Organization.objects.create(
            name="Cape Athletics",
            organization_type=Organization.OrganizationType.CLUB,
            owner=self.owner,
        )

    def test_organization_list_uses_slug_and_member_count(self):
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.other_user,
            status=OrganizationMembership.Status.ACTIVE,
        )

        self.client.force_login(self.other_user)
        response = self.client.get(reverse("organizations:organization_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.organization.name)
        self.assertContains(response, "1 active member")
        self.assertContains(
            response,
            f'href="{reverse("organizations:organization_detail", kwargs={"slug": self.organization.slug})}"',
        )

    def test_organization_detail_shows_active_member_count(self):
        self.client.force_login(self.other_user)
        response = self.client.get(
            reverse(
                "organizations:organization_detail",
                kwargs={"slug": self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Active members")
        self.assertContains(response, "<dd>0</dd>", html=True)

    def test_owner_can_create_organization_and_becomes_active_admin(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("organizations:organization_create"),
            {
                "name": "Harbour Fitness",
                "organization_type": Organization.OrganizationType.GYM,
                "description": "Training and community.",
                "logo": "",
                "website": "",
            },
        )

        organization = Organization.objects.get(slug="harbour-fitness")
        self.assertRedirects(
            response,
            reverse(
                "organizations:organization_detail",
                kwargs={"slug": organization.slug},
            ),
        )
        membership = OrganizationMembership.objects.get(
            organization=organization, user=self.owner
        )
        self.assertEqual(membership.role, OrganizationMembership.Role.ADMIN)
        self.assertEqual(membership.status, OrganizationMembership.Status.ACTIVE)

    def test_owner_can_update_organization(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse(
                "organizations:organization_update",
                kwargs={"slug": self.organization.slug},
            ),
            {
                "name": "Cape Running Club",
                "organization_type": Organization.OrganizationType.CLUB,
                "description": "Updated description.",
                "logo": "",
                "website": "",
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "organizations:organization_detail",
                kwargs={"slug": self.organization.slug},
            ),
        )
        self.organization.refresh_from_db()
        self.assertEqual(self.organization.name, "Cape Running Club")

    def test_non_owner_cannot_update_or_delete_organization(self):
        self.client.force_login(self.other_user)
        update_response = self.client.get(
            reverse(
                "organizations:organization_update",
                kwargs={"slug": self.organization.slug},
            )
        )
        delete_response = self.client.get(
            reverse(
                "organizations:organization_delete",
                kwargs={"slug": self.organization.slug},
            )
        )

        self.assertEqual(update_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(
            Organization.objects.filter(pk=self.organization.pk).exists()
        )

    def test_owner_can_delete_organization_with_post(self):
        self.client.force_login(self.owner)
        delete_url = reverse(
            "organizations:organization_delete",
            kwargs={"slug": self.organization.slug},
        )

        self.assertEqual(self.client.get(delete_url).status_code, 200)
        response = self.client.post(delete_url)

        self.assertRedirects(response, reverse("organizations:organization_list"))
        self.assertFalse(
            Organization.objects.filter(pk=self.organization.pk).exists()
        )

    def test_join_requires_post(self):
        self.client.force_login(self.other_user)
        response = self.client.get(
            reverse(
                "organizations:organization_join",
                kwargs={"slug": self.organization.slug},
            )
        )

        self.assertEqual(response.status_code, 405)
        self.assertFalse(
            OrganizationMembership.objects.filter(
                organization=self.organization, user=self.other_user
            ).exists()
        )
