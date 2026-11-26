from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from gamification.models import Badge, BadgeAward

User = get_user_model()


class BadgeViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("badge-user", password="pw-test")
        cls.staff = User.objects.create_user(
            "badge-staff", password="pw-test", is_staff=True
        )
        cls.badge = Badge.objects.create(
            name="Early Runner",
            slug="early-runner",
            description="Complete an early training session.",
            criterion="Log a session before 7 AM.",
            points_value=25,
        )

    def test_badge_catalog_and_detail_render(self):
        self.client.force_login(self.user)

        list_response = self.client.get(reverse("gamification:badge_list"))
        detail_response = self.client.get(
            reverse(
                "gamification:badge_detail",
                kwargs={"slug": self.badge.slug},
            )
        )

        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, "Early Runner")
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, "Log a session before 7 AM.")

    def test_staff_can_create_update_and_delete_badge(self):
        self.client.force_login(self.staff)
        create_response = self.client.post(
            reverse("gamification:badge_create"),
            {
                "name": "Consistent Athlete",
                "description": "Stay active.",
                "icon_asset": "",
                "criterion": "Complete 10 sessions.",
                "points_value": 50,
            },
        )

        created = Badge.objects.get(name="Consistent Athlete")
        self.assertEqual(created.slug, "consistent-athlete")
        self.assertRedirects(
            create_response,
            reverse(
                "gamification:badge_detail",
                kwargs={"slug": created.slug},
            ),
        )

        update_response = self.client.post(
            reverse(
                "gamification:badge_update",
                kwargs={"slug": created.slug},
            ),
            {
                "name": "Consistent Sportsperson",
                "description": "Stay active.",
                "icon_asset": "",
                "criterion": "Complete 10 sessions.",
                "points_value": 60,
            },
        )
        self.assertRedirects(
            update_response,
            reverse(
                "gamification:badge_detail",
                kwargs={"slug": created.slug},
            ),
        )
        created.refresh_from_db()
        self.assertEqual(created.name, "Consistent Sportsperson")
        self.assertEqual(created.slug, "consistent-athlete")

        delete_url = reverse(
            "gamification:badge_delete",
            kwargs={"slug": created.slug},
        )
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        delete_response = self.client.post(delete_url)
        self.assertRedirects(
            delete_response, reverse("gamification:badge_list")
        )
        self.assertFalse(Badge.objects.filter(pk=created.pk).exists())

    def test_deleting_badge_cascades_and_reports_earned_awards(self):
        BadgeAward.objects.create(badge=self.badge, user=self.user, reason="Milestone")
        self.client.force_login(self.staff)
        delete_url = reverse(
            "gamification:badge_delete",
            kwargs={"slug": self.badge.slug},
        )

        response = self.client.get(delete_url)

        self.assertContains(response, "1 award records")
        self.client.post(delete_url)
        self.assertFalse(BadgeAward.objects.filter(badge=self.badge).exists())

    def test_non_staff_cannot_manage_badges(self):
        self.client.force_login(self.user)

        create_response = self.client.get(reverse("gamification:badge_create"))
        update_response = self.client.get(
            reverse(
                "gamification:badge_update",
                kwargs={"slug": self.badge.slug},
            )
        )

        self.assertEqual(create_response.status_code, 403)
        self.assertEqual(update_response.status_code, 403)
        self.assertTrue(Badge.objects.filter(pk=self.badge.pk).exists())
