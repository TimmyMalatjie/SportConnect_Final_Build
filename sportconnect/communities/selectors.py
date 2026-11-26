"""Communities selectors module - read queries for community models."""

from typing import Optional
from django.db.models import QuerySet, Q
from django.utils import timezone
from communities.models import Community, CommunityMembership, CommunityAnnouncement, CommunityResource, DiscussionThread, DiscussionReply
from profiles.models import Profile


def get_community(pk: int) -> Optional[Community]:
    try:
        return Community.objects.get(pk=pk)
    except Community.DoesNotExist:
        return None


def list_communities_for_profile(profile: Profile) -> QuerySet:
    """List communities a profile has joined."""
    return Community.objects.filter(
        memberships__user=profile.user,
        memberships__status="active"
    ).distinct().order_by("-created_at")


def list_communities_by_type(community_type: str) -> QuerySet:
    """List communities of a specific type."""
    return Community.objects.filter(community_type=community_type).order_by("name")


def search_communities(query: str) -> QuerySet:
    """Search communities by name or description."""
    return Community.objects.filter(
        Q(name__icontains=query) | Q(description__icontains=query)
    ).order_by("name")


def get_community_membership(pk: int) -> Optional[CommunityMembership]:
    try:
        return CommunityMembership.objects.get(pk=pk)
    except CommunityMembership.DoesNotExist:
        return None


def list_members_in_community(community: Community) -> QuerySet:
    """List active members in a community."""
    return CommunityMembership.objects.filter(
        community=community, status="active"
    ).order_by("user")


def count_community_members(community: Community) -> int:
    """Count active members in a community."""
    return CommunityMembership.objects.filter(
        community=community, status="active"
    ).count()


def get_community_announcement(pk: int) -> Optional[CommunityAnnouncement]:
    try:
        return CommunityAnnouncement.objects.get(pk=pk)
    except CommunityAnnouncement.DoesNotExist:
        return None


def list_announcements_for_community(community: Community) -> QuerySet:
    """List announcements in a community."""
    return CommunityAnnouncement.objects.filter(community=community).order_by("-created_at")


def get_community_resource(pk: int) -> Optional[CommunityResource]:
    try:
        return CommunityResource.objects.get(pk=pk)
    except CommunityResource.DoesNotExist:
        return None


def list_resources_for_community(community: Community) -> QuerySet:
    """List resources in a community."""
    return CommunityResource.objects.filter(community=community).order_by("title")


def get_discussion_thread(pk: int) -> Optional[DiscussionThread]:
    try:
        return DiscussionThread.objects.get(pk=pk)
    except DiscussionThread.DoesNotExist:
        return None


def list_discussion_threads_for_community(community: Community) -> QuerySet:
    """List discussion threads in a community."""
    return DiscussionThread.objects.filter(community=community).order_by("-updated_at")


def count_replies_for_thread(thread: DiscussionThread) -> int:
    """Count replies in a discussion thread."""
    return DiscussionReply.objects.filter(thread=thread).count()


def get_discussion_reply(pk: int) -> Optional[DiscussionReply]:
    try:
        return DiscussionReply.objects.get(pk=pk)
    except DiscussionReply.DoesNotExist:
        return None


def list_replies_for_thread(thread: DiscussionThread) -> QuerySet:
    """List all replies in a thread."""
    return DiscussionReply.objects.filter(thread=thread).order_by("created_at")


# ── Local hub queries ────────────────────────────────────────────────────────


def _local_venue_queryset(community: Community) -> QuerySet:
    """Venues inside a hub's geographic scope (venue > suburb > city > province)."""
    from locations.models import Venue

    queryset = Venue.objects.all()
    if community.venue_id:
        return queryset.filter(pk=community.venue_id)
    if community.suburb_id:
        return queryset.filter(suburb_id=community.suburb_id)
    if community.city_id:
        return queryset.filter(suburb__city_id=community.city_id)
    if community.province_id:
        return queryset.filter(suburb__city__province_id=community.province_id)
    return queryset.none()


def list_local_events(community: Community, user=None, limit: int = 10) -> QuerySet:
    """Upcoming published events at venues inside the hub's area."""
    from events.models import Event

    queryset = Event.objects.published().filter(
        venue__in=_local_venue_queryset(community),
        starts_at__gte=timezone.now(),
    )
    if user is not None:
        queryset = queryset.visible_to(user)
    return queryset.select_related("venue", "organizer").order_by("starts_at")[:limit]


def get_hub_weather_snapshot(community: Community):
    """Most recent weather snapshot for any venue in the hub's area."""
    from locations.models import WeatherSnapshot

    return (
        WeatherSnapshot.objects.filter(venue__in=_local_venue_queryset(community))
        .select_related("venue")
        .order_by("-recorded_at")
        .first()
    )


def list_hub_athlete_spotlights(community: Community, limit: int = 6) -> QuerySet:
    """Active hub members who have a public athlete profile, newest first."""
    from profiles.models import AthleteProfile

    member_user_ids = CommunityMembership.objects.filter(
        community=community, status=CommunityMembership.Status.ACTIVE
    ).values_list("user_id", flat=True)
    return (
        AthleteProfile.objects.filter(profile__user_id__in=member_user_ids)
        .select_related("profile__user")
        .order_by("-profile__created_at")[:limit]
    )


def list_hub_venue_reviews(community: Community, limit: int = 5) -> QuerySet:
    """Recent published reviews whose target is a venue inside the hub's area."""
    from django.contrib.contenttypes.models import ContentType
    from locations.models import Venue
    from reputation.models import Review

    venue_ct = ContentType.objects.get_for_model(Venue)
    venue_ids = _local_venue_queryset(community).values_list("pk", flat=True)
    return (
        Review.objects.filter(
            content_type=venue_ct,
            object_id__in=venue_ids,
            is_published=True,
        )
        .select_related("reviewer")
        .order_by("-created_at")[:limit]
    )


def list_hub_routes(community: Community, limit: int = 10) -> QuerySet:
    """Routes whose place_name matches the hub's location scope.

    Route has no suburb FK (only GeoTaggedModel lat/lng/place_name), so we
    match on place_name using the hub's location names as search terms.
    """
    from locations.models import Route

    terms = []
    if community.place_name:
        terms.append(community.place_name)
    if community.venue_id and community.venue.place_name:
        terms.append(community.venue.place_name)
    if community.suburb_id:
        terms.append(community.suburb.name)
    if community.city_id:
        terms.append(community.city.name)
    if community.province_id:
        terms.append(community.province.name)
    if not terms:
        return Route.objects.none()
    q = Q()
    for term in terms:
        q |= Q(place_name__icontains=term)
    return Route.objects.filter(q).select_related("owner").order_by("name")[:limit]


def list_hub_route_safety_ratings(community: Community, limit: int = 10):
    """Recent community-area route safety reports."""
    from django.contrib.contenttypes.models import ContentType
    from locations.models import Route, SafetyRating

    route_ids = list_hub_routes(community, limit=100).values_list("pk", flat=True)
    if not route_ids:
        return SafetyRating.objects.none()
    return (
        SafetyRating.objects.filter(
            content_type=ContentType.objects.get_for_model(Route),
            object_id__in=route_ids,
        )
        .select_related("user")
        .order_by("-created_at")[:limit]
    )
