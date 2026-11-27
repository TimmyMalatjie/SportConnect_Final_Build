
from django.db import models
from core.models import TimeStampedModel


class InjuryRecord(TimeStampedModel):
    class Severity(models.TextChoices):
        MILD = "mild", "Mild"
        MODERATE = "moderate", "Moderate"
        SEVERE = "severe", "Severe"

    class BodyPart(models.TextChoices):
        HEAD = "head", "Head"
        NECK = "neck", "Neck"
        SHOULDER = "shoulder", "Shoulder"
        ELBOW = "elbow", "Elbow"
        WRIST = "wrist", "Wrist"
        HAND = "hand", "Hand"
        CHEST = "chest", "Chest"
        BACK = "back", "Back"
        HIP = "hip", "Hip"
        KNEE = "knee", "Knee"
        ANKLE = "ankle", "Ankle"
        FOOT = "foot", "Foot"
        OTHER = "other", "Other"

    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="injury_records",
    )
    title = models.CharField(max_length=200)
    body_part = models.CharField(max_length=100, blank=True, choices=BodyPart)
    description = models.TextField(blank=True)
    severity = models.CharField(
        max_length=10, choices=Severity, default=Severity.MILD
    )
    occurred_on = models.DateField(null=True, blank=True)
    recovered_on = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
