from django.contrib.auth import get_user_model
from django.test import TestCase

from bookings.forms import BookingForm
from bookings.models import Service

User = get_user_model()


class BookingFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("alice", password="pw-12345-test")
        cls.service = Service.objects.create(
            owner=cls.owner, name="Sprint Session", duration_minutes=60
        )

    def test_past_start_time_is_invalid(self):
        form = BookingForm(data={
            "service": self.service.pk,
            "starts_at": "2000-01-01 10:00",
            "session_mode": "in_person",
            "notes": "",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("starts_at", form.errors)

    def test_future_start_time_is_valid(self):
        form = BookingForm(data={
            "service": self.service.pk,
            "starts_at": "2099-01-01 10:00",
            "session_mode": "in_person",
            "notes": "",
        })
        self.assertTrue(form.is_valid(), form.errors)

    def test_overlapping_booking_is_invalid(self):
        from datetime import datetime

        from django.utils import timezone

        from bookings.models import Booking

        starts_at = timezone.make_aware(datetime(2099, 1, 1, 10, 0))
        Booking.objects.create(
            owner=self.owner,
            service=self.service,
            starts_at=starts_at,
        )
        form = BookingForm(data={
            "service": self.service.pk,
            "starts_at": "2099-01-01 10:30",
            "session_mode": "in_person",
            "notes": "",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("__all__", form.errors)
