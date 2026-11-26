from django.db import models

from core.models import TimeStampedModel

from .province import Province


class City(TimeStampedModel):
    name = models.CharField(max_length=100)
    province = models.ForeignKey(
        Province, on_delete=models.CASCADE, related_name="cities"
    )

    class Meta:
        verbose_name_plural = "Cities"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "province"], name="uniq_city_name_province"
            )
        ]

    def __str__(self):
        return f"{self.name}, {self.province}"
