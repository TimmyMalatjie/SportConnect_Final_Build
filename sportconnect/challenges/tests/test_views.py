from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from challenges.models import Challenge

User = get_user_model()


class ChallengeCrudViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", password="pw")
        self.other_user = User.objects.create_user(username="other", password="pw")
        self.challenge = Challenge.objects.create(
            title="50K in March",
            challenge_type=Challenge.ChallengeType.DISTANCE,
            owner=self.owner,
            status=Challenge.Status.ACTIVE,
            goal_value="50000",
            goal_unit="meters",
        )

    def test_challenge_list_uses_slug_and_model_fields(self):
        self.client.force_login(self.other_user)
        response = self.client.get(reverse("challenges:challenge_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.challenge.title)
        self.assertContains(response, "0 participants")
        self.assertContains(
            response,
            f'href="{reverse("challenges:challenge_detail", kwargs={"slug": self.challenge.slug})}"',
        )

    def test_challenge_detail_handles_optional_organization_and_shows_actions(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse(
                "challenges:challenge_detail",
                kwargs={"slug": self.challenge.slug},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.challenge.title)
        self.assertContains(response, "Edit challenge")
        self.assertContains(response, "Delete challenge")

    def test_owner_can_create_challenge_and_is_assigned_as_owner(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("challenges:challenge_create"),
            {
                "title": "Breathe and Move",
                "sport": "",
                "challenge_type": Challenge.ChallengeType.CONSISTENCY,
                "join_policy": "public",
                "description": "A month of regular activity.",
                "visibility": "public",
                "status": Challenge.Status.UPCOMING,
                "starts_on": "",
                "ends_on": "",
                "goal_value": "",
                "goal_unit": "",
            },
        )

        challenge = Challenge.objects.get(slug="breathe-and-move")
        self.assertRedirects(
            response,
            reverse("challenges:challenge_detail", kwargs={"slug": challenge.slug}),
        )
        self.assertEqual(challenge.owner, self.owner)
        self.assertEqual(challenge.status, Challenge.Status.UPCOMING)

    def test_owner_can_update_challenge(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse(
                "challenges:challenge_update",
                kwargs={"slug": self.challenge.slug},
            ),
            {
                "title": "50K in April",
                "sport": "",
                "challenge_type": Challenge.ChallengeType.DISTANCE,
                "join_policy": "public",
                "description": "Updated challenge.",
                "visibility": "public",
                "status": Challenge.Status.UPCOMING,
                "starts_on": "",
                "ends_on": "",
                "goal_value": "50000",
                "goal_unit": "meters",
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "challenges:challenge_detail",
                kwargs={"slug": self.challenge.slug},
            ),
        )
        self.challenge.refresh_from_db()
        self.assertEqual(self.challenge.title, "50K in April")
        self.assertEqual(self.challenge.status, Challenge.Status.UPCOMING)

    def test_non_owner_cannot_update_or_delete_challenge(self):
        self.client.force_login(self.other_user)

        update_response = self.client.get(
            reverse(
                "challenges:challenge_update",
                kwargs={"slug": self.challenge.slug},
            )
        )
        delete_response = self.client.get(
            reverse(
                "challenges:challenge_delete",
                kwargs={"slug": self.challenge.slug},
            )
        )

        self.assertEqual(update_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(Challenge.objects.filter(pk=self.challenge.pk).exists())

    def test_owner_can_delete_challenge_with_post(self):
        self.client.force_login(self.owner)
        delete_url = reverse(
            "challenges:challenge_delete",
            kwargs={"slug": self.challenge.slug},
        )

        self.assertEqual(self.client.get(delete_url).status_code, 200)
        response = self.client.post(delete_url)

        self.assertRedirects(response, reverse("challenges:challenge_list"))
        self.assertFalse(Challenge.objects.filter(pk=self.challenge.pk).exists())
