import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel
from core.storage import get_private_storage


def verification_document_file_upload_path(instance, filename):
    ext = Path(filename).suffix.lower()
    return (
        f"verification/verificationdocument/{instance.created_at:%Y/%m}/"
        f"{uuid.uuid4().hex}{ext}"
    )


class VerificationRequest(TimeStampedModel):
    class Kind(models.TextChoices):
        IDENTITY = "identity", "Identity"
        EMAIL = "email", "Email"
        PHONE = "phone", "Phone"
        QUALIFICATION = "qualification", "Qualification"
        ORGANIZATION = "organization", "Organization"
        ACHIEVEMENT = "achievement", "Achievement"
        COMPETITION_RESULT = "competition_result", "Competition Result"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        EXPIRED = "expired", "Expired"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="verification_requests",
    )
    kind = models.CharField(max_length=30, choices=Kind)
    status = models.CharField(max_length=15, choices=Status, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_verification_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)
    official_result_url = models.URLField(blank=True)
    witness = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="witnessed_verification_requests",
    )
    timing_chip_data = models.JSONField(default=dict, blank=True)
    organizer_confirmed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} verification for {self.user} ({self.status})"

    def approve(self, reviewer):
        self.status = self.Status.APPROVED
        self.reviewed_by = reviewer
        self.reviewed_at = timezone.now()
        self.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])

    def reject(self, reviewer, note=""):
        self.status = self.Status.REJECTED
        self.reviewed_by = reviewer
        self.reviewed_at = timezone.now()
        self.review_note = note
        self.save(
            update_fields=[
                "status", "reviewed_by", "reviewed_at", "review_note", "updated_at"
            ]
        )


class VerificationDocument(TimeStampedModel):
    class DocumentType(models.TextChoices):
        PASSPORT = "passport", "Passport"
        ID_CARD = "id_card", "ID card"
        DRIVERS_LICENSE = "drivers_license", "Driver's licence"
        CERTIFICATE = "certificate", "Certificate"
        MEDICAL_REPORT = "medical_report", "Medical report"
        OTHER = "other", "Other"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    request = models.ForeignKey(
        VerificationRequest,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    document_type = models.CharField(max_length=50, choices=DocumentType)
    # Verification evidence is sensitive identity data: it is stored through
    # this dedicated private FileField (not media.MediaAsset) so it never gets
    # renditions, public URLs, or media-pipeline processing. Downloads are
    # served only through the authorised verification_document_download view.
    file = models.FileField(
        upload_to=verification_document_file_upload_path,
        storage=get_private_storage,
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.document_type} for request {self.request.public_id}"
