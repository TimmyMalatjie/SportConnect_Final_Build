from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from core.models import TimeStampedModel, VisibilityModel
from videos.managers import VideoManager


class Video(TimeStampedModel, VisibilityModel):
    objects = VideoManager()

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCHEDULED = "scheduled", "Scheduled"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"
        REMOVED = "removed", "Removed"

    class SkillLevel(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    uploader = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="videos"
    )
    title = models.CharField(max_length=250)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    description = models.TextField(blank=True)
    video_asset = models.ForeignKey(
        "media.MediaAsset", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="videos",
    )
    thumbnail_asset = models.ForeignKey(
        "media.MediaAsset", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="video_thumbnails",
    )
    sport = models.ForeignKey(
        "taxonomy.Sport", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="videos",
    )
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.DRAFT)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    view_count = models.PositiveIntegerField(default=0)
    published_at = models.DateTimeField(null=True, blank=True)
    skill_level = models.CharField(
        max_length=15,
        choices=SkillLevel,
        default=SkillLevel.BEGINNER,
    )
    topic = models.CharField(max_length=100, blank=True)
    expert_verified = models.BooleanField(default=False)
    tags = models.JSONField(default=list, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)
    embed_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:260]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("videos:video_detail", kwargs={"pk": self.pk})

    def __str__(self):
        return self.title


