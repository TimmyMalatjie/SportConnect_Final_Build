"""Read-side queries for the connections app."""

from django.db.models import Q

from .models import Connection


def _partner_name_q(q):
    return (
        Q(partner__first_name__icontains=q)
        | Q(partner__last_name__icontains=q)
        | Q(partner__username__icontains=q)
    )


def list_connections_for_user(user, q=None, sport=None, location=None):
    """Connections owned by ``user`` with optional partner filters."""
    qs = (
        Connection.objects.filter(user=user)
        .select_related(
            "partner",
            "partner__profile",
            "partner__profile__avatar",
            "partner__profile__athlete_profile__sport",
        )
        .order_by("partner__username")
    )
    if q:
        qs = qs.filter(_partner_name_q(q))
    if sport:
        qs = qs.filter(partner__profile__athlete_profile__sport=sport)
    if location:
        qs = qs.filter(
            Q(partner__profile__suburb=location)
            | Q(partner__profile__location__icontains=location.name)
        )
    return qs


def counterparty_name_q(q, *fields):
    """Q matching first/last/username icontains across the given user FKs."""
    query = Q()
    for field in fields:
        query |= (
            Q(**{f"{field}__first_name__icontains": q})
            | Q(**{f"{field}__last_name__icontains": q})
            | Q(**{f"{field}__username__icontains": q})
        )
    return query
