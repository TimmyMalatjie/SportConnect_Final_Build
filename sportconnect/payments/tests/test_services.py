from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from payments.exceptions import PaymentStateError
from payments.models import Payment, PaymentWebhookEvent, Subscription, SubscriptionPlan
from payments.services import (
    capture_payment,
    create_payment,
    expire_subscriptions,
    process_webhook_event,
    record_webhook_event,
    request_refund,
)

User = get_user_model()


class PaymentServiceTests(TestCase):
    def setUp(self):
        self.payer = User.objects.create_user(username="payer", password="x")
        self.payee = User.objects.create_user(username="payee", password="x")

    def _payment(self, amount="100.00"):
        return create_payment(
            payer=self.payer,
            payee=self.payee,
            amount=Decimal(amount),
            purpose=Payment.Purpose.OTHER,
        )

    def test_create_payment_is_pending(self):
        payment = self._payment()
        self.assertEqual(payment.status, Payment.Status.PENDING)

    def test_capture_marks_paid(self):
        payment = self._payment()
        capture_payment(payment, provider_reference="ref-1")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertIsNotNone(payment.paid_at)
        self.assertEqual(payment.provider_reference, "ref-1")

    def test_cannot_capture_non_pending(self):
        payment = self._payment()
        capture_payment(payment)
        with self.assertRaises(PaymentStateError):
            capture_payment(payment)

    def test_webhook_paid_captures_payment(self):
        payment = self._payment()
        payment.provider_reference = "ref-x"
        payment.save(update_fields=["provider_reference"])
        event = record_webhook_event(
            "stub",
            "payment.paid",
            {"provider_reference": "ref-x"},
        )
        process_webhook_event(event)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)
        event.refresh_from_db()
        self.assertIsNotNone(event.processed_at)

    def test_webhook_processing_is_idempotent(self):
        payment = self._payment()
        payment.provider_reference = "ref-y"
        payment.save(update_fields=["provider_reference"])
        event = record_webhook_event(
            "stub", "payment.paid", {"provider_reference": "ref-y"}
        )
        process_webhook_event(event)
        # Second pass must not error or double-apply.
        process_webhook_event(event)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)

    def test_webhook_failed_marks_payment_failed(self):
        payment = self._payment()
        event = record_webhook_event(
            "stub",
            "payment.failed",
            {"provider_reference": ""},
            payment=payment,
        )
        process_webhook_event(event)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.FAILED)

    def test_refund_capped_at_payment_amount(self):
        payment = self._payment("50.00")
        capture_payment(payment)
        with self.assertRaises(PaymentStateError):
            request_refund(payment, self.payee, amount=Decimal("60.00"))
        refund = request_refund(payment, self.payee, amount=Decimal("20.00"))
        self.assertEqual(refund.amount, Decimal("20.00"))


class SubscriptionExpiryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="subuser", password="x")
        self.plan = SubscriptionPlan.objects.create(
            name="Pro", slug="pro", price_amount=Decimal("99.00")
        )

    def test_expire_subscriptions_marks_past_due(self):
        from django.utils import timezone
        from datetime import timedelta

        subscription = Subscription.objects.create(
            subscriber=self.user,
            plan=self.plan,
            status=Subscription.Status.ACTIVE,
            current_period_end=timezone.now() - timedelta(days=1),
        )
        count = expire_subscriptions()
        subscription.refresh_from_db()
        self.assertEqual(count, 1)
        self.assertEqual(subscription.status, Subscription.Status.EXPIRED)
