from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.models import TimeStampedModel, VisibilityModel
from connections.managers import TrainingCircleManager


class TrainingCircle(TimeStampedModel, VisibilityModel):
    objects = TrainingCircleManager()

    class JoinPolicy(models.TextChoices):
        PUBLIC = "public", "Public"
        REQUEST = "request", "Request to join"
        INVITE_ONLY = "invite_only", "Invite only"

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="training_circles",
    )
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="training_circles",
    )
    description = models.TextField(blank=True)
    focus_area = models.CharField(max_length=120, blank=True)
    target_goal = models.CharField(max_length=200, blank=True)
    join_policy = models.CharField(
        max_length=15, choices=JoinPolicy, default=JoinPolicy.PUBLIC
    )
    avatar = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="trainingcircle_avatars",
    )
    cover_image = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="trainingcircle_cover_images",
    )
    member_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("connections:trainingcircle_detail", kwargs={"slug": self.slug})
