from django.db import models
from core.models import TimeStampedModel


class ContentFilterRule(TimeStampedModel):
    class Action(models.TextChoices):
        FLAG = "flag", "Flag for review"
        BLOCK = "block", "Block submission"
        AUTO_HIDE = "auto_hide", "Auto-hide pending review"

    class Category(models.TextChoices):
        BODY_POSITIVITY = "body_positivity", "Body positivity"
        ANTI_BULLYING = "anti_bullying", "Anti-bullying"
        PED = "ped", "PED policy"
        GENERAL = "general", "General"

    pattern = models.CharField(max_length=300)
    action = models.CharField(max_length=15, choices=Action.choices, default=Action.FLAG)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.GENERAL)
    is_active = models.BooleanField(default=True)
    scope = models.CharField(max_length=50, blank=True)

    def __str__(self):
        return f"{self.get_category_display()} / {self.action}: {self.pattern[:50]}"
