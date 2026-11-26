from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.models import (
    GeoTaggedModel,
    SeoModel,
    SoftDeleteModel,
    TimeStampedModel,
    VisibilityModel,
)
from posts.managers import PostManager


class Post(
    TimeStampedModel, VisibilityModel, GeoTaggedModel, SeoModel, SoftDeleteModel
):
    objects = PostManager()

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCHEDULED = "scheduled", "Scheduled"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"
        REMOVED = "removed", "Removed"

    class PostType(models.TextChoices):
        TRAINING_UPDATE = "training_update", "Training Update"
        PROGRESS = "progress", "Progress"
        TECHNIQUE_VIDEO = "technique_video", "Technique Video"
        ACHIEVEMENT = "achievement", "Achievement"
        EVENT_RECAP = "event_recap", "Event Recap"
        NUTRITION = "nutrition", "Nutrition"
        RECOVERY_TIP = "recovery_tip", "Recovery Tip"
        MOTIVATION = "motivation", "Motivation"
        NEWS = "news", "Local sports news"
        INDUSTRY_NEWS = "industry_news", "Industry news"
        ATHLETE_SPOTLIGHT = "athlete_spotlight", "Athlete spotlight"
        INTERVIEW = "interview", "Interview"
        TRAINING_TIP = "training_tip", "Training tip"
        OFFICIAL_UPDATE = "official_update", "Official update"
        COMMUNITY_COVERAGE = "community_coverage", "Community coverage"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    body = models.TextField()
    external_video_url = models.URLField(blank=True)
    post_type = models.CharField(max_length=20, choices=PostType)
    status = models.CharField(
        max_length=10, choices=Status, default=Status.PUBLISHED
    )
    publish_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    is_featured = models.BooleanField(default=False)
    metrics = models.JSONField(default=list, blank=True)
    reaction_count = models.PositiveIntegerField(default=0)
    comment_count = models.PositiveIntegerField(default=0)
    hashtags = models.ManyToManyField(
        "taxonomy.Hashtag", blank=True, related_name="posts"
    )
    interests = models.ManyToManyField(
        "taxonomy.Interest", blank=True, related_name="posts"
    )
    shared_post = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reposts",
    )
    tagged_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="tagged_posts"
    )
    sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="news_posts",
    )
    music_playlist = models.ForeignKey(
        "music.MusicPlaylist",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    workout_session = models.ForeignKey(
        "training.WorkoutSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    topic = models.CharField(max_length=100, blank=True)
    suburb = models.ForeignKey(
        "locations.Suburb",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self):
        return f"Post by {self.author} ({self.post_type})"

    def get_absolute_url(self):
        return reverse("posts:post_detail", kwargs={"pk": self.pk})

    def mark_published(self):
        self.status = self.Status.PUBLISHED
        self.published_at = self.published_at or timezone.now()
        self.publish_at = None
        self.save(
            update_fields=["status", "published_at", "publish_at", "updated_at"]
        )

