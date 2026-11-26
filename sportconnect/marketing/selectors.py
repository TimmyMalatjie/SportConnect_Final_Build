"""Marketing selectors module."""
import random
from typing import Optional

from django.db.models import QuerySet
from django.utils import timezone

from marketing.models import AdPlacement, Referral, Sponsor, Sponsorship


def get_sponsor(pk: int) -> Optional[Sponsor]:
    try:
        return Sponsor.objects.get(pk=pk)
    except Sponsor.DoesNotExist:
        return None


def list_sponsors() -> QuerySet:
    return Sponsor.objects.filter(is_active=True).order_by("name")


def get_sponsorship(pk: int) -> Optional[Sponsorship]:
    try:
        return Sponsorship.objects.get(pk=pk)
    except Sponsorship.DoesNotExist:
        return None


def list_active_sponsorships() -> QuerySet:
    return Sponsorship.objects.filter(status="active").order_by("-created_at")


def get_ad_placement(pk: int) -> Optional[AdPlacement]:
    try:
        return AdPlacement.objects.get(pk=pk)
    except AdPlacement.DoesNotExist:
        return None


def list_active_ad_placements() -> QuerySet:
    return AdPlacement.objects.filter(is_active=True).order_by("-created_at")


def _placement_in_window(placement, now) -> bool:
    if placement.starts_at and placement.starts_at > now:
        return False
    if placement.ends_at and placement.ends_at < now:
        return False
    return True


def _placement_matches_user(placement, user) -> bool:
    """A placement matches when every targeting dimension it sets also matches the user."""
    sport_ids = set(placement.target_sports.values_list("pk", flat=True))
    interest_ids = set(placement.target_interests.values_list("pk", flat=True))
    province = placement.target_province
    if not sport_ids and not interest_ids and province is None:
        return True
    if not user or not user.is_authenticated:
        return False
    if sport_ids or interest_ids:
        user_sport_ids = set()
        user_interest_ids = set()
        for ui in user.user_interests.all():
            if ui.sport_id:
                user_sport_ids.add(ui.sport_id)
            user_interest_ids.add(ui.interest_id)
        if sport_ids and not (sport_ids & user_sport_ids):
            return False
        if interest_ids and not (interest_ids & user_interest_ids):
            return False
    if province is not None:
        try:
            location = (user.profile.location or "").lower()
        except Exception:
            location = ""
        if not location or province.name.lower() not in location:
            return False
    return True


def get_ad_for_slot(request, slot: str) -> Optional[AdPlacement]:
    """Pick one active, in-window ad placement for a slot, honouring targeting."""
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        from payments.services import user_has_active_subscription
        if user_has_active_subscription(user):
            return None
    now = timezone.now()
    placements = AdPlacement.objects.filter(
        slot=slot,
        is_active=True,
        status=AdPlacement.Status.ACTIVE,
    ).prefetch_related("target_sports", "target_interests", "target_province")
    candidates = [
        p
        for p in placements
        if _placement_in_window(p, now)
        and _placement_matches_user(p, getattr(request, "user", None))
    ]
    if not candidates:
        return None
    return random.choice(candidates)


def get_referral(pk: int) -> Optional[Referral]:
    try:
        return Referral.objects.get(pk=pk)
    except Referral.DoesNotExist:
        return None


def list_referrals() -> QuerySet:
    return Referral.objects.all().order_by("-created_at")
