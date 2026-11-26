from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from .recruitmentapplication import RecruitmentApplication
from .evaluationform import EvaluationForm


class EvaluationResult(TimeStampedModel):
    class Outcome(models.TextChoices):
        OFFER = "offer", "Offer"
        TRIAL = "trial", "Further trial"
        REJECTED = "rejected", "Rejected"
        WAITLIST = "waitlist", "Waitlist"

    application = models.ForeignKey(
        RecruitmentApplication, on_delete=models.CASCADE, related_name="evaluation_results"
    )
    evaluator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="evaluation_results",
    )
    form = models.ForeignKey(
        EvaluationForm, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="results",
    )
    scores = models.JSONField(default=dict, blank=True)
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    outcome = models.CharField(max_length=20, choices=Outcome.choices, default=Outcome.TRIAL)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.application.applicant} - {self.outcome}"
