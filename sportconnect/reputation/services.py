"""Reputation services module."""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from reputation.models import Endorsement, ReputationScore, Review
from profiles.models import Profile


@transaction.atomic
def update_reputation_score(profile: Profile, score_change: float = 0) -> ReputationScore:
    """Update or create reputation score for profile."""
    reputation, created = ReputationScore.objects.get_or_create(
        user=profile.user,
        defaults={"score": 0},
    )
    if score_change != 0:
        reputation.score += Decimal(str(score_change))
        reputation.last_calculated_at = timezone.now()
        reputation.save()
    return reputation


@transaction.atomic
def calculate_reputation_for_profile(profile: Profile) -> ReputationScore:
    """Calculate and update reputation based on reviews, endorsements."""
    reputation_score, created = ReputationScore.objects.get_or_create(
        user=profile.user,
        defaults={"score": 0},
    )

    positive_reviews = Review.objects.filter(
        reviewee=profile.user, rating__gte=4
    ).count()
    endorsement_count = Endorsement.objects.filter(endorsee=profile.user).count()

    new_score = (positive_reviews * 5) + (endorsement_count * 2)
    reputation_score.score = Decimal(new_score)
    reputation_score.review_count = Review.objects.filter(
        reviewee=profile.user
    ).count()
    reputation_score.endorsement_count = endorsement_count
    reputation_score.last_calculated_at = timezone.now()
    reputation_score.save()

    return reputation_score


def most_endorsed_skills(user, limit=8):
    from django.db.models import Count
    return (
        Endorsement.objects.filter(endorsee=user)
        .values("skill")
        .annotate(count=Count("pk"))
        .order_by("-count", "skill")[:limit]
    )
