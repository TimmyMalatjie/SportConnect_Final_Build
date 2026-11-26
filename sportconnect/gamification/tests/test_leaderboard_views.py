from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from gamification.models import Leaderboard, LeaderboardEntry

User = get_user_model()


class LeaderboardViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("leaderboard-user", password="pw-test")
        cls.staff = User.objects.create_user(
            "leaderboard-staff", password="pw-test", is_staff=True
        )
        cls.leaderboard = Leaderboard.objects.create(
            name="Global Points",
            slug="global-points",
            scope=Leaderboard.Scope.GLOBAL,
            period="all_time",
        )

    def test_list_and_detail_show_rankings(self):
        LeaderboardEntry.objects.create(
            leaderboard=self.leaderboard,
            user=self.user,
            rank=1,
            score="125.50",
        )
        self.client.force_login(self.user)

        list_response = self.client.get(reverse("gamification:leaderboard_list"))
        detail_response = self.client.get(
            reverse(
                "gamification:leaderboard_detail",
                kwargs={"slug": self.leaderboard.slug},
            )
        )

        self.assertEqual(list_response.status_code, 200)
        self.assertContains(
            list_response,
            reverse(
                "gamification:leaderboard_detail",
                kwargs={"slug": self.leaderboard.slug},
            ),
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, "125.50")
        self.assertContains(detail_response, "leaderboard-user")

    def test_staff_can_create_update_and_delete_leaderboard(self):
        self.client.force_login(self.staff)
        create_response = self.client.post(
            reverse("gamification:leaderboard_create"),
            {
                "name": "Weekly Sprint",
                "scope": Leaderboard.Scope.GLOBAL,
                "scope_object_type": "",
                "scope_object_id": "",
                "period": "weekly",
            },
        )

        created = Leaderboard.objects.get(name="Weekly Sprint")
        self.assertEqual(created.slug, "weekly-sprint")
        self.assertRedirects(
            create_response,
            reverse(
                "gamification:leaderboard_detail",
                kwargs={"slug": created.slug},
            ),
        )

        update_response = self.client.post(
            reverse(
                "gamification:leaderboard_update",
                kwargs={"slug": created.slug},
            ),
            {
                "name": "Weekly Track Sprint",
                "scope": Leaderboard.Scope.GLOBAL,
                "scope_object_type": "",
                "scope_object_id": "",
                "period": "weekly",
            },
        )
        self.assertRedirects(
            update_response,
            reverse(
                "gamification:leaderboard_detail",
                kwargs={"slug": created.slug},
            ),
        )
        created.refresh_from_db()
        self.assertEqual(created.name, "Weekly Track Sprint")
        self.assertEqual(created.slug, "weekly-sprint")

        delete_url = reverse(
            "gamification:leaderboard_delete",
            kwargs={"slug": created.slug},
        )
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        delete_response = self.client.post(delete_url)
        self.assertRedirects(
            delete_response, reverse("gamification:leaderboard_list")
        )
        self.assertFalse(Leaderboard.objects.filter(pk=created.pk).exists())

    def test_non_staff_cannot_manage_leaderboards(self):
        self.client.force_login(self.user)

        create_response = self.client.get(reverse("gamification:leaderboard_create"))
        update_response = self.client.get(
            reverse(
                "gamification:leaderboard_update",
                kwargs={"slug": self.leaderboard.slug},
            )
        )

        self.assertEqual(create_response.status_code, 403)
        self.assertEqual(update_response.status_code, 403)
        self.assertTrue(
            Leaderboard.objects.filter(pk=self.leaderboard.pk).exists()
        )

    def test_global_board_rejects_scoped_object_fields(self):
        self.client.force_login(self.staff)

        response = self.client.post(
            reverse("gamification:leaderboard_create"),
            {
                "name": "Invalid global",
                "scope": Leaderboard.Scope.GLOBAL,
                "scope_object_type": "team",
                "scope_object_id": 1,
                "period": "all_time",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Leaderboard.objects.filter(name="Invalid global").exists())
