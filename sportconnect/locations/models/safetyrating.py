from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class SafetyRating(TimeStampedModel):
    """One 1-5 safety rating per user per rated target (Suburb or Route)."""

    ALLOWED_TARGET_LABELS = {"suburb", "route"}

    content_type = models.ForeignKey(
        ContentType, on_delete=models.CASCADE, related_name="+"
    )
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="safety_ratings",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["content_type", "object_id", "user"],
                name="uniq_safetyrating_ct_obj_user",
            )
        ]

    def __str__(self):
        return f"{self.rating}/5 for {self.target} by {self.user}"

    def clean(self):
        super().clean()
        if self.target is not None and self.content_type.model not in self.ALLOWED_TARGET_LABELS:
            raise ValidationError(
                {"target": "Safety ratings can only target suburbs and routes."}
            )
