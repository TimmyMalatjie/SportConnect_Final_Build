import uuid

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from core.models import TimeStampedModel


class Notification(TimeStampedModel):
    class Kind(models.TextChoices):
        MENTION = "mention", "Mention"
        REACTION = "reaction", "Reaction"
        COMMENT = "comment", "Comment"
        SHARE = "share", "Share"
        FOLLOW = "follow", "Follow"
        CONNECTION = "connection", "Connection"
        TRAINING_PARTNER = "training_partner", "Training Partner"
        MESSAGE = "message", "Message"
        BOOKING = "booking", "Booking"
        EVENT = "event", "Event"
        LIVESTREAM = "livestream", "Livestream"
        TOPIC = "topic", "Topic"
        CHALLENGE = "challenge", "Challenge"
        TEAM = "team", "Team"
        ACHIEVEMENT = "achievement", "Achievement"
        MODERATION = "moderation", "Moderation"
        COMMUNITY_ANNOUNCEMENT = "community_announcement", "Community Announcement"
        MENTORSHIP = "mentorship", "Mentorship"
        ENCOURAGEMENT = "encouragement", "Encouragement"
        SYSTEM = "system", "System"

    class Channel(models.TextChoices):
        IN_APP = "in_app", "In app"
        EMAIL = "email", "Email"
        PUSH = "push", "Push"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="notifications_sent",
    )
    kind = models.CharField(max_length=25, choices=Kind.choices, default=Kind.SYSTEM)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    url = models.CharField(max_length=500, blank=True)
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    target = GenericForeignKey("content_type", "object_id")
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind} -> {self.recipient}"

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse("notifications:notification_detail", kwargs={"public_id": self.public_id})


class NotificationDigest(TimeStampedModel):
    class Frequency(models.TextChoices):
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_digests"
    )
    frequency = models.CharField(max_length=10, choices=Frequency.choices, default=Frequency.DAILY)
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    notification_count = models.PositiveIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-period_start"]

    def __str__(self):
        return f"Digest for {self.user} {self.period_start:%Y-%m-%d}"


class NotificationPreference(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="notification_preference",
    )
    email_enabled = models.BooleanField(default=True)
    push_enabled = models.BooleanField(default=True)
    in_app_enabled = models.BooleanField(default=True)
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)
    muted_kinds = models.JSONField(default=list, blank=True)
    digest_enabled = models.BooleanField(default=True)
    digest_frequency = models.CharField(
        max_length=10,
        choices=NotificationDigest.Frequency.choices,
        default=NotificationDigest.Frequency.DAILY,
    )

    def __str__(self):
        return f"Preferences for {self.user}"


class NotificationDelivery(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"

    notification = models.ForeignKey(
        Notification, on_delete=models.CASCADE, related_name="deliveries"
    )
    channel = models.CharField(max_length=10, choices=Notification.Channel.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    next_retry_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    error = models.TextField(blank=True)

    def __str__(self):
        return f"{self.channel} {self.status} for {self.notification_id}"

    class Meta:
        verbose_name_plural = "Notification Deliveries"


class DeviceToken(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="device_tokens"
    )
    token = models.CharField(max_length=500, unique=True)
    platform = models.CharField(
        max_length=15,
        choices=[("ios", "iOS"), ("android", "Android"), ("web", "Web")],
    )
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} {self.platform}"
