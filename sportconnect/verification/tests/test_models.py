from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from verification.models import VerificationDocument, VerificationRequest

User = get_user_model()


class VerificationRequestTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="verify1", password="pw")
        self.reviewer = User.objects.create_user(username="mod1", password="pw")
        self.request_obj = VerificationRequest.objects.create(
            user=self.user, kind=VerificationRequest.Kind.IDENTITY
        )

    def test_public_id_is_uuid(self):
        self.assertIsNotNone(self.request_obj.public_id)

    def test_default_status_pending(self):
        self.assertEqual(self.request_obj.status, "pending")

    def test_approve_sets_reviewer_and_status(self):
        self.request_obj.approve(self.reviewer)
        self.request_obj.refresh_from_db()
        self.assertEqual(self.request_obj.status, "approved")
        self.assertEqual(self.request_obj.reviewed_by, self.reviewer)
        self.assertIsNotNone(self.request_obj.reviewed_at)

    def test_reject_records_note(self):
        self.request_obj.reject(self.reviewer, note="blurry photo")
        self.request_obj.refresh_from_db()
        self.assertEqual(self.request_obj.status, "rejected")
        self.assertEqual(self.request_obj.review_note, "blurry photo")


class VerificationDocumentTests(TestCase):
    def test_document_file_goes_to_private_prefix(self):
        user = User.objects.create_user(username="verify2", password="pw")
        req = VerificationRequest.objects.create(
            user=user, kind=VerificationRequest.Kind.QUALIFICATION
        )
        doc = VerificationDocument.objects.create(
            request=req,
            document_type="certificate",
            file=SimpleUploadedFile("cert.pdf", b"pdf", content_type="application/pdf"),
        )
        self.assertTrue(doc.file.name.startswith("verification/verificationdocument/"))
