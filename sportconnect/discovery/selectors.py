"""Discovery selectors module."""
from typing import Optional, List
from django.contrib.auth import get_user_model
from django.db.models import QuerySet
from discovery.models import SavedSearch, SearchQueryLog, FeedPreference, Recommendation
from profiles.models import Profile

User = get_user_model()


def get_saved_search(pk: int) -> Optional[SavedSearch]:
    try:
        return SavedSearch.objects.get(pk=pk)
    except SavedSearch.DoesNotExist:
        return None


def list_saved_searches_for_user(user: User) -> QuerySet:
    return SavedSearch.objects.filter(user=user).order_by("name")


def get_search_query_log(pk: int) -> Optional[SearchQueryLog]:
    try:
        return SearchQueryLog.objects.get(pk=pk)
    except SearchQueryLog.DoesNotExist:
        return None


def get_feed_preference(pk: int) -> Optional[FeedPreference]:
    try:
        return FeedPreference.objects.get(pk=pk)
    except FeedPreference.DoesNotExist:
        return None


def get_feed_preference_for_user(user: User) -> Optional[FeedPreference]:
    return FeedPreference.objects.filter(user=user).first()


def get_recommendation(pk: int) -> Optional[Recommendation]:
    try:
        return Recommendation.objects.get(pk=pk)
    except Recommendation.DoesNotExist:
        return None


def list_recommendations_for_user(user: User) -> QuerySet:
    return Recommendation.objects.filter(user=user).order_by("-created_at")


def feed_for_user(user: User) -> List[Recommendation]:
    """
    Get personalized feed recommendations for a user.

    Args:
        user: The user to get feed for

    Returns:
        List of Recommendation instances ordered by score
    """
    return list(
        Recommendation.objects.filter(user=user).order_by("-score", "-created_at")[:20]
    )


def list_suggested_profiles_for_user(user: User, limit: int = 5) -> List:
    """Profiles the user does not follow, excluding blocks, ranked by shared interests."""
    from django.contrib.contenttypes.models import ContentType
    from django.db.models import Count, Q

    from connections.models import Block, Follow
    from profiles.location_privacy import mark_profile_location_visibility
    from profiles.models import Profile
    from taxonomy.models import UserInterest

    user_ct = ContentType.objects.get_for_model(User)
    followed_ids = list(
        Follow.objects.filter(user=user, content_type=user_ct).values_list(
            "object_id", flat=True
        )
    )
    blocked_ids = set(
        Block.objects.filter(blocker=user).values_list("blocked_id", flat=True)
    ) | set(Block.objects.filter(blocked=user).values_list("blocker_id", flat=True))
    excluded_ids = [user.pk] + followed_ids + list(blocked_ids)
    interest_ids = list(
        UserInterest.objects.filter(user=user).values_list("interest_id", flat=True)
    )

    qs = (
        Profile.objects.exclude(user_id__in=excluded_ids)
        .select_related("user", "athlete_profile__sport")
    )
    if interest_ids:
        qs = qs.annotate(
            _shared_interests=Count(
                "user__user_interests",
                filter=Q(user__user_interests__interest_id__in=interest_ids),
            )
        ).order_by("-_shared_interests", "-user__date_joined")
    else:
        qs = qs.order_by("-user__date_joined")

    profiles = list(qs[:limit])
    mark_profile_location_visibility(profiles, user)
    return profiles
