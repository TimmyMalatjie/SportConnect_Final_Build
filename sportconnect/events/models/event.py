from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.models import GeoTaggedModel, SeoModel, TimeStampedModel, VisibilityModel
from core.seo import unique_slug

from .eventseries import EventSeries
from events.managers import EventManager


class Event(TimeStampedModel, VisibilityModel, GeoTaggedModel, SeoModel):
    objects = EventManager()

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    class EventType(models.TextChoices):
        RACE = "race", "Race"
        COMPETITION = "competition", "Competition"
        CAMP = "camp", "Camp"
        WORKSHOP = "workshop", "Workshop"
        TRAINING = "training", "Training"
        GUEST_SPEAKER = "guest_speaker", "Guest Speaker"
        SOCIAL = "social", "Social"
        FUNDRAISER = "fundraiser", "Fundraiser"
        VIRTUAL = "virtual", "Virtual"

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    summary = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    event_type = models.CharField(max_length=20, choices=EventType)
    status = models.CharField(max_length=15, choices=Status, default=Status.DRAFT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    publish_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organized_events",
    )
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
    )
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
    )
    series = models.ForeignKey(
        EventSeries,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
    )
    venue = models.ForeignKey(
        "locations.Venue",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
    )
    interests = models.ManyToManyField(
        "taxonomy.Interest", blank=True, related_name="events"
    )
    cover_image = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="event_cover_images",
    )
    capacity = models.PositiveIntegerField(null=True, blank=True)
    registration_url = models.URLField(blank=True)
    registration_deadline = models.DateTimeField(null=True, blank=True)
    entry_fee = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    fee_currency_code = models.CharField(max_length=3, default="ZAR", blank=True)
    expected_participants = models.PositiveIntegerField(null=True, blank=True)
    rules = models.TextField(blank=True)
    parking_info = models.TextField(blank=True)
    logistics = models.TextField(blank=True)
    course_profile_url = models.URLField(blank=True)

    class Meta:
        ordering = ["starts_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("events:event_detail", kwargs={"slug": self.slug})

    def is_upcoming(self):
        return self.starts_at > timezone.now()

    _ALLOWED_TRANSITIONS = {
        Status.DRAFT: {Status.DRAFT, Status.PUBLISHED, Status.CANCELLED},
        Status.PUBLISHED: {Status.PUBLISHED, Status.CANCELLED, Status.COMPLETED},
        Status.COMPLETED: {Status.COMPLETED},
        Status.CANCELLED: {Status.CANCELLED},
    }

    def _check_transition(self, target):
        from events.exceptions import EventStateError

        if target not in self._ALLOWED_TRANSITIONS.get(self.status, set()):
            raise EventStateError(
                f"Cannot move event from {self.status} to {target}"
            )

    def publish(self):
        self._check_transition(self.Status.PUBLISHED)
        self.status = self.Status.PUBLISHED
        if not self.published_at:
            self.published_at = timezone.now()
        self.save(update_fields=["status", "published_at", "updated_at"])

    def cancel(self):
        self._check_transition(self.Status.CANCELLED)
        self.status = self.Status.CANCELLED
        self.save(update_fields=["status", "updated_at"])

    def mark_completed(self):
        self._check_transition(self.Status.COMPLETED)
        self.status = self.Status.COMPLETED
        self.save(update_fields=["status", "updated_at"])
