from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class TeamQuerySet(VisibilityQuerySet):
    owner_field = "manager"


class TeamManager(models.Manager.from_queryset(TeamQuerySet)):
    pass
