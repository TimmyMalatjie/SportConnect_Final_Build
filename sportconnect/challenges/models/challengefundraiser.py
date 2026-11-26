from django.db import models

from core.models import TimeStampedModel

from .challenge import Challenge


class ChallengeFundraiser(TimeStampedModel):
    challenge = models.ForeignKey(
        Challenge, on_delete=models.CASCADE, related_name="fundraisers"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    goal_amount = models.DecimalField(max_digits=12, decimal_places=2)
    raised_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )
    currency_code = models.CharField(max_length=3, default="ZAR")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.challenge})"

    def add_donation(self, amount):
        self.raised_amount += amount
        self.save(update_fields=["raised_amount", "updated_at"])

    def remove_donation(self, amount):
        self.raised_amount = max(self.raised_amount - amount, 0)
        self.save(update_fields=["raised_amount", "updated_at"])
