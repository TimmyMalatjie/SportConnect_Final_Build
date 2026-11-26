from django.contrib.contenttypes.fields import GenericRelation
from django.db import models

from core.models import TimeStampedModel

from .city import City


class Suburb(TimeStampedModel):
    name = models.CharField(max_length=100)
    city = models.ForeignKey(
        City, on_delete=models.CASCADE, related_name="suburbs"
    )
    safety_ratings = GenericRelation(
        "locations.SafetyRating",
        content_type_field="content_type",
        object_id_field="object_id",
        related_query_name="safety_ratings",
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "city"], name="uniq_suburb_name_city"
            )
        ]

    def __str__(self):
        return f"{self.name}, {self.city}"
