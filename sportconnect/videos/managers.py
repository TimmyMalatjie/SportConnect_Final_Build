from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class VideoQuerySet(VisibilityQuerySet):
    owner_field = "uploader"

    def published(self):
        return self.filter(status=self.model.Status.PUBLISHED)


class VideoManager(models.Manager.from_queryset(VideoQuerySet)):
    pass

class VideoPlaylistQuerySet(VisibilityQuerySet):
    owner_field = "owner"


class VideoPlaylistManager(models.Manager.from_queryset(VideoPlaylistQuerySet)):
    pass

class LiveStreamQuerySet(VisibilityQuerySet):
    owner_field = "host"


class LiveStreamManager(models.Manager.from_queryset(LiveStreamQuerySet)):
    pass


class ReelQuerySet(VisibilityQuerySet):
    owner_field = "uploader"

    def published(self):
        return self.filter(published_at__isnull=False)


class ReelManager(models.Manager.from_queryset(ReelQuerySet)):
    pass
