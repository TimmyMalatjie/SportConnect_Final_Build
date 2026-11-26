"""
Checkpoint 03 – Authentication & Authorisation
Verifies login gates and role-based access.
Covers: accounts, bookings
"""
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

from django.test import TestCase
from django.urls import reverse

from tests.helpers import make_user


class AuthorisationTests(TestCase):
    def test_login_page_returns_200(self):
        self.assertEqual(self.client.get(reverse("accounts:login")).status_code, 200)

    def test_unauthenticated_booking_create_redirects_to_login(self):
        url = reverse("bookings:booking_create")
        response = self.client.get(url)
        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={url}",
            fetch_redirect_response=False,
        )

    def test_authenticated_user_can_reach_booking_list(self):
        user = make_user("zanele")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("bookings:booking_list")).status_code, 200)
