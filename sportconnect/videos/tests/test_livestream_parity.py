from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from payments.models import Payment
from videos.models import LiveStream

User = get_user_model()


class LiveStreamParityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.host = User.objects.create_user("host", password="pw-12345")
        cls.viewer = User.objects.create_user("viewer", password="pw-12345")
        cls.stream = LiveStream.objects.create(
            host=cls.host,
            title="Live match analysis",
            status=LiveStream.Status.LIVE,
            stream_url="https://example.com/stream",
        )

    def test_watch_page_renders(self):
        self.client.force_login(self.viewer)
        response = self.client.get(
            reverse("videos:livestream_watch", kwargs={"slug": self.stream.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Report this stream")

    def test_like_toggle(self):
        self.client.force_login(self.viewer)
        url = reverse("videos:livestream_like", kwargs={"slug": self.stream.slug})
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(
            Payment.objects.count(), 0
        )  # sanity: likes are not payments

    def test_donate_creates_payment_linked_to_stream(self):
        self.client.force_login(self.viewer)
        url = reverse("videos:livestream_donate", kwargs={"slug": self.stream.slug})
        self.client.post(url, {"amount": "50.00"})
        payment = Payment.objects.get(purpose=Payment.Purpose.DONATION)
        self.assertEqual(payment.livestream, self.stream)
        self.assertEqual(payment.payer, self.viewer)
        self.assertEqual(payment.payee, self.host)
        self.assertEqual(payment.amount, Decimal("50.00"))

    def test_donate_rejects_invalid_amount(self):
        self.client.force_login(self.viewer)
        url = reverse("videos:livestream_donate", kwargs={"slug": self.stream.slug})
        self.client.post(url, {"amount": "0"})
        self.assertFalse(Payment.objects.exists())
