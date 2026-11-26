from django.db import models
from core.models import TimeStampedModel


class LevelDefinition(TimeStampedModel):
    level = models.PositiveSmallIntegerField(unique=True)
    name = models.CharField(max_length=50)
    min_points = models.PositiveIntegerField()
    max_points = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["level"]

    def __str__(self):
        return f"Level {self.level}: {self.name}"


