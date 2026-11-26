from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from payments.models import Invoice, Payment

User = get_user_model()


class InvoicePaymentTests(TestCase):
    def setUp(self):
        self.biller = User.objects.create_user(username="biller", password="pw")
        self.payer = User.objects.create_user(username="payer", password="pw")
        self.outsider = User.objects.create_user(username="outsider", password="pw")
        self.invoice = Invoice.objects.create(
            billed_to=self.payer,
            issued_by=self.biller,
            status=Invoice.Status.ISSUED,
            total_amount="150.00",
            subtotal_amount="150.00",
        )

    def _pay_url(self):
        return reverse(
            "payments:invoice_pay", kwargs={"public_id": self.invoice.public_id}
        )

    def _void_url(self):
        return reverse(
            "payments:invoice_void", kwargs={"public_id": self.invoice.public_id}
        )

    def test_payer_can_create_payment_for_invoice(self):
        self.client.force_login(self.payer)
        response = self.client.post(self._pay_url())
        self.assertEqual(response.status_code, 302)
        payment = Payment.objects.get(invoice=self.invoice)
        self.assertEqual(payment.payer, self.payer)
        self.assertEqual(payment.payee, self.biller)
        self.assertEqual(payment.purpose, Payment.Purpose.INVOICE)
        self.assertEqual(str(payment.amount), "150.00")

    def test_outsider_cannot_pay_invoice(self):
        self.client.force_login(self.outsider)
        self.client.post(self._pay_url())
        self.assertFalse(Payment.objects.filter(invoice=self.invoice).exists())

    def test_paid_invoice_cannot_be_paid_again(self):
        self.invoice.status = Invoice.Status.PAID
        self.invoice.save(update_fields=["status"])
        self.client.force_login(self.payer)
        self.client.post(self._pay_url())
        self.assertFalse(Payment.objects.filter(invoice=self.invoice).exists())

    def test_issuer_can_void_invoice(self):
        self.client.force_login(self.biller)
        response = self.client.post(self._void_url())
        self.assertEqual(response.status_code, 302)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.VOID)

    def test_outsider_cannot_void_invoice(self):
        self.client.force_login(self.outsider)
        self.client.post(self._void_url())
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.ISSUED)

    def test_paid_payment_marks_invoice_paid(self):
        from payments.services import capture_payment, create_invoice_payment

        payment = create_invoice_payment(self.invoice)
        capture_payment(payment)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.PAID)
