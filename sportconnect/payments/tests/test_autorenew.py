from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from payments.exceptions import PaymentStateError
from payments.models import (
    Payment, PaymentMethod, PayoutDetail, Subscription, SubscriptionPlan,
)
from payments.services import (
    charge_due_subscriptions, create_invoice, enable_auto_renew,
    remove_payment_method, save_payment_method, save_payout_detail,
)

User = get_user_model()


class PaymentMethodServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="payer", password="x")

    def test_first_method_becomes_default_and_dedupes(self):
        m1 = save_payment_method(
            owner=self.user, provider="stub", provider_token="tok_1",
            card_brand="visa", card_last4="4242",
        )
        self.assertTrue(m1.is_default)
        m2 = save_payment_method(
            owner=self.user, provider="stub", provider_token="tok_1",
        )
        self.assertEqual(m1.pk, m2.pk)
        self.assertEqual(
            PaymentMethod.objects.filter(owner=self.user).count(), 1
        )

    def test_remove_deactivates_and_detaches_subscriptions(self):
        method = save_payment_method(
            owner=self.user, provider="stub", provider_token="tok_2"
        )
        plan = SubscriptionPlan.objects.create(
            name="Pro", slug="pro", price_amount=Decimal("99.00")
        )
        sub = Subscription.objects.create(
            subscriber=self.user, plan=plan, payment_method=method,
            auto_renew=True, next_charge_at=timezone.now(),
        )
        remove_payment_method(method)
        method.refresh_from_db()
        sub.refresh_from_db()
        self.assertFalse(method.is_active)
        self.assertFalse(sub.auto_renew)
        self.assertIsNone(sub.payment_method)

    def test_charge_rejects_unsupported_provider(self):
        method = save_payment_method(
            owner=self.user, provider="payfast", provider_token="tok_pf"
        )
        with self.assertRaises(PaymentStateError):
            from payments.services import charge_payment_method

            charge_payment_method(method, amount=Decimal("10.00"))


class AutoRenewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="subber", password="x")
        self.plan = SubscriptionPlan.objects.create(
            name="Pro", slug="pro", price_amount=Decimal("99.00"),
            billing_period="monthly",
        )
        self.method = save_payment_method(
            owner=self.user, provider="stub", provider_token="tok_sub"
        )
        self.subscription = Subscription.objects.create(
            subscriber=self.user,
            plan=self.plan,
            status=Subscription.Status.ACTIVE,
            current_period_start=timezone.now() - timedelta(days=30),
            current_period_end=timezone.now() - timedelta(hours=1),
            payment_method=self.method,
            auto_renew=True,
            next_charge_at=timezone.now() - timedelta(hours=1),
        )

    def test_gated_off_by_default(self):
        self.assertEqual(charge_due_subscriptions(), [])
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.dunning_attempts, 0)

    @override_settings(SUBSCRIPTION_AUTO_RENEW=True)
    def test_due_subscription_charges_and_extends(self):
        old_end = self.subscription.current_period_end
        charged = charge_due_subscriptions()
        self.assertEqual(len(charged), 1)
        self.subscription.refresh_from_db()
        payment = Payment.objects.get(purpose=Payment.Purpose.SUBSCRIPTION)
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(payment.amount, Decimal("99.00"))
        # activate_subscription_for_payment extended the period; next charge
        # is scheduled at the new period end.
        self.assertGreater(self.subscription.current_period_end, old_end)
        self.assertEqual(self.subscription.next_charge_at,
                         self.subscription.current_period_end)
        self.assertEqual(self.subscription.dunning_attempts, 0)

    @override_settings(SUBSCRIPTION_AUTO_RENEW=True)
    def test_dunning_retries_then_past_due(self):
        with patch(
            "payments.providers.stub.StubPaymentProvider.charge_token",
            side_effect=RuntimeError("card declined"),
        ):
            charge_due_subscriptions()
            self.subscription.refresh_from_db()
            self.assertEqual(self.subscription.dunning_attempts, 1)
            self.assertEqual(self.subscription.status, Subscription.Status.PAST_DUE)
            self.assertIsNotNone(self.subscription.next_charge_at)
            # Second and third attempts.
            self.subscription.next_charge_at = timezone.now() - timedelta(minutes=1)
            self.subscription.save(update_fields=["next_charge_at"])
            charge_due_subscriptions()
            self.subscription.refresh_from_db()
            self.assertEqual(self.subscription.dunning_attempts, 2)
            self.subscription.next_charge_at = timezone.now() - timedelta(minutes=1)
            self.subscription.status = Subscription.Status.ACTIVE
            self.subscription.save(update_fields=["next_charge_at", "status"])
            charge_due_subscriptions()
            self.subscription.refresh_from_db()
            self.assertEqual(self.subscription.dunning_attempts, 3)
            self.assertEqual(self.subscription.status, Subscription.Status.PAST_DUE)
            self.assertFalse(self.subscription.auto_renew)
            self.assertIsNone(self.subscription.next_charge_at)

    @override_settings(SUBSCRIPTION_AUTO_RENEW=True)
    def test_enable_auto_renew_requires_payment_method(self):
        other = User.objects.create_user(username="nomethod", password="x")
        sub = Subscription.objects.create(
            subscriber=other, plan=self.plan,
            status=Subscription.Status.ACTIVE,
        )
        with self.assertRaises(PaymentStateError):
            enable_auto_renew(sub)


class InvoiceVatTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="client", password="x")

    def test_create_invoice_applies_sa_vat(self):
        invoice = create_invoice(
            billed_to=self.user,
            issued_by=self.user,
            lines=[
                {"description": "Consultation", "quantity": 2, "unit_amount": "500.00"},
                {"description": "Report", "quantity": 1, "unit_amount": "100.00",
                 "tax_rate": "0"},
            ],
        )
        # subtotal = 1000 + 100 = 1100; VAT 15% on 1000 = 150
        self.assertEqual(invoice.subtotal_amount, Decimal("1100.00"))
        self.assertEqual(invoice.tax_amount, Decimal("150.00"))
        self.assertEqual(invoice.total_amount, Decimal("1250.00"))
        self.assertTrue(invoice.invoice_number.startswith("INV-"))


class PayoutDetailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="pro", password="x")

    def test_save_and_encrypt_account_number(self):
        save_payout_detail(
            self.user,
            bank_name="FNB",
            account_holder="Pro User",
            account_number="1234567890",
            branch_code="250655",
            account_type=PayoutDetail.AccountType.CURRENT,
            reference="pro",
        )
        detail = PayoutDetail.objects.get(user=self.user)
        self.assertEqual(detail.account_number, "1234567890")
        # Raw DB value must not contain the plaintext account number.
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT account_number FROM payments_payoutdetail WHERE user_id = %s",
                [self.user.pk],
            )
            raw = cursor.fetchone()[0]
        self.assertNotIn("1234567890", raw)
