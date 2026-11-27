
from django.db import models
from core.constants import UNIT_CHOICES
from core.models import TimeStampedModel


class BodyMeasurement(TimeStampedModel):
    class Kind(models.TextChoices):
        WEIGHT = "weight", "Weight"
        HEIGHT = "height", "Height"
        BODY_FAT = "body_fat", "Body Fat"

    profile = models.ForeignKey(
        "profiles.Profile",
        on_delete=models.CASCADE,
        related_name="body_measurements",
    )
    kind = models.CharField(max_length=15, choices=Kind)
    measured_on = models.DateField()
    value = models.DecimalField(max_digits=8, decimal_places=2)
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES)

    class Meta:
        ordering = ["-measured_on"]

    def __str__(self):
        return f"{self.get_kind_display()} {self.value} {self.unit} on {self.measured_on}"
