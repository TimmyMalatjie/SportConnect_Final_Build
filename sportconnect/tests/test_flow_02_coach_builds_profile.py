"""
Flow 02 – Coach Builds Professional Profile & Gets Clients
Mirrors the Thabo / Cape Town sprint coach scenario from the spec.
"""
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from bookings.models import Service
from tests.helpers import make_booking, make_service, make_user


class CoachBuildsProfileTests(TestCase):
    def test_coach_signup_role_stored_correctly(self):
        coach = make_user("thabo", role=User.SignupRole.COACH)
        self.assertEqual(coach.signup_role, User.SignupRole.COACH)

    def test_coach_can_create_service(self):
        coach = make_user("thabo2", role=User.SignupRole.COACH)
        service = make_service(coach, name="Sprint Technique Session")
        self.assertEqual(Service.objects.filter(owner=coach).count(), 1)
        self.assertEqual(service.name, "Sprint Technique Session")

    def test_client_can_book_coach_service(self):
        coach = make_user("thabo3", role=User.SignupRole.COACH)
        client = make_user("sipho")
        service = make_service(coach, name="100m Coaching")
        booking = make_booking(client, service)
        self.client.force_login(client)
        response = self.client.get(booking.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "100m Coaching")
