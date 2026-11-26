"""
Flow 01 – New Athlete Signs Up & Finds Training Partners
Mirrors the Sarah / Johannesburg runner scenario from the spec.
"""
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

from django.test import TestCase
from django.urls import reverse

from tests.helpers import make_user


class NewAthleteFindsPartnersTests(TestCase):
    def test_signup_creates_profile_with_correct_slug(self):
        user = make_user("sarah_runner")
        self.assertEqual(user.profile.slug, "sarah-runner")

    def test_new_athlete_default_role_is_athlete(self):
        from accounts.models import User
        user = make_user("sarah2")
        self.assertEqual(user.signup_role, User.SignupRole.ATHLETE)

    def test_athlete_can_view_own_profile(self):
        user = make_user("sarah3")
        self.client.force_login(user)
        response = self.client.get(
            reverse("profiles:profile_detail", kwargs={"slug": user.profile.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "sarah3")
