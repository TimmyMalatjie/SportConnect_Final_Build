from django.contrib import admin

from .models import (
    AttendanceRecord,
    Fixture,
    Season,
    Team,
    TeamAnnouncement,
    TeamDocument,
    TeamMembership,
    TeamTrainingSession,
)


class TeamMembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 0


class SeasonInline(admin.TabularInline):
    model = Season
    extra = 0


class TeamTrainingSessionInline(admin.TabularInline):
    model = TeamTrainingSession
    extra = 0


class FixtureInline(admin.TabularInline):
    model = Fixture
    fk_name = "home_team"
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ["name", "organization", "sport", "manager", "member_count"]
    list_filter = ["visibility", "sport"]
    search_fields = ["name", "organization__name", "manager__username"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [TeamMembershipInline, SeasonInline, TeamTrainingSessionInline, FixtureInline]


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "team", "role", "status", "jersey_number"]
    list_filter = ["status", "role"]
    search_fields = ["user__username", "team__name"]


@admin.register(Season)
class SeasonAdmin(admin.ModelAdmin):
    list_display = ["name", "team", "starts_on", "ends_on", "is_current"]
    list_filter = ["is_current"]
    search_fields = ["name", "team__name"]


@admin.register(Fixture)
class FixtureAdmin(admin.ModelAdmin):
    list_display = ["home_team", "away_team", "starts_at", "status"]
    list_filter = ["status"]
    search_fields = ["home_team__name", "away_team__name"]


@admin.register(TeamTrainingSession)
class TeamTrainingSessionAdmin(admin.ModelAdmin):
    list_display = ["title", "team", "coach", "starts_at"]
    search_fields = ["title", "team__name"]


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ["user", "session", "status"]
    list_filter = ["status"]
    search_fields = ["user__username", "session__title"]


@admin.register(TeamDocument)
class TeamDocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "team", "category", "position"]
    search_fields = ["title", "team__name"]


@admin.register(TeamAnnouncement)
class TeamAnnouncementAdmin(admin.ModelAdmin):
    list_display = ["title", "team", "author", "created_at"]
    search_fields = ["title", "team__name"]
