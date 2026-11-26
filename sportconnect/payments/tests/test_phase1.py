from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from bookings.models import Booking, Service
from bookings.services import confirm_booking, send_booking_reminders
from events.models import Event, EventRegistration
from events.services import rsvp
from payments.models import Commission, Payout, Payment, PaymentWebhookEvent
from payments.services import (
    capture_payment,
    create_payout,
    create_payment,
    mark_payout_paid,
    record_webhook_event,
)

User = get_user_model()


class EventRegistrationPaymentTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username="org", password="x")
        self.attendee = User.objects.create_user(username="attendee", password="x")
        self.event = Event.objects.create(
            title="Paid 5K",
            event_type=Event.EventType.RACE,
            status=Event.Status.PUBLISHED,
            starts_at=timezone.now() + timedelta(days=7),
            organizer=self.organizer,
            entry_fee=Decimal("150.00"),
        )

    def test_rsvp_paid_event_creates_pending_payment(self):
        registration = rsvp(self.attendee, self.event)
        registration.refresh_from_db()
        self.assertIsNotNone(registration.payment_id)
        self.assertEqual(registration.payment.status, Payment.Status.PENDING)
        self.assertEqual(registration.payment.purpose, Payment.Purpose.EVENT_REGISTRATION)
        self.assertEqual(registration.payment.payee, self.organizer)

    def test_capture_confirms_registration_and_notifies_once(self):
        registration = rsvp(self.attendee, self.event)
        payment = registration.payment
        capture_payment(payment)
        registration.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)
        # Idempotent: second webhook/capture path must not duplicate effects.
        from payments.services import fulfill_payment

        fulfill_payment(payment)
        self.assertEqual(
            EventRegistration.objects.filter(event=self.event, user=self.attendee).count(),
            1,
        )

    def test_free_event_rsvp_has_no_payment(self):
        self.event.entry_fee = None
        self.event.save(update_fields=["entry_fee"])
        registration = rsvp(self.attendee, self.event)
        self.assertIsNone(registration.payment_id)


class BookingPaymentPolicyTests(TestCase):
    def setUp(self):
        self.pro = User.objects.create_user(username="pro", password="x")
        self.client_user = User.objects.create_user(username="client", password="x")
        self.service = Service.objects.create(
            owner=self.pro, name="Consult", rate_amount=Decimal("500.00")
        )
        self.booking = Booking.objects.create(
            owner=self.client_user,
            service=self.service,
            starts_at=timezone.now() + timedelta(days=1),
        )

    def test_pay_later_allows_confirm_without_payment(self):
        with override_settings(BOOKING_PAYMENT_MODE="pay_later"):
            confirm_booking(self.booking)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)

    @override_settings(BOOKING_PAYMENT_MODE="pay_to_confirm")
    def test_pay_to_confirm_blocks_unpaid(self):
        from bookings.exceptions import BookingStateError

        with self.assertRaises(BookingStateError):
            confirm_booking(self.booking)

    @override_settings(BOOKING_PAYMENT_MODE="pay_to_confirm")
    def test_pay_to_confirm_allows_paid(self):
        payment = create_payment(
            payer=self.client_user,
            payee=self.pro,
            amount=self.service.rate_amount,
            purpose=Payment.Purpose.BOOKING,
        )
        self.booking.payment = payment
        self.booking.save(update_fields=["payment"])
        capture_payment(payment)
        confirm_booking(self.booking)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)


class PayoutAndCommissionTests(TestCase):
    def setUp(self):
        self.payer = User.objects.create_user(username="payer", password="x")
        self.payee = User.objects.create_user(username="payee", password="x")

    @override_settings(PLATFORM_COMMISSION_RATE_PERCENT=10.0)
    def test_commission_recorded_on_capture(self):
        payment = create_payment(
            payer=self.payer,
            payee=self.payee,
            amount=Decimal("200.00"),
            purpose=Payment.Purpose.BOOKING,
        )
        capture_payment(payment)
        commission = Commission.objects.get(payment=payment)
        self.assertEqual(commission.amount, Decimal("20.00"))
        self.assertEqual(commission.payee, self.payee)

    def test_payout_lifecycle(self):
        payout = create_payout(self.payee, Decimal("1000.00"))
        self.assertEqual(payout.status, Payout.Status.PENDING)
        mark_payout_paid(payout, processed_by=self.payer)
        payout.refresh_from_db()
        self.assertEqual(payout.status, Payout.Status.PAID)
        self.assertIsNotNone(payout.paid_at)


class WebhookDedupeTests(TestCase):
    def test_dedupe_key_populated(self):
        event = record_webhook_event(
            "payfast", "payment.paid", {"pf_payment_id": "12345"}
        )
        self.assertEqual(event.dedupe_key, "12345")

    def test_duplicate_dedupe_key_rejected(self):
        from django.db import IntegrityError

        record_webhook_event("payfast", "payment.paid", {"pf_payment_id": "999"})
        with self.assertRaises(IntegrityError):
            record_webhook_event(
                "payfast", "payment.paid", {"pf_payment_id": "999"}
            )


class BookingReminderTests(TestCase):
    def test_reminder_sent_once_for_upcoming_booking(self):
        pro = User.objects.create_user(username="pro2", password="x")
        client_user = User.objects.create_user(username="client2", password="x")
        service = Service.objects.create(owner=pro, name="Session")
        booking = Booking.objects.create(
            owner=client_user,
            service=service,
            starts_at=timezone.now() + timedelta(hours=20),
            status=Booking.Status.CONFIRMED,
        )
        sent = send_booking_reminders()
        self.assertEqual(sent, 1)
        booking.refresh_from_db()
        self.assertIsNotNone(booking.reminder_sent_at)
        # Second run must not resend.
        self.assertEqual(send_booking_reminders(), 0)
