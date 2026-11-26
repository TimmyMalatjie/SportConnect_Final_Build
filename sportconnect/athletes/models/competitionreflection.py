from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator

from core.models import TimeStampedModel


class CompetitionReflection(TimeStampedModel):
    entry = models.OneToOneField(
        "CompetitionEntry",
        on_delete=models.CASCADE,
        related_name="reflection",
    )
    body = models.TextField()
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)], null=True, blank=True
    )

    def __str__(self):
        return f"Reflection on {self.entry}"
