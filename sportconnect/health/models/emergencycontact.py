
from django.db import models
from core.models import TimeStampedModel


class EmergencyContact(TimeStampedModel):
    class Relationship(models.TextChoices):
        SPOUSE = "spouse", "Spouse / partner"
        PARENT = "parent", "Parent"
        SIBLING = "sibling", "Sibling"
        CHILD = "child", "Child"
        FRIEND = "friend", "Friend"
        OTHER = "other", "Other"

    medical_profile = models.ForeignKey(
        "MedicalProfile",
        on_delete=models.CASCADE,
        related_name="emergency_contacts",
    )
    name = models.CharField(max_length=200)
    relationship = models.CharField(max_length=100, blank=True, choices=Relationship)
    phone = models.CharField(max_length=30)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.relationship})"
