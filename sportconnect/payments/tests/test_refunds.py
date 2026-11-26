from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from payments.models import Payment, Refund
from payments.services import process_refund, request_refund

User = get_user_model()


class RefundTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.payer = User.objects.create_user("payer", password="pw-12345")
        cls.payee = User.objects.create_user("payee", password="pw-12345")
        cls.staff = User.objects.create_user("staff", password="pw-12345", is_staff=True)
        cls.payment = Payment.objects.create(
            payer=cls.payer,
            payee=cls.payee,
            purpose=Payment.Purpose.BOOKING,
            amount=Decimal("300.00"),
            status=Payment.Status.PAID,
        )

    def test_request_refund_via_view(self):
        self.client.force_login(self.payer)
        url = reverse(
            "payments:payment_refund_request",
            kwargs={"public_id": self.payment.public_id},
        )
        self.client.post(url, {"amount": "100.00", "reason": "Changed plans"})
        refund = Refund.objects.get(payment=self.payment)
        self.assertEqual(refund.amount, Decimal("100.00"))
        self.assertEqual(refund.status, Refund.Status.PENDING)

    def test_request_refund_rejects_unpaid(self):
        self.payment.status = Payment.Status.PENDING
        self.payment.save()
        with self.assertRaises(Exception):
            request_refund(self.payment, self.payer, amount=Decimal("10"))

    def test_process_refund_marks_payment_refunded_when_full(self):
        refund = request_refund(
            self.payment, self.payer, amount=Decimal("300.00"), reason="full"
        )
        process_refund(refund)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.REFUNDED)
        self.assertEqual(refund.status, Refund.Status.PROCESSED)

    def test_process_refund_partial_marks_partially_refunded(self):
        refund = request_refund(
            self.payment, self.payer, amount=Decimal("100.00"), reason="part"
        )
        process_refund(refund)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PARTIALLY_REFUNDED)

    def test_refund_process_requires_staff(self):
        refund = request_refund(self.payment, self.payer, amount=Decimal("50"))
        self.client.force_login(self.payer)
        url = reverse("payments:refund_process", kwargs={"pk": refund.pk})
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.staff)
        self.client.post(url)
        refund.refresh_from_db()
        self.assertEqual(refund.status, Refund.Status.PROCESSED)

    def test_refund_list_visible_to_payer(self):
        request_refund(self.payment, self.payer, amount=Decimal("50"))
        self.client.force_login(self.payer)
        response = self.client.get(reverse("payments:refund_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "50")
