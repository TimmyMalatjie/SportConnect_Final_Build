from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from taxonomy.models import Interest, Sport, UserInterest

User = get_user_model()

PASSWORD = "Str0ng!Passw0rd"


def make_user(username="newbie", **kwargs):
    return User.objects.create_user(
        username=username, password=PASSWORD, email=f"{username}@example.com", **kwargs
    )


class SignupFlowTests(TestCase):
    def test_signup_logs_user_in_and_redirects_to_onboarding(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "fresh",
                "email": "fresh@example.com",
                "first_name": "Fresh",
                "last_name": "User",
                "password1": PASSWORD,
                "password2": PASSWORD,
                "signup_role": "athlete",
            },
        )
        self.assertRedirects(response, reverse("accounts:onboarding"))
        user = User.objects.get(username="fresh")
        self.assertEqual(user.first_name, "Fresh")
        self.assertIsNone(user.onboarding_completed_at)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)


class OnboardingMiddlewareTests(TestCase):
    def setUp(self):
        self.user = make_user(onboarding_completed_at=None)
        self.client.force_login(self.user)

    def test_incomplete_user_redirected_to_onboarding(self):
        response = self.client.get(reverse("core:home"))
        self.assertRedirects(response, reverse("accounts:onboarding"))

    def test_onboarding_page_itself_is_exempt(self):
        response = self.client.get(reverse("accounts:onboarding"))
        self.assertEqual(response.status_code, 200)

    def test_completed_user_not_redirected(self):
        from django.utils import timezone

        self.user.onboarding_completed_at = timezone.now()
        self.user.save(update_fields=["onboarding_completed_at"])
        response = self.client.get(reverse("accounts:onboarding"))
        self.assertRedirects(response, reverse("discovery:feed"))


class OnboardingWizardTests(TestCase):
    def setUp(self):
        self.user = make_user(onboarding_completed_at=None)
        self.client.force_login(self.user)
        # Seeded by taxonomy migration 0003.
        self.interest = Interest.objects.get(name="Trail Running")
        self.sport = Sport.objects.get(name="Athletics")

    def _post_step(self, data):
        return self.client.post(reverse("accounts:onboarding"), data)

    def test_full_wizard_completes_onboarding(self):
        r1 = self._post_step(
            {
                "first_name": "New",
                "last_name": "User",
                "bio": "Runner",
                "gender": "prefer_not_to_say",
                "location": "Cape Town",
            }
        )
        self.assertRedirects(r1, reverse("accounts:onboarding"))

        r2 = self._post_step({"interests": [self.interest.pk], "sport": self.sport.pk})
        self.assertRedirects(r2, reverse("accounts:onboarding"))

        r3 = self._post_step({})
        self.assertRedirects(r3, reverse("discovery:feed"))

        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.onboarding_completed_at)
        self.assertEqual(self.user.first_name, "New")
        self.profile = self.user.profile
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.bio, "Runner")
        self.assertEqual(self.profile.location, "Cape Town")
        self.assertTrue(
            UserInterest.objects.filter(
                user=self.user, interest=self.interest, sport__isnull=True
            ).exists()
        )
        self.assertEqual(self.profile.athlete_profile.sport, self.sport)

        # Navigation is now free and the wizard bounces home.
        self.assertEqual(self.client.get(reverse("core:home")).status_code, 200)
        self.assertRedirects(
            self.client.get(reverse("accounts:onboarding")), reverse("discovery:feed")
        )

    def test_back_action_returns_to_previous_step(self):
        self._post_step({"first_name": "Back", "last_name": "User"})
        self.client.post(
            reverse("accounts:onboarding"), {"interests": [], "sport": ""}
        )
        # Step 3 -> back to step 2 -> back to step 1.
        self.client.post(reverse("accounts:onboarding"), {"action": "back"})
        self.client.post(reverse("accounts:onboarding"), {"action": "back"})
        # Step 1 form is prefilled from session data.
        page = self.client.get(reverse("accounts:onboarding"))
        self.assertContains(page, 'value="Back"')

    def test_login_redirects_incomplete_user_to_onboarding(self):
        self.client.logout()
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "newbie", "password": PASSWORD},
        )
        self.assertRedirects(response, reverse("accounts:onboarding"))


class CompleteOnboardingServiceTests(TestCase):
    def test_syncs_interests_and_preserves_sport_scoped_rows(self):
        from django.utils import timezone

        from accounts.services import complete_onboarding
        from profiles.models import AthleteProfile

        user = make_user(onboarding_completed_at=None)
        keep = Interest.objects.create(name="Test Keep Interest")
        drop = Interest.objects.create(name="Test Drop Interest")
        UserInterest.objects.create(user=user, interest=drop, sport=None)
        sport_row = UserInterest.objects.create(
            user=user,
            interest=drop,
            sport=Sport.objects.create(name="Test Row Sport"),
        )

        complete_onboarding(
            user,
            {
                "first_name": "Svc",
                "interests": [keep.pk],
                "sport": None,
            },
        )
        user.refresh_from_db()
        self.assertIsNotNone(user.onboarding_completed_at)
        self.assertEqual(user.first_name, "Svc")
        self.assertTrue(
            UserInterest.objects.filter(
                user=user, interest=keep, sport__isnull=True
            ).exists()
        )
        self.assertFalse(
            UserInterest.objects.filter(
                user=user, interest=drop, sport__isnull=True
            ).exists()
        )
        self.assertTrue(UserInterest.objects.filter(pk=sport_row.pk).exists())
        AthleteProfile.objects.get(profile=user.profile)
