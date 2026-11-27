from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from core.models import TimeStampedModel, VisibilityModel
from videos.managers import LiveStreamManager


class LiveStream(TimeStampedModel, VisibilityModel):
    objects = LiveStreamManager()

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        LIVE = "live", "Live"
        ENDED = "ended", "Ended"
        ARCHIVED = "archived", "Archived"

    class StreamType(models.TextChoices):
        EVENT = "event", "Event"
        TRAINING = "training", "Training"
        WORKSHOP = "workshop", "Workshop"
        QA = "qa", "Q&A"
        WEBINAR = "webinar", "Webinar"

    class Provider(models.TextChoices):
        MANUAL = "manual", "Manual / embedded URL"
        LIVEKIT = "livekit", "LiveKit"
        MUX = "mux", "Mux"
        YOUTUBE = "youtube", "YouTube"

    class Quality(models.TextChoices):
        AUTO = "auto", "Auto"
        HD_720P = "720p", "720p"
        HD_1080P = "1080p", "1080p"
        UHD_4K = "4k", "4K"

    class Level(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"
        PRO = "pro", "Pro"

    host = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="live_streams"
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.SCHEDULED)
    stream_type = models.CharField(max_length=15, choices=StreamType.choices, default=StreamType.EVENT)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    stream_url = models.URLField(blank=True)
    provider = models.CharField(
        max_length=15, choices=Provider.choices, default=Provider.MANUAL
    )
    provider_stream_id = models.CharField(max_length=200, blank=True)
    ingest_url = models.URLField(blank=True)
    viewer_count = models.PositiveIntegerField(default=0)
    replay_video = models.ForeignKey(
        "Video",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_livestream",
    )
    recording_url = models.URLField(blank=True)
    recording_enabled = models.BooleanField(default=True)
    auto_archive = models.BooleanField(default=True)
    quality = models.CharField(
        max_length=20,
        choices=Quality,
        default=Quality.AUTO,
    )
    allow_mobile_streaming = models.BooleanField(default=True)
    allow_screen_sharing = models.BooleanField(default=False)
    sport = models.ForeignKey(
        "taxonomy.Sport", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="livestreams",
    )
    venue = models.ForeignKey(
        "locations.Venue", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="livestreams",
    )
    linked_event = models.ForeignKey(
        "events.Event", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="livestreams",
    )
    league = models.CharField(max_length=120, blank=True)
    level = models.CharField(
        max_length=15,
        choices=Level,
        blank=True,
    )
    home_score = models.PositiveSmallIntegerField(null=True, blank=True)
    away_score = models.PositiveSmallIntegerField(null=True, blank=True)
    home_team = models.CharField(max_length=120, blank=True)
    away_team = models.CharField(max_length=120, blank=True)
    tags = models.ManyToManyField(
        "taxonomy.Hashtag", blank=True, related_name="livestreams"
    )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:200]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("videos:livestream_detail", kwargs={"slug": self.slug})

    def get_watch_url(self):
        return reverse("videos:livestream_watch", kwargs={"slug": self.slug})

    def __str__(self):
        return self.title


