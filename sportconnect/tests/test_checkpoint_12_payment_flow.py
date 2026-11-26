from django.contrib.auth import get_user_model
from django.test import TestCase

from payments.models import Payment, Refund, Subscription, SubscriptionPlan

User = get_user_model()


class PaymentFlowTests(TestCase):
    def setUp(self):
        self.payer = User.objects.create_user(username="payer1", password="pw")
        self.payee = User.objects.create_user(username="payee1", password="pw")

    def test_payment_amount_and_currency_default_zar(self):
        p = Payment.objects.create(
            payer=self.payer, payee=self.payee, purpose="booking",
            status="paid", amount="250.00",
        )
        self.assertEqual(p.currency_code, "ZAR")
        self.assertEqual(str(p.amount), "250.00")

    def test_payment_status_transitions(self):
        p = Payment.objects.create(
            payer=self.payer, purpose="donation", status="pending", amount="50.00",
        )
        p.status = "paid"
        p.save()
        self.assertEqual(p.status, "paid")

    def test_refund_links_to_payment(self):
        p = Payment.objects.create(
            payer=self.payer, purpose="booking", status="paid", amount="100.00",
        )
        r = Refund.objects.create(payment=p, amount="100.00", reason="cancelled")
        self.assertEqual(r.payment, p)

    def test_subscription_requires_plan(self):
        plan = SubscriptionPlan.objects.create(
            name="Pro", slug="pro", price_amount="99.00",
        )
        sub = Subscription.objects.create(subscriber=self.payer, plan=plan)
        self.assertEqual(sub.status, "active")
