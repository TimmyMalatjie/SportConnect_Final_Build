from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from core.models import TimeStampedModel


class TrafficSource(models.TextChoices):
    DIRECT = "direct", "Direct"
    SEARCH = "search", "Search engine"
    SOCIAL = "social", "Social"
    REFERRAL = "referral", "Other referral"
    INTERNAL = "internal", "Internal"


class ProfileViewEvent(TimeStampedModel):
    viewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="profile_views",
    )
    profile = models.ForeignKey(
        "profiles.Profile", on_delete=models.CASCADE, related_name="view_events"
    )
    session_key = models.CharField(max_length=100, blank=True)
    source = models.CharField(
        max_length=10, choices=TrafficSource.choices, default=TrafficSource.DIRECT
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["profile", "created_at"])]

    def __str__(self):
        return f"view of {self.profile_id} by {self.viewer_id}"


class ContentImpression(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="content_impressions",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_content_impressions",
    )
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="content_impressions",
    )
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    surface = models.CharField(max_length=50, blank=True)
    source = models.CharField(
        max_length=10, choices=TrafficSource.choices, default=TrafficSource.DIRECT
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "created_at"]),
            models.Index(fields=["team", "created_at"]),
        ]

    def __str__(self):
        return f"impression of {self.target}"


class ConversionEvent(TimeStampedModel):
    class Kind(models.TextChoices):
        SIGNUP = "signup", "Signup"
        BOOKING = "booking", "Booking"
        REGISTRATION = "registration", "Registration"
        PURCHASE = "purchase", "Purchase"
        SUBSCRIPTION = "subscription", "Subscription"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="conversion_events",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_conversion_events",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    target = GenericForeignKey("content_type", "object_id")
    value_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency_code = models.CharField(max_length=3, default="ZAR")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["owner", "created_at"])]

    def __str__(self):
        return f"{self.kind} by {self.user_id}"


class DailyMetric(TimeStampedModel):
    metric_date = models.DateField()
    metric_name = models.CharField(max_length=100)
    value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    dimensions = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-metric_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["metric_date", "metric_name"],
                name="uniq_dailymetric_date_name",
            )
        ]
        indexes = [
            models.Index(fields=["metric_name", "metric_date"]),
        ]

    def __str__(self):
        return f"{self.metric_name} {self.metric_date}: {self.value}"
