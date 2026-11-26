from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from gamification.models import (
    Leaderboard,
    LeaderboardEntry,
    LevelDefinition,
    PointsEntry,
)
from gamification.services import (
    award_points,
    level_for_points,
    level_progress,
    points_total,
)
from notifications.models import Notification

User = get_user_model()


class LevelServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("lvl_user", password="pw")
        LevelDefinition.objects.create(level=1, name="Rookie", min_points=0, max_points=99)
        LevelDefinition.objects.create(level=2, name="Contender", min_points=100, max_points=499)
        LevelDefinition.objects.create(level=3, name="Veteran", min_points=500, max_points=None)

    def test_level_for_points(self):
        self.assertEqual(level_for_points(0).name, "Rookie")
        self.assertEqual(level_for_points(150).name, "Contender")
        self.assertEqual(level_for_points(9999).name, "Veteran")

    def test_level_progress_reports_next_level(self):
        award_points(self.user, 120, "test")
        progress = level_progress(self.user)
        self.assertEqual(progress["level"].name, "Contender")
        self.assertEqual(progress["next_level"].name, "Veteran")
        self.assertEqual(progress["points"], 120)
        self.assertGreater(progress["percent"], 0)
        self.assertLess(progress["percent"], 100)

    def test_award_points_sends_level_up_notification_once(self):
        award_points(self.user, 150, "first")
        notifications = Notification.objects.filter(
            recipient=self.user, kind=Notification.Kind.ACHIEVEMENT
        )
        self.assertEqual(notifications.count(), 1)
        self.assertIn("Contender", notifications.first().title)
        award_points(self.user, 10, "second")
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.user, kind=Notification.Kind.ACHIEVEMENT
            ).count(),
            1,
        )

    def test_points_total_sums_entries(self):
        award_points(self.user, 30, "a")
        award_points(self.user, -5, "b")
        self.assertEqual(points_total(self.user), 25)


class LevelDefinitionViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("lvl_staff", password="pw", is_staff=True)
        cls.user = User.objects.create_user("lvl_member", password="pw")
        cls.level = LevelDefinition.objects.create(
            level=1, name="Starter", min_points=0
        )

    def test_staff_can_crud_levels(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("gamification:leveldefinition_create"),
            {"level": 2, "name": "Pro", "min_points": 200, "max_points": ""},
        )
        self.assertRedirects(response, reverse("gamification:leveldefinition_list"))
        created = LevelDefinition.objects.get(level=2)
        self.assertEqual(created.name, "Pro")

        edit = self.client.post(
            reverse("gamification:leveldefinition_update", kwargs={"pk": created.pk}),
            {"level": 2, "name": "Pro Plus", "min_points": 250, "max_points": ""},
        )
        self.assertRedirects(edit, reverse("gamification:leveldefinition_list"))
        created.refresh_from_db()
        self.assertEqual(created.name, "Pro Plus")

        delete_url = reverse(
            "gamification:leveldefinition_delete", kwargs={"pk": created.pk}
        )
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        self.client.post(delete_url)
        self.assertFalse(LevelDefinition.objects.filter(pk=created.pk).exists())

    def test_non_staff_cannot_manage_levels(self):
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.get(reverse("gamification:leveldefinition_create")).status_code, 403
        )
        self.assertEqual(
            self.client.get(
                reverse("gamification:leveldefinition_update", kwargs={"pk": self.level.pk})
            ).status_code,
            403,
        )


class ProgressViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("prog_user", password="pw")
        LevelDefinition.objects.create(level=1, name="Rookie", min_points=0, max_points=99)
        LevelDefinition.objects.create(level=2, name="Contender", min_points=100, max_points=None)
        award_points(self.user, 40, "warmup")
        self.client.force_login(self.user)

    def test_progress_page_shows_level_points_and_history(self):
        response = self.client.get(reverse("gamification:progress"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rookie")
        self.assertContains(response, "Contender")
        self.assertContains(response, "warmup")
        self.assertEqual(response.context["progress"]["points"], 40)


class LeaderboardFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("lb_user", password="pw")
        cls.other = User.objects.create_user("lb_other", password="pw")
        cls.leaderboard = Leaderboard.objects.create(
            name="Points", slug="points", scope=Leaderboard.Scope.GLOBAL,
            period="all_time",
        )
        LeaderboardEntry.objects.create(
            leaderboard=cls.leaderboard, user=cls.user, rank=1, score="100"
        )
        LeaderboardEntry.objects.create(
            leaderboard=cls.leaderboard, user=cls.other, rank=2, score="50"
        )

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse(
            "gamification:leaderboard_detail", kwargs={"slug": "points"}
        )

    def test_search_filter_narrows_entries(self):
        response = self.client.get(self.url, {"q": "lb_other"})
        entries = response.context["leaderboard_entries"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].user, self.other)

    def test_my_entry_is_exposed(self):
        response = self.client.get(self.url)
        self.assertEqual(response.context["my_entry"].user, self.user)

    def test_age_bracket_filter_uses_birth_date(self):
        from datetime import date
        from profiles.models import Profile

        Profile.objects.filter(user=self.other).update(
            birth_date=date(2010, 1, 1)
        )
        response = self.client.get(self.url, {"age_bracket": "u18"})
        entries = list(response.context["leaderboard_entries"])
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].user, self.other)
