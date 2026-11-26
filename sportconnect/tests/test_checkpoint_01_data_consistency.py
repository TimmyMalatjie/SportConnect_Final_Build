"""
Checkpoint 01 – Data Consistency
Verifies that data written in one place is readable everywhere else.
Covers: profiles, bookings
"""
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

from django.test import TestCase
from django.urls import reverse

from tests.helpers import make_booking, make_service, make_user


class DataConsistencyTests(TestCase):
    def test_profile_created_with_user(self):
        user = make_user("sarah")
        self.assertTrue(hasattr(user, "profile"))
        self.assertEqual(user.profile.slug, "sarah")

    def test_booking_visible_in_list_after_creation(self):
        user = make_user("thabo")
        service = make_service(user)
        booking = make_booking(user, service)
        self.client.force_login(user)
        response = self.client.get(reverse("bookings:booking_list"))
        self.assertIn(booking, response.context["booking_list"])

    def test_booking_detail_matches_list_entry(self):
        user = make_user("lindiwe")
        service = make_service(user)
        booking = make_booking(user, service)
        self.client.force_login(user)
        response = self.client.get(booking.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, service.name)
