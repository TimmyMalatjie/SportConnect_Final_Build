from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class JobListingQuerySet(VisibilityQuerySet):
    owner_field = "poster"

    def active(self):
        return self.filter(status=self.model.Status.ACTIVE)


class JobListingManager(models.Manager.from_queryset(JobListingQuerySet)):
    pass
