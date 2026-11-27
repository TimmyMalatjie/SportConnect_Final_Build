import uuid
from pathlib import Path

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


def media_asset_file_upload_path(instance, filename):
    ext = Path(filename).suffix.lower()
    return (
        f"media/mediaasset/{instance.created_at:%Y/%m}/"
        f"{uuid.uuid4().hex}{ext}"
    )


def media_rendition_file_upload_path(instance, filename):
    ext = Path(filename).suffix.lower()
    return (
        f"media/mediarendition/{instance.created_at:%Y/%m}/"
        f"{uuid.uuid4().hex}{ext}"
    )


class MediaAsset(TimeStampedModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="media_assets",
    )
    file = models.FileField(upload_to=media_asset_file_upload_path)
    alt_text = models.CharField(max_length=300, blank=True)
    mime_type = models.CharField(max_length=100, blank=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)

    IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg")
    VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm", ".avi", ".mkv")
    AUDIO_EXTENSIONS = (".mp3", ".wav", ".ogg", ".m4a", ".flac")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"MediaAsset {self.pk} ({self.file.name})"

    @property
    def original_filename(self):
        return Path(self.file.name).name if self.file else ""

    @property
    def file_size(self):
        try:
            return self.file.size if self.file else 0
        except (OSError, ValueError):
            return 0

    @property
    def is_image(self):
        return self._matches("image/", self.IMAGE_EXTENSIONS)

    @property
    def is_video(self):
        return self._matches("video/", self.VIDEO_EXTENSIONS)

    @property
    def is_audio(self):
        return self._matches("audio/", self.AUDIO_EXTENSIONS)

    def _matches(self, mime_prefix, extensions):
        if self.mime_type and self.mime_type.startswith(mime_prefix):
            return True
        name = (self.file.name if self.file else "").lower()
        return name.endswith(extensions)

    def get_file_type(self):
        if self.mime_type:
            return self.mime_type
        ext = Path(self.file.name).suffix.lower() if self.file else ""
        return ext.lstrip(".") or "file"

    def get_absolute_url(self):
        from django.urls import reverse

        return reverse("media:mediaasset_detail", kwargs={"pk": self.pk})


class MediaRendition(TimeStampedModel):
    class Variant(models.TextChoices):
        THUMBNAIL = "thumbnail", "Thumbnail"
        SMALL = "small", "Small"
        MEDIUM = "medium", "Medium"
        LARGE = "large", "Large"
        ORIGINAL = "original", "Original"

    asset = models.ForeignKey(
        MediaAsset, on_delete=models.CASCADE, related_name="renditions"
    )
    variant = models.CharField(max_length=50, choices=Variant)
    file = models.FileField(upload_to=media_rendition_file_upload_path)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["variant"]
        constraints = [
            models.UniqueConstraint(
                fields=["asset", "variant"], name="uniq_mediarendition_asset_variant"
            )
        ]

    def __str__(self):
        return f"{self.variant} of MediaAsset {self.asset_id}"


class MediaProcessingJob(TimeStampedModel):
    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    class JobKind(models.TextChoices):
        THUMBNAIL = "thumbnail", "Thumbnail"
        VIDEO = "video", "Video"
        TRANSCODE = "transcode", "Transcode"
        HLS = "hls", "HLS"
        VIDEO_TRIM = "video_trim", "Video trim"
        OPTIMIZE = "optimize", "Optimize"

    asset = models.ForeignKey(
        MediaAsset, on_delete=models.CASCADE, related_name="processing_jobs"
    )
    kind = models.CharField(max_length=50, choices=JobKind)
    status = models.CharField(
        max_length=15, choices=Status, default=Status.UPLOADED
    )
    error_message = models.TextField(blank=True)
    params = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind} for MediaAsset {self.asset_id} ({self.status})"

    def mark_ready(self):
        self.status = self.Status.READY
        self.save(update_fields=["status", "updated_at"])

    def mark_failed(self, error_message=""):
        self.status = self.Status.FAILED
        self.error_message = error_message
        self.save(update_fields=["status", "error_message", "updated_at"])
