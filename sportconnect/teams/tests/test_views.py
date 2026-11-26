from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from analytics.models import ContentImpression
from django.contrib.contenttypes.models import ContentType
from teams.models import Fixture, Team, TeamTrainingSession

User = get_user_model()


class TeamCrudViewTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="manager", password="pw")
        self.other_user = User.objects.create_user(username="other", password="pw")
        self.team = Team.objects.create(name="Stormers U20", manager=self.manager)

    def test_team_list_uses_slug_and_allows_missing_organization(self):
        self.client.force_login(self.other_user)
        response = self.client.get(reverse("teams:team_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'href="{reverse("teams:team_detail", kwargs={"slug": self.team.slug})}"',
        )
        self.assertContains(response, "0 members")

    def test_team_detail_handles_missing_organization(self):
        self.client.force_login(self.other_user)
        response = self.client.get(
            reverse("teams:team_detail", kwargs={"slug": self.team.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Stormers U20")
        self.assertContains(response, "0 active members")
        impression = ContentImpression.objects.get(
            content_type=ContentType.objects.get_for_model(Team),
            object_id=self.team.pk,
        )
        self.assertEqual(impression.owner, self.manager)
        self.assertEqual(impression.team, self.team)

    def test_manager_can_create_team(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("teams:team_create"),
            {
                "name": "Bulls U18",
                "organization": "",
                "sport": "",
                "description": "",
                "visibility": "public",
            },
        )

        self.assertRedirects(
            response,
            reverse("teams:team_detail", kwargs={"slug": "bulls-u18"}),
        )
        team = Team.objects.get(slug="bulls-u18")
        self.assertEqual(team.manager, self.manager)

    def test_manager_can_update_team(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse("teams:team_update", kwargs={"slug": self.team.slug}),
            {
                "name": "Stormers Senior",
                "organization": "",
                "sport": "",
                "description": "First team",
                "visibility": "public",
            },
        )

        self.assertRedirects(
            response,
            reverse("teams:team_detail", kwargs={"slug": self.team.slug}),
        )
        self.team.refresh_from_db()
        self.assertEqual(self.team.name, "Stormers Senior")

    def test_non_manager_cannot_update_or_delete_team(self):
        self.client.force_login(self.other_user)

        update_response = self.client.get(
            reverse("teams:team_update", kwargs={"slug": self.team.slug})
        )
        delete_response = self.client.get(
            reverse("teams:team_delete", kwargs={"slug": self.team.slug})
        )

        self.assertEqual(update_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(Team.objects.filter(pk=self.team.pk).exists())

    def test_manager_can_delete_team_with_post(self):
        self.client.force_login(self.manager)
        delete_url = reverse("teams:team_delete", kwargs={"slug": self.team.slug})

        self.assertEqual(self.client.get(delete_url).status_code, 200)
        response = self.client.post(delete_url)

        self.assertRedirects(response, reverse("teams:team_list"))
        self.assertFalse(Team.objects.filter(pk=self.team.pk).exists())

    def test_manager_can_edit_and_delete_training_session(self):
        session = TeamTrainingSession.objects.create(
            team=self.team,
            title="Speed work",
            starts_at=timezone.now(),
        )
        self.client.force_login(self.manager)
        edit_url = reverse(
            "teams:session_update",
            kwargs={"slug": self.team.slug, "session_id": session.pk},
        )

        edit_response = self.client.post(
            edit_url,
            {
                "title": "Endurance work",
                "starts_at": "2099-06-02 09:00",
                "ends_at": "",
                "venue": "",
                "coach": "",
                "notes": "Bring water",
            },
        )
        self.assertRedirects(
            edit_response,
            reverse("teams:session_list", kwargs={"slug": self.team.slug}),
        )
        session.refresh_from_db()
        self.assertEqual(session.title, "Endurance work")

        delete_url = reverse(
            "teams:session_delete",
            kwargs={"slug": self.team.slug, "session_id": session.pk},
        )
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        delete_response = self.client.post(delete_url)
        self.assertRedirects(
            delete_response,
            reverse("teams:session_list", kwargs={"slug": self.team.slug}),
        )
        self.assertFalse(TeamTrainingSession.objects.filter(pk=session.pk).exists())

    def test_non_manager_cannot_manage_training_session(self):
        session = TeamTrainingSession.objects.create(
            team=self.team,
            title="Speed work",
            starts_at=timezone.now(),
        )
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse(
                "teams:session_update",
                kwargs={"slug": self.team.slug, "session_id": session.pk},
            )
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(TeamTrainingSession.objects.filter(pk=session.pk).exists())

    def test_manager_can_delete_fixture_from_team_fixture_list(self):
        away_team = Team.objects.create(name="Bulls U20", manager=self.other_user)
        fixture = Fixture.objects.create(
            home_team=self.team,
            away_team=away_team,
            starts_at=timezone.now(),
        )
        self.client.force_login(self.manager)
        delete_url = reverse(
            "teams:fixture_delete",
            kwargs={"slug": self.team.slug, "pk": fixture.pk},
        )

        self.assertEqual(self.client.get(delete_url).status_code, 200)
        response = self.client.post(delete_url)

        self.assertRedirects(
            response,
            reverse("teams:fixture_list", kwargs={"slug": self.team.slug}),
        )
        self.assertFalse(Fixture.objects.filter(pk=fixture.pk).exists())
