from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class MutedKeyword(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="muted_keywords",
    )
    keyword = models.CharField(max_length=100)

    class Meta:
        ordering = ["keyword"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "keyword"], name="uniq_mutedkeyword_user_keyword"
            )
        ]

    def __str__(self):
        return f"{self.user} muted '{self.keyword}'"
