from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from athletes.models import Goal
from profiles.models import Profile


User = get_user_model()


class GoalCrudViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="goal_owner", password="pw")
        self.profile = Profile.objects.get(user=self.user)
        self.goal = Goal.objects.create(
            profile=self.profile,
            title="Run 10K",
            description="Build up distance",
            target_value="10",
            target_unit="km",
        )

    def test_goal_list_shows_owned_goal_and_create_action(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("athletes:goal_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.goal.title)
        self.assertContains(response, reverse("athletes:goal_create"))
        self.assertTemplateUsed(response, "layouts/dashboard.html")

    def test_owner_can_create_update_and_delete_goal(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("athletes:goal_create"),
            {
                "title": "Swim 2K",
                "description": "Improve endurance",
                "target_value": "2",
                "target_unit": "km",
                "ends_on": "",
            },
        )
        self.assertRedirects(response, reverse("athletes:goal_list"))
        created_goal = Goal.objects.get(title="Swim 2K")
        self.assertEqual(created_goal.profile, self.profile)

        response = self.client.post(
            reverse("athletes:goal_update", kwargs={"pk": created_goal.pk}),
            {
                "title": "Swim 3K",
                "description": "Updated target",
                "target_value": "3",
                "target_unit": "km",
                "ends_on": "",
                "status": Goal.Status.ACTIVE,
            },
        )
        self.assertRedirects(response, reverse("athletes:goal_list"))
        created_goal.refresh_from_db()
        self.assertEqual(created_goal.title, "Swim 3K")

        response = self.client.post(
            reverse("athletes:goal_delete", kwargs={"pk": created_goal.pk})
        )
        self.assertRedirects(response, reverse("athletes:goal_list"))
        self.assertFalse(Goal.objects.filter(pk=created_goal.pk).exists())

    def test_user_cannot_edit_or_delete_another_athletes_goal(self):
        other_user = User.objects.create_user(username="other_athlete", password="pw")
        other_profile = Profile.objects.get(user=other_user)
        other_goal = Goal.objects.create(profile=other_profile, title="Other goal")
        self.client.force_login(self.user)

        edit_response = self.client.get(
            reverse("athletes:goal_update", kwargs={"pk": other_goal.pk})
        )
        delete_response = self.client.get(
            reverse("athletes:goal_delete", kwargs={"pk": other_goal.pk})
        )

        self.assertEqual(edit_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(Goal.objects.filter(pk=other_goal.pk).exists())
