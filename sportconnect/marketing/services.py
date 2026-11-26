import secrets

from django.utils import timezone

from .models import AdPlacement, Referral


def generate_referral_code(user):
    existing = Referral.objects.filter(referrer=user, referee__isnull=True, status=Referral.Status.PENDING).first()
    if existing:
        return existing
    code = f"REF-{user.pk}-{secrets.token_hex(4).upper()}"
    return Referral.objects.create(referrer=user, referral_code=code, status=Referral.Status.PENDING)


def attribute_referral(code, referee):
    referral = Referral.objects.filter(referral_code=code).select_related("referrer").first()
    if (
        not referral
        or referral.referrer_id == referee.pk
        or referral.referee_id
        or Referral.objects.filter(referee=referee).exists()
    ):
        return None
    referral.referee = referee
    referral.status = Referral.Status.QUALIFIED
    referral.qualified_at = timezone.now()
    referral.save(update_fields=["referee", "status", "qualified_at", "updated_at"])
    return referral


def _placement_trackable(placement):
    """Only active placements inside their schedule window accrue stats."""
    if not placement.is_active or placement.status != AdPlacement.Status.ACTIVE:
        return False
    now = timezone.now()
    if placement.starts_at and placement.starts_at > now:
        return False
    if placement.ends_at and placement.ends_at < now:
        return False
    return True


def record_ad_impression(placement):
    if not _placement_trackable(placement):
        return None
    placement.impression_count = (placement.impression_count or 0) + 1
    placement.save(update_fields=["impression_count", "updated_at"])
    return placement


def record_ad_click(placement):
    if not _placement_trackable(placement):
        return None
    placement.click_count = (placement.click_count or 0) + 1
    placement.save(update_fields=["click_count", "updated_at"])
    return placement
