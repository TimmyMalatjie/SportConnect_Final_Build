from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking, Service

User = get_user_model()


def make_user(username="alice"):
    return User.objects.create_user(username, password="pw-12345-test")


def make_service(owner):
    return Service.objects.create(owner=owner, name="Sprint Session", duration_minutes=60)


class BookingModelTests(TestCase):
    def test_new_booking_defaults_to_pending(self):
        owner = make_user()
        service = make_service(owner)
        booking = Booking.objects.create(
            owner=owner, service=service, starts_at=timezone.now()
        )
        self.assertEqual(booking.status, Booking.Status.PENDING)

    def test_str_contains_owner_and_service(self):
        owner = make_user()
        service = make_service(owner)
        booking = Booking.objects.create(
            owner=owner, service=service, starts_at=timezone.now()
        )
        self.assertIn("alice", str(booking))
        self.assertIn("Sprint Session", str(booking))

    def test_upcoming_excludes_pending_and_past(self):
        from datetime import timedelta

        owner = make_user()
        service = make_service(owner)
        past = Booking.objects.create(
            owner=owner, service=service,
            starts_at=timezone.now() - timedelta(days=1),
            status=Booking.Status.CONFIRMED,
        )
        pending_future = Booking.objects.create(
            owner=owner, service=service,
            starts_at=timezone.now() + timedelta(days=1),
            status=Booking.Status.PENDING,
        )
        confirmed_future = Booking.objects.create(
            owner=owner, service=service,
            starts_at=timezone.now() + timedelta(days=2),
            status=Booking.Status.CONFIRMED,
        )
        upcoming = list(Booking.objects.upcoming())
        self.assertNotIn(past, upcoming)
        self.assertNotIn(pending_future, upcoming)
        self.assertIn(confirmed_future, upcoming)
