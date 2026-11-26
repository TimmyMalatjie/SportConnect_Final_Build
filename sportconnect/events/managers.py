from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class EventQuerySet(VisibilityQuerySet):
    owner_field = "organizer"

    def published(self):
        return self.filter(status=self.model.Status.PUBLISHED)

    def upcoming(self):
        from django.utils import timezone

        return self.filter(starts_at__gte=timezone.now())


class EventManager(models.Manager.from_queryset(EventQuerySet)):
    pass
