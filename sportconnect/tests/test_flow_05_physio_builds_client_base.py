from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking, Service
from health.models import HealthProvider
from profiles.models import Profile

User = get_user_model()


class PhysioServicesFlowTests(TestCase):
    """Flow 5: physio offers services and builds a client base."""

    def setUp(self):
        self.physio = User.objects.create_user(username="physio1", password="pw", signup_role="professional")
        self.client_user = User.objects.create_user(username="patient1", password="pw")
        HealthProvider.objects.create(
            user=self.physio, provider_type="physio", practice_name="Restore Physio",
        )
        self.service = Service.objects.create(
            owner=self.physio, name="Physio consultation", duration_minutes=45,
        )

    def test_physio_provider_profile_created(self):
        provider = HealthProvider.objects.get(user=self.physio)
        self.assertEqual(provider.provider_type, "physio")
        self.assertEqual(provider.practice_name, "Restore Physio")

    def test_client_books_physio_service(self):
        booking = Booking.objects.create(
            owner=self.client_user, service=self.service,
            starts_at=timezone.now() + timezone.timedelta(days=2),
        )
        self.assertEqual(booking.status, "pending")
        self.assertEqual(booking.service.owner, self.physio)

    def test_client_base_grows_with_bookings(self):
        Booking.objects.create(
            owner=self.client_user, service=self.service,
            starts_at=timezone.now() + timezone.timedelta(days=1),
        )
        other = User.objects.create_user(username="patient2", password="pw")
        Booking.objects.create(
            owner=other, service=self.service,
            starts_at=timezone.now() + timezone.timedelta(days=3),
        )
        self.assertEqual(self.service.bookings.count(), 2)
        self.assertEqual(
            len({b.owner_id for b in self.service.bookings.all()}), 2,
        )
