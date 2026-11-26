from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class TrainingCircleQuerySet(VisibilityQuerySet):
    owner_field = "owner"


class TrainingCircleManager(models.Manager.from_queryset(TrainingCircleQuerySet)):
    pass
