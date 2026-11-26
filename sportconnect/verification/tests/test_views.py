from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from verification.models import VerificationRequest

User = get_user_model()


class VerificationRequestViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("verification-owner", password="pw-test")
        cls.other = User.objects.create_user("verification-other", password="pw-test")
        cls.request = VerificationRequest.objects.create(
            user=cls.owner,
            kind=VerificationRequest.Kind.QUALIFICATION,
        )

    def test_list_links_to_request_by_public_uuid_and_has_create_action(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse("verification:verificationrequest_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            reverse(
                "verification:verificationrequest_detail",
                kwargs={"public_id": self.request.public_id},
            ),
        )
        self.assertContains(
            response, reverse("verification:verificationrequest_create")
        )

    def test_owner_can_view_and_update_pending_request(self):
        self.client.force_login(self.owner)
        detail_url = reverse(
            "verification:verificationrequest_detail",
            kwargs={"public_id": self.request.public_id},
        )

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "verification/verificationrequest_detail.html"
        )
        update_response = self.client.post(
            reverse(
                "verification:verificationrequest_update",
                kwargs={"public_id": self.request.public_id},
            ),
            {"kind": VerificationRequest.Kind.ACHIEVEMENT},
        )

        self.assertRedirects(update_response, detail_url)
        self.request.refresh_from_db()
        self.assertEqual(self.request.kind, VerificationRequest.Kind.ACHIEVEMENT)

    def test_owner_can_delete_pending_request(self):
        self.client.force_login(self.owner)
        delete_url = reverse(
            "verification:verificationrequest_delete",
            kwargs={"public_id": self.request.public_id},
        )

        self.assertEqual(self.client.get(delete_url).status_code, 200)
        response = self.client.post(delete_url)

        self.assertRedirects(
            response, reverse("verification:verificationrequest_list")
        )
        self.assertFalse(
            VerificationRequest.objects.filter(pk=self.request.pk).exists()
        )

    def test_other_user_cannot_view_update_or_delete_request(self):
        self.client.force_login(self.other)
        kwargs = {"public_id": self.request.public_id}

        self.assertEqual(
            self.client.get(
                reverse("verification:verificationrequest_detail", kwargs=kwargs)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("verification:verificationrequest_update", kwargs=kwargs)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("verification:verificationrequest_delete", kwargs=kwargs)
            ).status_code,
            404,
        )

    def test_create_assigns_owner_and_redirects_to_uuid_detail(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("verification:verificationrequest_create"),
            {"kind": VerificationRequest.Kind.IDENTITY},
        )

        created = VerificationRequest.objects.get(kind=VerificationRequest.Kind.IDENTITY)
        self.assertEqual(created.user, self.owner)
        self.assertRedirects(
            response,
            reverse(
                "verification:verificationrequest_detail",
                kwargs={"public_id": created.public_id},
            ),
        )

    def test_staff_can_review_only_pending_requests(self):
        staff_user = User.objects.create_user(
            "verification-staff", password="pw-test", is_staff=True
        )
        self.client.force_login(staff_user)

        response = self.client.post(
            reverse(
                "verification:verification_review",
                kwargs={"public_id": self.request.public_id},
            ),
            {"action": "approve", "note": ""},
        )

        self.assertRedirects(response, reverse("verification:verification_queue"))
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, VerificationRequest.Status.APPROVED)

        rejected = self.client.post(
            reverse(
                "verification:verification_review",
                kwargs={"public_id": self.request.public_id},
            ),
            {"action": "reject", "note": "Changed mind"},
        )
        self.assertEqual(rejected.status_code, 404)
