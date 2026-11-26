from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class NutritionLogEntry(TimeStampedModel):
    class MealType(models.TextChoices):
        BREAKFAST = "breakfast", "Breakfast"
        LUNCH = "lunch", "Lunch"
        DINNER = "dinner", "Dinner"
        SNACK = "snack", "Snack"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="nutrition_log_entries",
    )
    logged_on = models.DateField()
    meal_type = models.CharField(max_length=10, choices=MealType)
    description = models.TextField()
    calories = models.PositiveIntegerField(null=True, blank=True)
    protein_g = models.DecimalField(
        max_digits=7, decimal_places=1, null=True, blank=True
    )
    carbohydrate_g = models.DecimalField(
        max_digits=7, decimal_places=1, null=True, blank=True
    )
    fat_g = models.DecimalField(
        max_digits=7, decimal_places=1, null=True, blank=True
    )

    class Meta:
        verbose_name_plural = "Nutrition Log Entries"
        ordering = ["-logged_on", "meal_type"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(protein_g__gte=0),
                name="chk_nutrition_protein_nonneg",
            ),
            models.CheckConstraint(
                condition=models.Q(carbohydrate_g__gte=0),
                name="chk_nutrition_carbs_nonneg",
            ),
            models.CheckConstraint(
                condition=models.Q(fat_g__gte=0),
                name="chk_nutrition_fat_nonneg",
            ),
        ]

    def __str__(self):
        return f"{self.get_meal_type_display()} – {self.description[:50]}"
