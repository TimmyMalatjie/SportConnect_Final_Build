from django.conf import settings
from django.db import models
from core.models import TimeStampedModel, VisibilityModel
from education.managers import CollectionManager

class Collection(TimeStampedModel, VisibilityModel):
    objects = CollectionManager()

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="collections"
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


