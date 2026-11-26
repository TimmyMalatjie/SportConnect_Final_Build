from django.conf import settings
from django.db import models

from core.models import TimeStampedModel, VisibilityModel
from communities.managers import DiscussionThreadManager

from .community import Community


class DiscussionThread(TimeStampedModel, VisibilityModel):
    objects = DiscussionThreadManager()

    community = models.ForeignKey(
        Community, on_delete=models.CASCADE, related_name="discussion_threads"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="discussion_threads",
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    is_pinned = models.BooleanField(default=False)
    is_locked = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]

    def __str__(self):
        return self.title
