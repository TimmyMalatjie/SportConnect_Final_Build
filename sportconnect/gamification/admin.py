from django.contrib import admin

from .models import (
    Badge, BadgeAward, Leaderboard, LeaderboardEntry, LevelDefinition,
    PlatformAward, PointsEntry, UserStreak,
)


@admin.register(Badge)
class BadgeAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "points_value"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(BadgeAward)
class BadgeAwardAdmin(admin.ModelAdmin):
    list_display = ["user", "badge", "awarded_at"]


@admin.register(PointsEntry)
class PointsEntryAdmin(admin.ModelAdmin):
    list_display = ["user", "points", "reason", "created_at"]


@admin.register(LevelDefinition)
class LevelDefinitionAdmin(admin.ModelAdmin):
    list_display = ["level", "name", "min_points", "max_points"]


@admin.register(UserStreak)
class UserStreakAdmin(admin.ModelAdmin):
    list_display = ["user", "current_streak", "longest_streak", "last_activity_on"]


@admin.register(Leaderboard)
class LeaderboardAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "scope", "period"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(LeaderboardEntry)
class LeaderboardEntryAdmin(admin.ModelAdmin):
    list_display = ["leaderboard", "user", "score", "rank"]


@admin.register(PlatformAward)
class PlatformAwardAdmin(admin.ModelAdmin):
    list_display = ["title", "user", "awarded_by", "awarded_on"]
