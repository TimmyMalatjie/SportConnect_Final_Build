from django.db import models
from core.models import TimeStampedModel
from .recruitmentpost import RecruitmentPost


class EvaluationForm(TimeStampedModel):
    post = models.ForeignKey(
        RecruitmentPost, on_delete=models.CASCADE, related_name="evaluation_forms"
    )
    name = models.CharField(max_length=200)
    instructions = models.TextField(blank=True)

    def __str__(self):
        return self.name


