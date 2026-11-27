from django.db import models

from core.models import TimeStampedModel


class TrainingPhase(TimeStampedModel):
    class Focus(models.TextChoices):
        STRENGTH = "strength", "Strength"
        ENDURANCE = "endurance", "Endurance"
        SPEED = "speed", "Speed"
        TECHNIQUE = "technique", "Technique"
        RECOVERY = "recovery", "Recovery"
        TAPER = "taper", "Taper"
        OTHER = "other", "Other"

    plan = models.ForeignKey(
        "TrainingPlan", on_delete=models.CASCADE, related_name="phases"
    )
    name = models.CharField(max_length=200)
    position = models.PositiveIntegerField(default=0)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    focus = models.CharField(max_length=200, blank=True, choices=Focus)

    class Meta:
        ordering = ["position", "created_at"]

    def __str__(self):
        return f"{self.name} ({self.plan})"
