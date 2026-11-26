from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from .models import BadgeAward, LevelDefinition, PointsEntry, UserStreak


def level_for_points(points):
    """Highest LevelDefinition whose min_points threshold is met."""
    return (
        LevelDefinition.objects.filter(min_points__lte=points)
        .order_by("-level")
        .first()
    )


def level_progress(user):
    """Current level, points total and progress toward the next level."""
    total = points_total(user)
    level = level_for_points(total)
    next_level = (
        LevelDefinition.objects.filter(level__gt=level.level).order_by("level").first()
        if level is not None
        else LevelDefinition.objects.order_by("level").first()
    )
    progress = {
        "points": total,
        "level": level,
        "next_level": next_level,
        "percent": 100,
        "points_into_level": 0,
        "points_needed": 0,
    }
    if level is None:
        if next_level is not None:
            progress["percent"] = min(round(total / next_level.min_points * 100), 99) if next_level.min_points else 0
            progress["points_needed"] = max(next_level.min_points - total, 0)
        return progress
    if next_level is not None and next_level.min_points > level.min_points:
        span = next_level.min_points - level.min_points
        into = total - level.min_points
        progress["points_into_level"] = into
        progress["points_needed"] = max(next_level.min_points - total, 0)
        progress["percent"] = min(round(into / span * 100), 100) if span else 100
    return progress


def award_points(user, points, reason, source=None):
    total_before = points_total(user)
    entry = PointsEntry.objects.create(
        user=user, points=points, reason=reason
    )
    if source is not None:
        from django.contrib.contenttypes.models import ContentType

        entry.source_content_type = ContentType.objects.get_for_model(source)
        entry.source_object_id = source.pk
        entry.save(update_fields=["source_content_type", "source_object_id", "updated_at"])
    new_total = total_before + points
    old_level = level_for_points(total_before)
    new_level = level_for_points(new_total)
    if new_level is not None and (
        old_level is None or new_level.level > old_level.level
    ):
        from notifications.services import send_notification

        send_notification(
            user,
            "achievement",
            f"Level up! You reached {new_level.name} (Level {new_level.level})",
            body=f"{reason}. You now have {new_total} points.",
            content_object=entry,
        )
    return entry


def points_total(user):
    return PointsEntry.objects.filter(user=user).aggregate(
        total=Sum("points")
    )["total"] or 0


def award_badge(user, badge, reason=""):
    award, created = BadgeAward.objects.get_or_create(
        user=user, badge=badge, defaults={"reason": reason}
    )
    return award


def update_streak(user, activity_on=None):
    """Bump the daily streak; resets when a day was missed."""
    activity_on = activity_on or timezone.localdate()
    streak, _ = UserStreak.objects.get_or_create(user=user)
    if streak.last_activity_on == activity_on:
        return streak
    if streak.last_activity_on == activity_on - timedelta(days=1):
        streak.current_streak += 1
    else:
        streak.current_streak = 1
    streak.longest_streak = max(streak.longest_streak, streak.current_streak)
    streak.last_activity_on = activity_on
    streak.save()
    return streak
