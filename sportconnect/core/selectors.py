"""Read queries that aggregate dated rows across apps for the calendar.

``list_calendar_items`` powers the personal "My Schedule" feed and
``list_discover_events`` powers the public events-discovery feed. Both return
normalized dicts consumed by ``core.views.calendar_feed``.
"""
from datetime import timedelta

from django.db.models import Q
from django.urls import reverse
from django.utils import timezone


def _overlap(qs, range_start, range_end, start_field="starts_at", end_field="ends_at"):
    """Keep rows whose [start, end) window intersects the range."""
    start_q = Q(**{f"{start_field}__lt": range_end})
    if end_field:
        start_q &= Q(**{f"{end_field}__isnull": True}) | Q(
            **{f"{end_field}__gt": range_start}
        )
    return qs.filter(start_q)


def _day_range(range_start, range_end):
    return (
        timezone.localtime(range_start).date(),
        timezone.localtime(range_end).date(),
    )


def _event_url(event):
    return reverse("events:event_detail", kwargs={"slug": event.slug})


_ROLE_PRIORITY = {"registered": 1, "competition": 2, "organized": 3}


def _calendar_events(user, range_start, range_end):
    """Unified event items; one row per event with the strongest role."""
    from athletes.models import CompetitionEntry
    from events.models import Event, EventRegistration
    from profiles.models import Profile

    items = {}

    def _put(event, role, status):
        existing = items.get(event.pk)
        if existing and _ROLE_PRIORITY[existing["kind"]] >= _ROLE_PRIORITY[role]:
            return
        items[event.pk] = {
            "kind": role,
            "title": event.title,
            "start": event.starts_at,
            "end": event.ends_at,
            "all_day": False,
            "url": _event_url(event),
            "status": status or event.status,
            "ref_id": event.pk,
        }

    organized = _overlap(
        Event.objects.filter(organizer=user).exclude(status=Event.Status.DRAFT),
        range_start,
        range_end,
    ).select_related("venue")
    for event in organized:
        _put(event, "organized", event.status)

    profile = Profile.objects.filter(user=user).first()
    if profile is not None:
        entries = _overlap(
            CompetitionEntry.objects.filter(profile=profile)
            .exclude(
                status__in=[
                    CompetitionEntry.Status.WITHDRAWN,
                    CompetitionEntry.Status.CANCELLED,
                ]
            )
            .select_related("event"),
            range_start,
            range_end,
            start_field="event__starts_at",
            end_field="event__ends_at",
        )
        for entry in entries:
            _put(entry.event, "competition", entry.event.status)

    registrations = _overlap(
        EventRegistration.objects.filter(
            user=user,
            status__in=[
                EventRegistration.Status.GOING,
                EventRegistration.Status.INTERESTED,
                EventRegistration.Status.WAITLISTED,
                EventRegistration.Status.ATTENDED,
            ],
        ).select_related("event"),
        range_start,
        range_end,
        start_field="event__starts_at",
        end_field="event__ends_at",
    )
    for reg in registrations:
        _put(reg.event, "registered", reg.event.status)

    return list(items.values())


def _calendar_bookings(user, range_start, range_end):
    from bookings.models import Booking

    # Bookings have no ends_at column; the end is derived from the service
    # duration, so filter on starts_at with a one-day lookback buffer.
    bookings = Booking.objects.filter(
        Q(owner=user) | Q(service__owner=user),
        starts_at__lt=range_end,
        starts_at__gte=range_start - timedelta(days=1),
    ).select_related("service", "owner")

    items = []
    for booking in bookings:
        is_provider = (
            booking.service.owner_id == user.pk and booking.owner_id != user.pk
        )
        end = (
            booking.starts_at + timedelta(minutes=booking.service.duration_minutes)
            if booking.service_id
            else booking.starts_at
        )
        if is_provider:
            client_name = booking.owner.get_full_name() or booking.owner.username
            title = f"{booking.service.name} — {client_name}"
            kind = "booking_provider"
        else:
            title = f"{booking.service.name} — {booking.get_status_display()}"
            kind = "booking"
        items.append(
            {
                "kind": kind,
                "title": title,
                "start": booking.starts_at,
                "end": end,
                "all_day": False,
                "url": reverse("bookings:booking_detail", kwargs={"pk": booking.pk}),
                "status": booking.status,
                "ref_id": booking.pk,
            }
        )
    return items


def _calendar_availability(user, range_start, range_end):
    from bookings.models import AvailabilityException

    url = reverse("bookings:availabilityrule_list")
    items = []
    for exc in _overlap(
        AvailabilityException.objects.filter(owner=user),
        range_start,
        range_end,
    ):
        is_extra = exc.kind == AvailabilityException.Kind.EXTRA
        label = "Extra availability" if is_extra else "Unavailable"
        items.append(
            {
                "kind": "availability_extra" if is_extra else "availability_blocked",
                "title": f"{label}{f' — {exc.reason}' if exc.reason else ''}",
                "start": exc.starts_at,
                "end": exc.ends_at,
                "all_day": False,
                "url": url,
                "status": exc.kind,
                "ref_id": exc.pk,
            }
        )
    return items


def _calendar_training(user, range_start, range_end):
    from training.models import PlannedSession, WorkoutSession

    items = []
    start_day, end_day = _day_range(range_start, range_end)

    planned = (
        PlannedSession.objects.filter(
            plan__profile__user=user,
            scheduled_on__isnull=False,
            scheduled_on__gte=start_day,
            scheduled_on__lte=end_day,
        )
        .select_related("plan")
        .order_by("scheduled_on")[:200]
    )
    for session in planned:
        items.append(
            {
                "kind": "planned_session",
                "title": session.title,
                "start": session.scheduled_on,
                "end": session.scheduled_on,
                "all_day": True,
                "url": reverse(
                    "training:trainingplan_detail", kwargs={"pk": session.plan_id}
                ),
                "status": session.plan.status,
                "ref_id": session.pk,
            }
        )

    workouts = WorkoutSession.objects.filter(profile__user=user).filter(
        Q(started_at__lt=range_end)
        & (Q(ended_at__isnull=True) | Q(ended_at__gt=range_start))
    ).order_by("-started_at")[:200]
    for session in workouts:
        items.append(
            {
                "kind": "workout",
                "title": session.title or "Workout session",
                "start": session.started_at,
                "end": session.ended_at or session.started_at,
                "all_day": False,
                "url": reverse(
                    "training:workoutsession_detail", kwargs={"pk": session.pk}
                ),
                "status": "completed" if session.ended_at else "in_progress",
                "ref_id": session.pk,
            }
        )
    return items


def _calendar_teams(user, range_start, range_end):
    from teams.models import Fixture, Team, TeamMembership, TeamTrainingSession

    team_ids = set(
        TeamMembership.objects.filter(
            user=user, status=TeamMembership.Status.ACTIVE
        ).values_list("team_id", flat=True)
    )
    team_ids |= set(Team.objects.filter(manager=user).values_list("pk", flat=True))
    if not team_ids:
        return []

    items = []
    sessions = _overlap(
        TeamTrainingSession.objects.filter(
            Q(team_id__in=team_ids) | Q(coach=user)
        ).select_related("team"),
        range_start,
        range_end,
    )
    for session in sessions:
        items.append(
            {
                "kind": "team_session",
                "title": f"{session.title} — {session.team.name}",
                "start": session.starts_at,
                "end": session.ends_at or session.starts_at,
                "all_day": False,
                "url": reverse(
                    "teams:session_list", kwargs={"slug": session.team.slug}
                ),
                "status": "scheduled",
                "ref_id": session.pk,
            }
        )

    fixtures = _overlap(
        Fixture.objects.filter(
            Q(home_team_id__in=team_ids) | Q(away_team_id__in=team_ids)
        )
        .exclude(status=Fixture.Status.CANCELLED)
        .select_related("home_team", "away_team"),
        range_start,
        range_end,
    )
    for fixture in fixtures:
        team = (
            fixture.home_team
            if fixture.home_team_id in team_ids
            else fixture.away_team
        )
        score = (
            f" {fixture.home_score}–{fixture.away_score}"
            if fixture.home_score is not None and fixture.away_score is not None
            else ""
        )
        items.append(
            {
                "kind": "fixture",
                "title": f"{fixture.home_team.name} vs {fixture.away_team.name}{score}",
                "start": fixture.starts_at,
                "end": fixture.starts_at,
                "all_day": False,
                "url": reverse("teams:fixture_list", kwargs={"slug": team.slug}),
                "status": fixture.status,
                "ref_id": fixture.pk,
            }
        )
    return items


def _calendar_content(user, range_start, range_end):
    from challenges.models import ChallengeParticipation
    from posts.models import Post
    from videos.models import LiveStream

    items = []

    posts = Post.objects.filter(
        author=user,
        status=Post.Status.SCHEDULED,
        publish_at__isnull=False,
        publish_at__lt=range_end,
        publish_at__gte=range_start,
    ).order_by("publish_at")[:100]
    for post in posts:
        items.append(
            {
                "kind": "post",
                "title": f"Scheduled post: {post.body[:60]}",
                "start": post.publish_at,
                "end": post.publish_at,
                "all_day": False,
                "url": reverse("posts:post_update", kwargs={"pk": post.pk}),
                "status": post.status,
                "ref_id": post.pk,
            }
        )

    participations = (
        ChallengeParticipation.objects.filter(
            user=user,
            status__in=[
                ChallengeParticipation.Status.JOINED,
                ChallengeParticipation.Status.COMPLETED,
            ],
        )
        .select_related("challenge")
        .order_by("challenge__starts_on")[:100]
    )
    start_day, end_day = _day_range(range_start, range_end)
    for participation in participations:
        challenge = participation.challenge
        span_start = challenge.starts_on or challenge.ends_on
        span_end = challenge.ends_on or challenge.starts_on
        if not span_start or not span_end:
            continue
        if span_end < start_day or span_start > end_day:
            continue
        items.append(
            {
                "kind": "challenge",
                "title": f"Challenge: {challenge.title}",
                "start": span_start,
                "end": span_end,
                "all_day": True,
                "url": reverse(
                    "challenges:challenge_detail", kwargs={"slug": challenge.slug}
                ),
                "status": challenge.status,
                "ref_id": challenge.pk,
            }
        )

    streams = LiveStream.objects.filter(
        host=user,
        status__in=[LiveStream.Status.SCHEDULED, LiveStream.Status.LIVE],
        scheduled_at__isnull=False,
        scheduled_at__lt=range_end,
        scheduled_at__gte=range_start,
    ).order_by("scheduled_at")[:50]
    for stream in streams:
        items.append(
            {
                "kind": "livestream",
                "title": f"{stream.title} — livestream",
                "start": stream.scheduled_at,
                "end": stream.scheduled_at,
                "all_day": False,
                "url": reverse(
                    "videos:livestream_detail", kwargs={"slug": stream.slug}
                ),
                "status": stream.status,
                "ref_id": stream.pk,
            }
        )
    return items


def list_calendar_items(user, range_start, range_end):
    """All calendar items belonging to ``user`` within the range."""
    items = []
    items += _calendar_events(user, range_start, range_end)
    items += _calendar_bookings(user, range_start, range_end)
    items += _calendar_availability(user, range_start, range_end)
    items += _calendar_training(user, range_start, range_end)
    items += _calendar_teams(user, range_start, range_end)
    items += _calendar_content(user, range_start, range_end)
    return items[:500]


def list_discover_events(user, range_start, range_end, filters=None):
    """Published events visible to ``user`` within the range."""
    from events.models import Event

    filters = filters or {}
    queryset = _overlap(
        Event.objects.published().visible_to(user), range_start, range_end
    )

    event_type = filters.get("event_type", "").strip()
    if event_type in Event.EventType.values:
        queryset = queryset.filter(event_type=event_type)

    interest_id = filters.get("interest", "").strip()
    if interest_id.isdigit():
        queryset = queryset.filter(interests__pk=int(interest_id))

    q = filters.get("q", "").strip()
    if q:
        queryset = queryset.filter(
            Q(title__icontains=q)
            | Q(place_name__icontains=q)
            | Q(venue__name__icontains=q)
            | Q(venue__suburb__name__icontains=q)
            | Q(venue__suburb__city__name__icontains=q)
        )

    return queryset.select_related("venue", "organizer").order_by("starts_at")[:300]
