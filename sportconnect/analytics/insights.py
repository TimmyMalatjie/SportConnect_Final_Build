from collections import Counter

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, Q
from django.db.models.functions import ExtractHour, TruncDate
from django.utils import timezone

from analytics.models import (
    ContentImpression,
    ConversionEvent,
    ProfileViewEvent,
)


def _date_range(queryset, field, start_date, end_date):
    if start_date:
        queryset = queryset.filter(**{f"{field}__date__gte": start_date})
    if end_date:
        queryset = queryset.filter(**{f"{field}__date__lte": end_date})
    return queryset


def _grouped_counts(queryset):
    return dict(
        queryset.values("object_id")
        .annotate(total=Count("pk"))
        .values_list("object_id", "total")
    )


def _post_insights(user, start_date, end_date):
    from posts.models import Comment, Post, Reaction

    posts = _date_range(
        Post.objects.published().filter(author=user), "created_at", start_date, end_date
    )
    post_ids = list(posts.values_list("pk", flat=True))
    post_type = ContentType.objects.get_for_model(Post)
    reactions = _date_range(
        Reaction.objects.filter(
            content_type=post_type, object_id__in=post_ids
        ),
        "created_at",
        start_date,
        end_date,
    )
    comments = _date_range(
        Comment.objects.filter(
            content_type=post_type, object_id__in=post_ids
        ),
        "created_at",
        start_date,
        end_date,
    )
    impressions = _date_range(
        ContentImpression.objects.filter(
            owner=user, content_type=post_type, object_id__in=post_ids
        ),
        "created_at",
        start_date,
        end_date,
    )
    reaction_counts = _grouped_counts(reactions)
    comment_counts = _grouped_counts(comments)
    impression_counts = _grouped_counts(impressions)
    popular_content = []
    for post in posts:
        reaction_count = reaction_counts.get(post.pk, 0)
        comment_count = comment_counts.get(post.pk, 0)
        impression_count = impression_counts.get(post.pk, 0)
        popular_content.append(
            {
                "post": post,
                "reactions": reaction_count,
                "comments": comment_count,
                "impressions": impression_count,
                "engagement": reaction_count + comment_count,
            }
        )
    popular_content.sort(
        key=lambda item: (
            item["engagement"],
            item["impressions"],
            item["post"].created_at,
        ),
        reverse=True,
    )

    reaction_type_labels = dict(Reaction.ReactionType.choices)
    reaction_breakdown = [
        {
            "type": row["reaction_type"],
            "label": reaction_type_labels.get(row["reaction_type"], row["reaction_type"]),
            "total": row["total"],
        }
        for row in reactions.values("reaction_type")
        .annotate(total=Count("pk"))
        .order_by("-total")
    ]

    engagement_by_day = Counter()
    for row in (
        reactions.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(total=Count("pk"))
    ):
        engagement_by_day[row["day"]] += row["total"]
    for row in (
        comments.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(total=Count("pk"))
    ):
        engagement_by_day[row["day"]] += row["total"]
    engagement_trend = [
        {"day": day.isoformat(), "total": total}
        for day, total in sorted(engagement_by_day.items())
    ]

    return {
        "post_count": len(post_ids),
        "reaction_count": sum(reaction_counts.values()),
        "comment_count": sum(comment_counts.values()),
        "impression_count": sum(impression_counts.values()),
        "popular_content": popular_content[:5],
        "reaction_breakdown": reaction_breakdown,
        "engagement_trend": engagement_trend,
    }


def _athlete_insights(profile, start_date, end_date):
    from athletes.models import Goal, PerformanceMetric
    from profiles.models import Achievement
    from training.models import WorkoutEntry, WorkoutSession

    sessions = _date_range(
        WorkoutSession.objects.filter(profile=profile),
        "started_at",
        start_date,
        end_date,
    )
    session_values = list(sessions.values_list("started_at", "ended_at"))
    training_minutes = sum(
        max(0, int((ended_at - started_at).total_seconds() // 60))
        for started_at, ended_at in session_values
        if ended_at
    )
    entries = WorkoutEntry.objects.filter(session__profile=profile)
    if start_date:
        entries = entries.filter(session__started_at__date__gte=start_date)
    if end_date:
        entries = entries.filter(session__started_at__date__lte=end_date)

    achievements = Achievement.objects.filter(profile=profile)
    if start_date:
        achievements = achievements.filter(achieved_on__gte=start_date)
    if end_date:
        achievements = achievements.filter(achieved_on__lte=end_date)

    latest_metrics_by_unit = {}
    for metric in PerformanceMetric.objects.filter(profile=profile).select_related(
        "metric_type"
    ).order_by("-recorded_on", "-pk"):
        latest_metrics_by_unit.setdefault(metric.unit, metric)

    goals = []
    for goal in Goal.objects.filter(profile=profile).prefetch_related("milestones"):
        milestones = list(goal.milestones.all())
        completed_count = sum(bool(milestone.completed_on) for milestone in milestones)
        progress = (
            round(completed_count * 100 / len(milestones))
            if milestones
            else (100 if goal.status == Goal.Status.COMPLETED else 0)
        )
        goals.append(
            {
                "goal": goal,
                "completed_milestones": completed_count,
                "milestone_count": len(milestones),
                "progress": progress,
                "current_metric": latest_metrics_by_unit.get(goal.target_unit),
            }
        )

    latest_metrics = list(latest_metrics_by_unit.values())[:5]

    minutes_by_day = Counter()
    for started_at, ended_at in session_values:
        if ended_at:
            day = timezone.localtime(started_at).date().isoformat()
            minutes_by_day[day] += int(
                (ended_at - started_at).total_seconds() // 60
            )
    training_minutes_trend = [
        {"day": day, "minutes": minutes}
        for day, minutes in sorted(minutes_by_day.items())
    ]

    return {
        "training": {
            "session_count": len(session_values),
            "completed_sessions": sum(ended_at is not None for _, ended_at in session_values),
            "minutes": training_minutes,
            "entry_count": entries.count(),
        },
        "achievements": achievements.order_by("-achieved_on")[:10],
        "goals": goals,
        "latest_metrics": latest_metrics,
        "training_minutes_trend": training_minutes_trend,
    }


def _professional_insights(user, profile_views, bookings, start_date, end_date):
    from bookings.models import Booking
    from coaching.models import CoachingRelationship

    relationships = CoachingRelationship.objects.filter(coach=user)
    active_clients = relationships.filter(
        status=CoachingRelationship.Status.ACTIVE
    ).count()
    total_clients = relationships.count()
    booking_rows = list(bookings.values("owner_id").annotate(total=Count("pk")))
    repeat_clients = sum(row["total"] > 1 for row in booking_rows)
    view_count = profile_views.count()
    search_referral_views = profile_views.filter(source="search").count()
    booking_count = bookings.count()

    audience_roles = []
    role_counts = (
        profile_views.filter(viewer__isnull=False)
        .values("viewer__signup_role")
        .annotate(total=Count("pk"))
        .order_by("-total")
    )
    role_labels = dict(get_user_model().SignupRole.choices)
    for row in role_counts:
        if row["total"] >= 3:
            audience_roles.append(
                {
                    "label": role_labels.get(
                        row["viewer__signup_role"], "Other"
                    ),
                    "count": row["total"],
                }
            )

    hourly_counts = {
        row["hour"]: row["views"]
        for row in profile_views.annotate(hour=ExtractHour("created_at"))
        .values("hour")
        .annotate(views=Count("pk"))
    }
    hourly_profile_views = [
        {"hour": hour, "views": hourly_counts.get(hour, 0)} for hour in range(24)
    ]

    peak_activity = (
        profile_views.annotate(hour=ExtractHour("created_at"))
        .values("hour")
        .annotate(views=Count("pk"))
        .order_by("-views", "hour")[:5]
    )

    status_labels = dict(Booking.Status.choices)
    booking_status = [
        {
            "status": row["status"],
            "label": status_labels.get(row["status"], row["status"]),
            "total": row["total"],
        }
        for row in bookings.values("status")
        .annotate(total=Count("pk"))
        .order_by("-total")
    ]

    booking_trend_qs = Booking.objects.filter(service__owner=user)
    if start_date:
        booking_trend_qs = booking_trend_qs.filter(starts_at__date__gte=start_date)
    if end_date:
        booking_trend_qs = booking_trend_qs.filter(starts_at__date__lte=end_date)
    booking_trend = list(
        booking_trend_qs.annotate(day=TruncDate("starts_at"))
        .values("day")
        .annotate(total=Count("pk"))
        .order_by("day")
    )

    return {
        "active_clients": active_clients,
        "total_clients": total_clients,
        "client_retention_rate": (
            round(active_clients * 100 / total_clients, 1)
            if total_clients
            else 0
        ),
        "booking_count": booking_count,
        "search_referral_views": search_referral_views,
        "repeat_clients": repeat_clients,
        "profile_to_booking_rate": (
            round(booking_count * 100 / view_count, 1) if view_count else 0
        ),
        "peak_activity": [
            {"hour": row["hour"], "views": row["views"]}
            for row in peak_activity
        ],
        "hourly_profile_views": hourly_profile_views,
        "booking_status": booking_status,
        "booking_trend": booking_trend,
        "audience_roles": audience_roles,
        "audience_roles_suppressed": bool(role_counts) and not audience_roles,
    }


def _team_insights(team, start_date, end_date):
    from connections.models import Follow
    from events.models import Event, EventRegistration
    from recruitment.models import RecruitmentApplication, RecruitmentPost
    from teams.models import (
        AttendanceRecord,
        Fixture,
        Team,
        TeamMembership,
        TeamTrainingSession,
    )

    members = TeamMembership.objects.filter(
        team=team, status=TeamMembership.Status.ACTIVE
    )
    member_ids = list(members.values_list("user_id", flat=True))
    sessions = _date_range(
        TeamTrainingSession.objects.filter(team=team),
        "starts_at",
        start_date,
        end_date,
    )
    attendance = AttendanceRecord.objects.filter(session__in=sessions)
    attended = attendance.filter(
        status__in=[
            AttendanceRecord.Status.ATTENDED,
            AttendanceRecord.Status.LATE,
        ]
    )
    events = _date_range(
        Event.objects.filter(
            team=team,
            status__in=[Event.Status.PUBLISHED, Event.Status.COMPLETED],
        ),
        "starts_at",
        start_date,
        end_date,
    )
    registrations = EventRegistration.objects.filter(event__in=events)
    event_attendance = registrations.filter(
        status=EventRegistration.Status.ATTENDED
    )

    activity_counts = Counter(attended.values_list("user_id", flat=True))
    activity_counts.update(event_attendance.values_list("user_id", flat=True))
    activity_levels = {"regular": 0, "occasional": 0, "inactive": 0}
    for user_id in member_ids:
        count = activity_counts[user_id]
        if count >= 3:
            activity_levels["regular"] += 1
        elif count:
            activity_levels["occasional"] += 1
        else:
            activity_levels["inactive"] += 1

    recruitment_posts = _date_range(
        RecruitmentPost.objects.filter(team=team), "created_at", start_date, end_date
    )
    applications = _date_range(
        RecruitmentApplication.objects.filter(post__team=team),
        "created_at",
        start_date,
        end_date,
    )
    status_counts = dict(
        applications.values("status")
        .annotate(total=Count("pk"))
        .values_list("status", "total")
    )
    event_rows = list(
        events.annotate(
            attendance_count=Count(
                "registrations",
                filter=Q(registrations__status=EventRegistration.Status.ATTENDED),
            )
        ).order_by("starts_at")[:10]
    )
    impressions = _date_range(
        team.content_impressions.all(), "created_at", start_date, end_date
    )
    team_type = ContentType.objects.get_for_model(Team)
    team_followers = Follow.objects.filter(
        content_type=team_type, object_id=team.pk
    )
    fixture_query = Q(home_team=team) | Q(away_team=team)
    fixtures = _date_range(
        Fixture.objects.filter(fixture_query, status=Fixture.Status.COMPLETED),
        "starts_at",
        start_date,
        end_date,
    )
    return {
        "team": team,
        "member_count": len(member_ids),
        "new_members": _date_range(members, "created_at", start_date, end_date).count(),
        "active_members": sum(
            bool(activity_counts[user_id]) for user_id in member_ids
        ),
        "member_activity": activity_levels,
        "session_count": sessions.count(),
        "training_attendance": attended.count(),
        "training_attendance_rate": (
            round(attended.count() * 100 / attendance.count(), 1)
            if attendance.exists()
            else 0
        ),
        "event_count": events.count(),
        "event_registrations": registrations.count(),
        "event_attendance": event_attendance.count(),
        "events": event_rows,
        "follower_count": team_followers.count(),
        "impression_count": impressions.count(),
        "completed_fixtures": fixtures.count(),
        "recruitment_post_count": recruitment_posts.count(),
        "application_count": applications.count(),
        "application_statuses": [
            {
                "label": label,
                "count": status_counts.get(value, 0),
            }
            for value, label in RecruitmentApplication.Status.choices
        ],
    }


def build_analytics_insights(user, start_date=None, end_date=None):
    from bookings.models import Booking
    from connections.models import Follow
    from profiles.models import AthleteProfile, Profile
    from teams.models import Team

    profile = Profile.objects.filter(user=user).first()
    profile_views = ProfileViewEvent.objects.filter(profile=profile) if profile else (
        ProfileViewEvent.objects.none()
    )
    profile_views = _date_range(
        profile_views.select_related("viewer"), "created_at", start_date, end_date
    )
    impressions = _date_range(
        ContentImpression.objects.filter(owner=user),
        "created_at",
        start_date,
        end_date,
    )
    conversions = _date_range(
        ConversionEvent.objects.filter(owner=user),
        "created_at",
        start_date,
        end_date,
    )
    post_insights = _post_insights(user, start_date, end_date)

    user_type = ContentType.objects.get_for_model(get_user_model())
    followers = Follow.objects.filter(
        content_type=user_type, object_id=user.pk
    )
    follower_growth = _date_range(
        followers, "created_at", start_date, end_date
    ).annotate(day=TruncDate("created_at")).values("day").annotate(
        followers=Count("pk")
    ).order_by("day")

    bookings = _date_range(
        Booking.objects.filter(service__owner=user).select_related(
            "owner", "service"
        ),
        "created_at",
        start_date,
        end_date,
    )
    is_athlete = AthleteProfile.objects.filter(profile=profile).exists() if profile else False
    has_professional_profile = (
        hasattr(profile, "professional_profile") if profile else False
    )
    professional_insights = (
        _professional_insights(user, profile_views, bookings, start_date, end_date)
        if has_professional_profile
        else {}
    )
    teams = Team.objects.filter(manager=user).order_by("name")
    team_insights = [
        _team_insights(team, start_date, end_date) for team in teams
    ]

    return {
        "analytics_counts": {
            "profile_views": profile_views.count(),
            "impressions": impressions.count(),
            "conversions": (
                conversions.exclude(kind=ConversionEvent.Kind.BOOKING).count()
                + conversions.filter(
                    kind=ConversionEvent.Kind.BOOKING
                ).filter(
                    Q(content_type__isnull=True)
                    | ~Q(content_type=ContentType.objects.get_for_model(Booking))
                ).count()
                + bookings.count()
            ),
        },
        "profile_view_trend": list(
            profile_views.annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(views=Count("pk"))
            .order_by("day")
        ),
        "follower_count": followers.count(),
        "new_followers": _date_range(
            followers, "created_at", start_date, end_date
        ).count(),
        "follower_growth": list(follower_growth),
        "impression_trend": list(
            impressions.annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(total=Count("pk"))
            .order_by("day")
        ),
        "conversion_trend": list(
            conversions.annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(total=Count("pk"))
            .order_by("day")
        ),
        "post_engagement": post_insights,
        "is_athlete": is_athlete,
        "athlete_insights": (
            _athlete_insights(profile, start_date, end_date) if is_athlete else {}
        ),
        "is_professional": has_professional_profile,
        "professional_insights": professional_insights,
        "teams": team_insights,
        "conversions": conversions.order_by("-created_at")[:10],
    }
