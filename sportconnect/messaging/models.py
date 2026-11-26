import uuid


from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.models import TimeStampedModel


class Conversation(TimeStampedModel):
    class Kind(models.TextChoices):
        DIRECT = "direct", "Direct"
        GROUP = "group", "Group"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(max_length=10, choices=Kind, default=Kind.DIRECT)
    title = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations_created",
    )
    community = models.ForeignKey(
        "communities.Community",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    challenge = models.ForeignKey(
        "challenges.Challenge",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    team = models.ForeignKey(
        "teams.Team",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    # Disappearing messages: duration in seconds (0 = off)
    disappearing_duration = models.PositiveIntegerField(
        default=0,
        help_text="Seconds before messages expire. 0 = disabled.",
    )

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"Conversation {self.public_id} ({self.kind})"

    def get_absolute_url(self):
        return reverse(
            "messaging:conversation_detail",
            kwargs={"public_id": self.public_id},
        )

    def get_other_participant(self, user):
        return self.participants.exclude(user=user).select_related("user").first()


class ConversationParticipant(TimeStampedModel):
    class Role(models.TextChoices):
        MEMBER = "member", "Member"
        ADMIN = "admin", "Admin"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="participants"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversation_participations",
    )
    role = models.CharField(max_length=10, choices=Role, default=Role.MEMBER)
    last_read_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)
    is_pinned = models.BooleanField(default=False)
    is_muted = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "user"],
                name="uniq_convparticipant_conv_user",
            )
        ]

    def __str__(self):
        return f"{self.user} in {self.conversation}"

    @property
    def is_active(self):
        return self.left_at is None

    def mark_left(self):
        self.left_at = timezone.now()
        self.save(update_fields=["left_at", "updated_at"])


class Message(TimeStampedModel):
    class Kind(models.TextChoices):
        TEXT = "text", "Text"
        VOICE_NOTE = "voice_note", "Voice Note"
        SHARED_OBJECT = "shared_object", "Shared Object"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="messages_sent",
    )
    kind = models.CharField(max_length=15, choices=Kind, default=Kind.TEXT)
    body = models.TextField(blank=True)
    # Voice note: points to a MediaAsset of type audio
    voice_note = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="voice_note_messages",
    )
    # Shared object (workout session, training plan, nutrition log, etc.)
    shared_content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    shared_object_id = models.PositiveBigIntegerField(null=True, blank=True)
    shared_object = GenericForeignKey("shared_content_type", "shared_object_id")
    # Disappearing messages
    expires_at = models.DateTimeField(null=True, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Message {self.public_id} in {self.conversation_id}"

    def soft_delete(self):
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at", "updated_at"])

    @property
    def is_expired(self):
        return self.expires_at is not None and self.expires_at <= timezone.now()

    @property
    def preview(self):
        if self.kind == Message.Kind.VOICE_NOTE:
            return "🎙 Voice note"
        if self.kind == Message.Kind.SHARED_OBJECT and not self.body:
            return "📎 Shared item"
        if not self.body and self.attachments.exists():
            return "📎 Attachment"
        return self.body


class MessageReaction(TimeStampedModel):
    """One emoji reaction per user per message (WhatsApp-style)."""

    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="reactions"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_reactions",
    )
    emoji = models.CharField(max_length=10)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["message", "user"],
                name="uniq_msgreaction_message_user",
            )
        ]

    def __str__(self):
        return f"{self.emoji} by {self.user} on {self.message_id}"


class MessageAttachment(TimeStampedModel):
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="attachments"
    )
    media = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.CASCADE,
        related_name="message_attachments",
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Attachment on message {self.message_id}"


class MessageRequest(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_requests_sent",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_requests_received",
    )
    message = models.TextField(blank=True)
    status = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["sender", "recipient"],
                name="uniq_msgrequest_sender_recipient",
            )
        ]

    def __str__(self):
        return f"MessageRequest {self.sender} -> {self.recipient} ({self.status})"
