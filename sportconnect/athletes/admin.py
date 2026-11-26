from django.contrib import admin

from .models import (
    BodyMeasurement,
    CompetitionChecklistItem,
    CompetitionEntry,
    CompetitionReflection,
    Goal,
    GoalMilestone,
    PerformanceMetric,
    PerformanceMetricType,
    PersonalRecord,
    TrainingLoadSnapshot,
)


class GoalMilestoneInline(admin.TabularInline):
    model = GoalMilestone
    extra = 0


class CompetitionChecklistItemInline(admin.TabularInline):
    model = CompetitionChecklistItem
    extra = 0


@admin.register(BodyMeasurement)
class BodyMeasurementAdmin(admin.ModelAdmin):
    list_display = ["profile", "kind", "value", "unit", "measured_on"]
    list_filter = ["kind"]
    search_fields = ["profile__user__username"]


@admin.register(PerformanceMetricType)
class PerformanceMetricTypeAdmin(admin.ModelAdmin):
    list_display = ["name", "unit", "category", "sport"]
    search_fields = ["name"]
    list_filter = ["category"]


@admin.register(PerformanceMetric)
class PerformanceMetricAdmin(admin.ModelAdmin):
    list_display = ["profile", "metric_type", "value", "unit", "recorded_on"]
    list_filter = ["metric_type"]
    search_fields = ["profile__user__username", "metric_type__name"]


@admin.register(PersonalRecord)
class PersonalRecordAdmin(admin.ModelAdmin):
    list_display = ["profile", "metric_type", "value", "unit", "achieved_on"]
    search_fields = ["profile__user__username", "metric_type__name"]


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ["title", "profile", "status", "ends_on"]
    list_filter = ["status"]
    search_fields = ["title", "profile__user__username"]
    inlines = [GoalMilestoneInline]


@admin.register(GoalMilestone)
class GoalMilestoneAdmin(admin.ModelAdmin):
    list_display = ["title", "goal", "completed_on"]
    search_fields = ["title", "goal__title"]


@admin.register(TrainingLoadSnapshot)
class TrainingLoadSnapshotAdmin(admin.ModelAdmin):
    list_display = ["profile", "value", "recorded_on"]
    search_fields = ["profile__user__username"]


@admin.register(CompetitionEntry)
class CompetitionEntryAdmin(admin.ModelAdmin):
    list_display = ["profile", "event", "status", "bib_number"]
    list_filter = ["status"]
    search_fields = ["profile__user__username", "event__title"]
    inlines = [CompetitionChecklistItemInline]


@admin.register(CompetitionChecklistItem)
class CompetitionChecklistItemAdmin(admin.ModelAdmin):
    list_display = ["title", "entry", "position", "is_completed"]
    list_filter = ["is_completed"]


@admin.register(CompetitionReflection)
class CompetitionReflectionAdmin(admin.ModelAdmin):
    list_display = ["entry", "rating", "created_at"]
    search_fields = ["entry__profile__user__username", "body"]
