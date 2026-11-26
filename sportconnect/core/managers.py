from django.db import models
from django.db.models import Q, QuerySet


def _connected_ids(user):
    from connections.models import Connection

    return Connection.objects.filter(user=user).values_list("partner_id", flat=True)


def _circle_member_ids(user):
    from connections.models import TrainingCircleMember

    my_circles = TrainingCircleMember.objects.filter(
        user=user, status=TrainingCircleMember.Status.ACTIVE
    ).values_list("circle_id", flat=True)
    return TrainingCircleMember.objects.filter(
        circle_id__in=my_circles, status=TrainingCircleMember.Status.ACTIVE
    ).values_list("user_id", flat=True)


def _blocked_partner_ids(user):
    from connections.models import Block

    pairs = Block.objects.filter(Q(blocker=user) | Q(blocked=user)).values_list(
        "blocker_id", "blocked_id"
    )
    blocked = set()
    for blocker_id, blocked_id in pairs:
        blocked.add(blocked_id if blocker_id == user.pk else blocker_id)
    return blocked


def _muted_ids(user):
    from connections.models import Mute

    return set(
        Mute.objects.filter(user=user).values_list("muted_id", flat=True)
    )


def visible_to_user(queryset, user, owner_field="owner"):
    """Filter a VisibilityModel queryset to what ``user`` may see.

    Rules: public -> everyone; connections -> owner plus accepted connections;
    circle -> owner plus members of shared training circles; private -> owner.
    Anonymous users only see public rows. Blocked users never see each other's
    content.
    """
    model = queryset.model
    visibility = model.Visibility
    queryset = queryset.all()

    if user is None or not user.is_authenticated:
        return queryset.filter(visibility=visibility.PUBLIC)

    own = Q(**{owner_field: user})
    allowed = Q(visibility=visibility.PUBLIC) | own
    allowed |= Q(
        visibility=visibility.CONNECTIONS,
        **{f"{owner_field}_id__in": _connected_ids(user)},
    )
    allowed |= Q(
        visibility=visibility.CIRCLE,
        **{f"{owner_field}_id__in": _circle_member_ids(user)},
    )
    queryset = queryset.filter(allowed)

    blocked = _blocked_partner_ids(user)
    if blocked:
        queryset = queryset.exclude(**{f"{owner_field}_id__in": blocked})

    muted = _muted_ids(user)
    if muted:
        queryset = queryset.exclude(**{f"{owner_field}_id__in": muted})
    return queryset


def publicly_visible(queryset, user, owner_field, states):
    """Rows in the given status ``states``, plus the owner's own rows.

    Staff see everything. Anonymous users only see ``states``.
    """
    if user.is_authenticated and user.is_staff:
        return queryset
    if user.is_authenticated:
        return queryset.filter(
            Q(status__in=states) | Q(**{owner_field: user})
        )
    return queryset.filter(status__in=states)


class VisibilityQuerySet(QuerySet):
    owner_field = "owner"

    def visible_to(self, user):
        return visible_to_user(self, user, self.owner_field)


class VisibilityManager(models.Manager):
    def get_queryset(self):
        return VisibilityQuerySet(self.model, using=self._db)
