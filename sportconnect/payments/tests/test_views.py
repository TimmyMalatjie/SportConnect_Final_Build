from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from payments.models import Payment

User = get_user_model()


class PaymentViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.payer = User.objects.create_user("payer", password="pw-12345-test")
        cls.payee = User.objects.create_user("payee", password="pw-12345-test")
        cls.other = User.objects.create_user("other", password="pw-12345-test")
        cls.payment = Payment.objects.create(
            payer=cls.payer,
            payee=cls.payee,
            purpose=Payment.Purpose.BOOKING,
            amount="250.00",
            description="Coaching session",
        )

    def test_list_links_using_private_public_id(self):
        self.client.force_login(self.payer)

        response = self.client.get(reverse("payments:payment_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            reverse(
                "payments:payment_detail",
                kwargs={"public_id": self.payment.public_id},
            ),
        )

    def test_list_is_limited_to_participant_and_supports_status_filter(self):
        unrelated = Payment.objects.create(
            payer=self.other,
            amount="10.00",
            status=Payment.Status.PENDING,
        )
        self.client.force_login(self.payer)

        response = self.client.get(
            reverse("payments:payment_list"), {"status": Payment.Status.PAID}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["payment_list"]), [])
        self.assertNotContains(response, str(unrelated.public_id))

    def test_participant_can_view_details_and_capture_pending_payment(self):
        self.client.force_login(self.payer)
        detail_url = reverse(
            "payments:payment_detail",
            kwargs={"public_id": self.payment.public_id},
        )

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ZAR 250.00")
        self.assertContains(
            response,
            reverse(
                "payments:payment_capture",
                kwargs={"public_id": self.payment.public_id},
            ),
        )

        capture_response = self.client.post(
            reverse(
                "payments:payment_capture",
                kwargs={"public_id": self.payment.public_id},
            )
        )

        self.assertRedirects(capture_response, detail_url)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PAID)

    def test_nonparticipant_cannot_view_or_capture_payment(self):
        self.client.force_login(self.other)
        detail_url = reverse(
            "payments:payment_detail",
            kwargs={"public_id": self.payment.public_id},
        )

        self.assertEqual(self.client.get(detail_url).status_code, 404)
        self.assertEqual(
            self.client.post(
                reverse(
                    "payments:payment_capture",
                    kwargs={"public_id": self.payment.public_id},
                )
            ).status_code,
            404,
        )

    def test_capture_is_post_only(self):
        self.client.force_login(self.payer)

        response = self.client.get(
            reverse(
                "payments:payment_capture",
                kwargs={"public_id": self.payment.public_id},
            )
        )

        self.assertEqual(response.status_code, 405)
