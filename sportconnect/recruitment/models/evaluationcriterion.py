from django.db import models
from core.models import TimeStampedModel
from .evaluationform import EvaluationForm


class EvaluationCriterion(TimeStampedModel):
    form = models.ForeignKey(
        EvaluationForm, on_delete=models.CASCADE, related_name="criteria"
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=1)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name_plural = "Evaluation Criteria"
        ordering = ["position", "created_at"]

    def __str__(self):
        return self.name


