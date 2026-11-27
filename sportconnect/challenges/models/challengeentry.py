from django.db import models

from core.constants import UNIT_CHOICES
from core.models import TimeStampedModel

from .challengeparticipation import ChallengeParticipation


class ChallengeEntry(TimeStampedModel):
    participation = models.ForeignKey(
        ChallengeParticipation,
        on_delete=models.CASCADE,
        related_name="entries",
    )
    logged_on = models.DateField()
    value = models.DecimalField(max_digits=12, decimal_places=2)
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES)
    note = models.TextField(blank=True)
    attachment = models.ForeignKey(
        "media.MediaAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="challenge_entry_attachments",
    )
    external_id = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        verbose_name_plural = "Challenge Entries"
        ordering = ["-logged_on"]
        constraints = [
            models.UniqueConstraint(
                fields=["participation", "external_id"],
                name="uniq_challentry_part_ext",
            )
        ]

    def __str__(self):
        return f"{self.value} {self.unit} on {self.logged_on}"
