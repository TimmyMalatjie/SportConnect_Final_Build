from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking, Service
from bookings.services import cancel_booking, cancellation_fee
from payments.models import Payment

User = get_user_model()


def make_user(username):
    return User.objects.create_user(username, password="pw-12345-test")


def make_service(owner, **kwargs):
    defaults = dict(
        owner=owner,
        name="Sprint Session",
        duration_minutes=60,
        rate_amount=Decimal("100.00"),
    )
    defaults.update(kwargs)
    return Service.objects.create(**defaults)


def make_paid_booking(owner, service, hours_ahead=48):
    booking = Booking.objects.create(
        owner=owner,
        service=service,
        starts_at=timezone.now() + timedelta(hours=hours_ahead),
        status=Booking.Status.CONFIRMED,
    )
    payment = Payment.objects.create(
        payer=owner,
        payee=service.owner,
        purpose=Payment.Purpose.BOOKING,
        status=Payment.Status.PAID,
        amount=Decimal("100.00"),
    )
    booking.payment = payment
    booking.save(update_fields=["payment", "updated_at"])
    return booking


class CancellationFeeTests(TestCase):
    def setUp(self):
        self.provider = make_user("provider")
        self.client_user = make_user("client")

    def test_no_fee_without_policy(self):
        service = make_service(self.provider)
        booking = make_paid_booking(self.client_user, service)
        self.assertEqual(cancellation_fee(booking, actor=self.client_user), Decimal("0"))

    def test_fee_percent_of_paid_amount(self):
        service = make_service(self.provider, cancellation_fee_percent=25)
        booking = make_paid_booking(self.client_user, service)
        self.assertEqual(
            cancellation_fee(booking, actor=self.client_user), Decimal("25.00")
        )

    def test_free_window_waives_fee(self):
        service = make_service(
            self.provider,
            cancellation_fee_percent=50,
            cancellation_free_hours=24,
        )
        booking = make_paid_booking(self.client_user, service, hours_ahead=48)
        self.assertEqual(
            cancellation_fee(booking, actor=self.client_user), Decimal("0")
        )
        late = make_paid_booking(self.client_user, service, hours_ahead=12)
        self.assertEqual(
            cancellation_fee(late, actor=self.client_user), Decimal("50.00")
        )

    def test_unpaid_booking_has_no_fee(self):
        service = make_service(self.provider, cancellation_fee_percent=50)
        booking = Booking.objects.create(
            owner=self.client_user,
            service=service,
            starts_at=timezone.now() + timedelta(hours=1),
            status=Booking.Status.CONFIRMED,
        )
        self.assertEqual(
            cancellation_fee(booking, actor=self.client_user), Decimal("0")
        )

    def test_provider_cancellation_is_free(self):
        service = make_service(self.provider, cancellation_fee_percent=50)
        booking = make_paid_booking(self.client_user, service)
        self.assertEqual(
            cancellation_fee(booking, actor=self.provider), Decimal("0")
        )

    def test_cancel_booking_records_fee(self):
        service = make_service(self.provider, cancellation_fee_percent=25)
        booking = make_paid_booking(self.client_user, service)
        cancel_booking(booking, actor=self.client_user, reason="changed plans")
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.assertEqual(booking.cancellation_fee_amount, Decimal("25.00"))

    def test_cancel_booking_no_fee_records_null(self):
        service = make_service(self.provider, cancellation_fee_percent=25)
        booking = make_paid_booking(self.client_user, service)
        cancel_booking(booking, actor=self.provider)
        booking.refresh_from_db()
        self.assertIsNone(booking.cancellation_fee_amount)
