
from django.db import models
from core.constants import SOURCE_CHOICES, UNIT_CHOICES
from core.models import TimeStampedModel


class TrainingLoadSnapshot(TimeStampedModel):
    profile = models.ForeignKey(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="training_load_snapshots",
    )
    recorded_on = models.DateField()
    value = models.DecimalField(max_digits=8, decimal_places=2)
    unit = models.CharField(max_length=20, blank=True, choices=UNIT_CHOICES)
    source = models.CharField(max_length=50, blank=True, choices=SOURCE_CHOICES)

    class Meta:
        ordering = ["-recorded_on"]
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "recorded_on"],
                name="uniq_tls_profile_date",
            )
        ]

    def __str__(self):
        return f"Training load {self.value} on {self.recorded_on}"
