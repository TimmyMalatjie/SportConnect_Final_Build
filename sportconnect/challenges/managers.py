from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class ChallengeQuerySet(VisibilityQuerySet):
    owner_field = "owner"

    def active(self):
        return self.filter(status=self.model.Status.ACTIVE)


class ChallengeManager(models.Manager.from_queryset(ChallengeQuerySet)):
    pass
