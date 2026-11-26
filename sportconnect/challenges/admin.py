from django.contrib import admin

from .models import (
    Challenge,
    ChallengeEntry,
    ChallengeFundraiser,
    ChallengeParticipation,
    ChallengeTeam,
)


class ChallengeTeamInline(admin.TabularInline):
    model = ChallengeTeam
    extra = 0


class ChallengeParticipationInline(admin.TabularInline):
    model = ChallengeParticipation
    extra = 0


class ChallengeFundraiserInline(admin.TabularInline):
    model = ChallengeFundraiser
    extra = 0


@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    list_display = ["title", "challenge_type", "status", "starts_on", "ends_on"]
    list_filter = ["challenge_type", "status", "visibility"]
    search_fields = ["title", "owner__username"]
    prepopulated_fields = {"slug": ("title",)}
    inlines = [ChallengeTeamInline, ChallengeParticipationInline, ChallengeFundraiserInline]
    actions = ["activate_selected", "complete_selected"]

    @admin.action(description="Activate selected challenges")
    def activate_selected(self, request, queryset):
        for challenge in queryset.filter(status__in=["draft", "upcoming"]):
            challenge.activate()

    @admin.action(description="Complete selected challenges")
    def complete_selected(self, request, queryset):
        for challenge in queryset.filter(status="active"):
            challenge.complete()


@admin.register(ChallengeTeam)
class ChallengeTeamAdmin(admin.ModelAdmin):
    list_display = ["team", "challenge", "joined_on"]
    search_fields = ["team__name", "challenge__title"]


@admin.register(ChallengeParticipation)
class ChallengeParticipationAdmin(admin.ModelAdmin):
    list_display = ["user", "challenge", "status", "progress_value"]
    list_filter = ["status"]
    search_fields = ["user__username", "challenge__title"]


@admin.register(ChallengeEntry)
class ChallengeEntryAdmin(admin.ModelAdmin):
    list_display = ["participation", "value", "unit", "logged_on"]
    search_fields = ["participation__user__username", "note"]


@admin.register(ChallengeFundraiser)
class ChallengeFundraiserAdmin(admin.ModelAdmin):
    list_display = ["title", "challenge", "goal_amount", "raised_amount", "currency_code"]
    search_fields = ["title", "challenge__title"]
