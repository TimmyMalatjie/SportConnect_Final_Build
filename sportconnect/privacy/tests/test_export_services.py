import io
import zipfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking, Service
from health.models import Allergy, HealthDataShare, MedicalProfile
from notifications.models import Notification
from payments.models import Payment
from posts.models import Comment, Post
from privacy.export_services import (
    _account_csv_sections,
    _health_csv_sections,
    generate_data_export,
    process_data_deletion,
)
from privacy.models import DataDeletionRequest, DataExportRequest
from profiles.models import Profile
from shop.models import Order

User = get_user_model()


def _section_map(sections):
    return {filename: (header, rows) for filename, header, rows in sections}


class ExportSectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="exporter", password="pw")
        cls.other = User.objects.create_user(username="otherexp", password="pw")
        cls.profile = Profile.objects.get(user=cls.user)
        cls.medical = MedicalProfile.objects.create(profile=cls.profile, blood_type="O+")
        Allergy.objects.create(
            medical_profile=cls.medical, substance="Peanuts", severity="severe"
        )
        HealthDataShare.objects.create(
            medical_profile=cls.medical, recipient=cls.other, purpose="rehab"
        )
        HealthDataShare.objects.create(
            medical_profile=MedicalProfile.objects.create(
                profile=Profile.objects.get(user=cls.other)
            ),
            recipient=cls.user,
            purpose="second opinion",
        )
        Payment.objects.create(
            payer=cls.user,
            payee=cls.other,
            purpose=Payment.Purpose.BOOKING,
            status=Payment.Status.PAID,
            amount="250.00",
            currency_code="ZAR",
            description="physio session",
        )
        Payment.objects.create(
            payer=cls.other,
            payee=cls.user,
            purpose=Payment.Purpose.DONATION,
            status=Payment.Status.PAID,
            amount="50.00",
            currency_code="ZAR",
        )
        cls.post = Post.objects.create(
            author=cls.user,
            body="training update",
            post_type=Post.PostType.PROGRESS,
        )
        Comment.objects.create(
            author=cls.user,
            body="nice work",
            content_type=ContentType.objects.get_for_model(Post),
            object_id=cls.post.pk,
        )
        Notification.objects.create(
            recipient=cls.user, kind=Notification.Kind.SYSTEM, title="hello"
        )

    def test_health_sections_cover_medical_records_and_shares(self):
        sections = _section_map(_health_csv_sections(self.user))

        self.assertIn("medical_profile.csv", sections)
        self.assertIn("allergies.csv", sections)
        self.assertIn("health_data_shares.csv", sections)

        allergy_rows = sections["allergies.csv"][1]
        self.assertTrue(any("Peanuts" in row for row in allergy_rows))

        share_rows = sections["health_data_shares.csv"][1]
        directions = {row[0] for row in share_rows}
        self.assertEqual(directions, {"given", "received"})

    def test_account_sections_cover_social_and_transactional_data(self):
        sections = _section_map(_account_csv_sections(self.user))

        for filename in (
            "posts.csv",
            "comments.csv",
            "payments.csv",
            "orders.csv",
            "notifications.csv",
        ):
            self.assertIn(filename, sections)

        payment_rows = sections["payments.csv"][1]
        self.assertTrue(any(row[1] == "payer" for row in payment_rows))
        self.assertTrue(any(row[1] == "payee" for row in payment_rows))

    def test_generate_data_export_writes_zip_with_new_sections(self):
        export_request = DataExportRequest.objects.create(user=self.user)

        generate_data_export(export_request)

        export_request.refresh_from_db()
        self.assertEqual(export_request.status, DataExportRequest.Status.READY)
        self.assertIsNotNone(export_request.file)

        export_request.file.file.open("rb")
        try:
            archive = zipfile.ZipFile(io.BytesIO(export_request.file.file.read()))
            names = set(archive.namelist())
        finally:
            export_request.file.file.close()

        for filename in (
            "export.json",
            "medical_profile.csv",
            "allergies.csv",
            "payments.csv",
            "posts.csv",
            "comments.csv",
        ):
            self.assertIn(filename, names)


class DeletionCoverageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="deleter", password="pw")
        cls.other = User.objects.create_user(username="keeper", password="pw")
        cls.profile = Profile.objects.get(user=cls.user)
        cls.medical = MedicalProfile.objects.create(profile=cls.profile)
        Allergy.objects.create(
            medical_profile=cls.medical, substance="Shellfish", severity="mild"
        )
        HealthDataShare.objects.create(
            medical_profile=cls.medical, recipient=cls.other, purpose="care"
        )
        other_medical = MedicalProfile.objects.create(
            profile=Profile.objects.get(user=cls.other)
        )
        cls.incoming_share = HealthDataShare.objects.create(
            medical_profile=other_medical, recipient=cls.user, purpose="view"
        )
        cls.service = Service.objects.create(owner=cls.user, name="Physio sessions")
        cls.booking = Booking.objects.create(
            owner=cls.user,
            service=cls.service,
            starts_at=timezone.now() + timedelta(days=1),
            notes="private health note",
        )
        cls.order = Order.objects.create(
            buyer=cls.user,
            total_amount="100.00",
            currency_code="ZAR",
            shipping_address="1 Secret Street",
            notes="leave at door",
        )
        cls.payment = Payment.objects.create(
            payer=cls.user,
            payee=cls.other,
            purpose=Payment.Purpose.BOOKING,
            status=Payment.Status.PAID,
            amount="100.00",
            currency_code="ZAR",
            description="booking for deleted user",
        )
        cls.post = Post.objects.create(
            author=cls.user,
            body="my private post",
            post_type=Post.PostType.PROGRESS,
        )
        cls.comment = Comment.objects.create(
            author=cls.user,
            body="my comment",
            content_type=ContentType.objects.get_for_model(Post),
            object_id=cls.post.pk,
        )
        Notification.objects.create(
            recipient=cls.user, kind=Notification.Kind.SYSTEM, title="ping"
        )

    def test_process_data_deletion_covers_health_social_and_transactional(self):
        request = DataDeletionRequest.objects.create(user=self.user)

        process_data_deletion(request)

        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertTrue(self.user.email.startswith("deleted+"))
        self.assertEqual(self.user.username, f"deleted_{self.user.pk}")

        self.assertFalse(MedicalProfile.objects.filter(profile=self.profile).exists())
        self.assertFalse(Allergy.objects.filter(medical_profile=self.medical).exists())
        self.assertFalse(HealthDataShare.objects.filter(pk=self.incoming_share.pk).exists())

        self.post.refresh_from_db()
        self.assertEqual(self.post.status, Post.Status.REMOVED)
        self.assertEqual(self.post.body, "[content removed]")
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())
        self.assertFalse(Notification.objects.filter(recipient=self.user).exists())

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.notes, "")
        self.service.refresh_from_db()
        self.assertEqual(self.service.name, "[deleted service]")
        self.assertFalse(self.service.is_active)

        self.order.refresh_from_db()
        self.assertEqual(self.order.shipping_address, "")
        self.assertEqual(self.order.notes, "")

        self.payment.refresh_from_db()
        self.assertEqual(self.payment.description, "")
        self.assertEqual(self.payment.status, Payment.Status.PAID)
