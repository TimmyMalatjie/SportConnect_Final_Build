from django.db import models
from core.managers import VisibilityManager, VisibilityQuerySet


class CommunityQuerySet(VisibilityQuerySet):
    owner_field = "owner"


class CommunityManager(models.Manager.from_queryset(CommunityQuerySet)):
    pass

class DiscussionThreadQuerySet(VisibilityQuerySet):
    owner_field = "author"


class DiscussionThreadManager(models.Manager.from_queryset(DiscussionThreadQuerySet)):
    pass
