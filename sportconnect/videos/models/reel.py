from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.models import TimeStampedModel, VisibilityModel
from videos.managers import ReelManager


class Reel(TimeStampedModel, VisibilityModel):
    objects = ReelManager()

    uploader = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reels"
    )
    video_asset = models.ForeignKey(
        "media.MediaAsset", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reels",
    )
    caption = models.TextField(blank=True)
    hashtags = models.ManyToManyField(
        "taxonomy.Hashtag", blank=True, related_name="reels"
    )
    sport = models.ForeignKey(
        "taxonomy.Sport", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reels",
    )
    view_count = models.PositiveIntegerField(default=0)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self):
        return f"Reel {self.pk} by {self.uploader}"

    def get_absolute_url(self):
        return reverse("videos:reel_detail", kwargs={"pk": self.pk})

    def mark_published(self):
        if self.published_at is None:
            self.published_at = timezone.now()
            self.save(update_fields=["published_at", "updated_at"])
        return self
