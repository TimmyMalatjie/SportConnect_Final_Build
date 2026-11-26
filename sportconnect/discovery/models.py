from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.db import models

from core.models import TimeStampedModel


class SavedSearch(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_searches"
    )
    name = models.CharField(max_length=150)
    query = models.CharField(max_length=300)
    filters = models.JSONField(default=dict, blank=True)
    alert_enabled = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "Saved Searches"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user}: {self.name}"

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse("discovery:savedsearch_detail", kwargs={"pk": self.pk})


class SearchQueryLog(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="search_logs",
    )
    query = models.CharField(max_length=300)
    result_count = models.PositiveIntegerField(default=0)
    session_key = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.query


class FeedPreference(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="feed_preference"
    )
    interests_weight = models.PositiveSmallIntegerField(default=50)
    following_weight = models.PositiveSmallIntegerField(default=30)
    recency_weight = models.PositiveSmallIntegerField(default=20)
    muted_sports = models.ManyToManyField(
        "taxonomy.Sport", blank=True, related_name="muted_in_feeds"
    )
    # Persisted filter defaults shown on the feed page
    default_sport = models.ForeignKey(
        "taxonomy.Sport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="default_in_feeds",
    )
    default_content_type_filter = models.CharField(max_length=30, blank=True)
    followed_topics = models.JSONField(default=list, blank=True)
    suburb = models.ForeignKey(
        "locations.Suburb",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="feed_preferences",
    )
    push_trending = models.BooleanField(default=True)
    push_local_news = models.BooleanField(default=True)

    def __str__(self):
        return f"Feed prefs for {self.user}"


class Recommendation(TimeStampedModel):
    class Kind(models.TextChoices):
        USER = "user", "User"
        CONTENT = "content", "Content"
        EVENT = "event", "Event"
        JOB = "job", "Job"
        PARTNER = "partner", "Training partner"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recommendations"
    )
    kind = models.CharField(max_length=15, choices=Kind.choices)
    content_type = models.ForeignKey(
        "contenttypes.ContentType", on_delete=models.CASCADE
    )
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    score = models.FloatField(default=0)
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-score", "-created_at"]

    def __str__(self):
        return f"{self.kind} rec for {self.user}"
