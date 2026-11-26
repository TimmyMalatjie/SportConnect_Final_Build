from django.conf import settings
from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from core.models import TimeStampedModel
from .moderationcase import ModerationCase


class ModerationAction(TimeStampedModel):
    class Action(models.TextChoices):
        WARN = "warn", "Warn"
        REMOVE_CONTENT = "remove_content", "Remove content"
        HIDE_CONTENT = "hide_content", "Hide content"
        SUSPEND = "suspend", "Suspend"
        BAN = "ban", "Ban"
        DISMISS = "dismiss", "Dismiss"

    case = models.ForeignKey(ModerationCase, on_delete=models.CASCADE, related_name="actions")
    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="moderation_actions",
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    reason = models.TextField()
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    target = GenericForeignKey("content_type", "object_id")
    created_note = models.TextField(blank=True)
    enforcement_result = models.JSONField(default=dict, blank=True)
    reversed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} by {self.moderator}"


