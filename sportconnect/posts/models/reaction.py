from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from core.models import TimeStampedModel


from django.conf import settings
class Reaction(TimeStampedModel):
    class ReactionType(models.TextChoices):
        LIKE = "like", "Like"
        LOVE = "love", "Love"
        STRONG = "strong", "Strong"
        FIRE = "fire", "Fire"
        RESPECT = "respect", "Respect"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reactions",
    )
    reaction_type = models.CharField(max_length=10, choices=ReactionType)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "content_type", "object_id", "reaction_type"],
                name="uniq_reaction_user_target_type",
            )
        ]

    def __str__(self):
        return f"{self.user} {self.reaction_type} on {self.target}"
