from django.db import models
from django.db.models import Q
from core.managers import VisibilityManager, VisibilityQuerySet


class MusicPlaylistQuerySet(VisibilityQuerySet):
    owner_field = "owner"


class MusicPlaylistManager(models.Manager.from_queryset(MusicPlaylistQuerySet)):
    pass

class MusicChallengeQuerySet(VisibilityQuerySet):
    owner_field = "owner"

    def visible_to(self, user):
        queryset = super().visible_to(user)
        if not user.is_authenticated:
            return queryset.filter(community__isnull=True)
        return queryset.filter(
            Q(community__isnull=True)
            | Q(community__owner=user)
            | Q(
                community__memberships__user=user,
                community__memberships__status="active",
            )
        ).distinct()


class MusicChallengeManager(models.Manager.from_queryset(MusicChallengeQuerySet)):
    pass
