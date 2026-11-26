
from django.contrib import admin
from .models import (
    Exercise,
    PlannedSession,
    TrainingPhase,
    TrainingPlan,
    WorkoutEntry,
    WorkoutPartner,
    WorkoutSession,
)


class TrainingPhaseInline(admin.TabularInline):
    model = TrainingPhase
    extra = 0


class PlannedSessionInline(admin.TabularInline):
    model = PlannedSession
    extra = 0


class WorkoutEntryInline(admin.TabularInline):
    model = WorkoutEntry
    extra = 0


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ["name", "sport", "muscle_group"]
    search_fields = ["name", "muscle_group"]
    list_filter = ["sport"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(TrainingPlan)
class TrainingPlanAdmin(admin.ModelAdmin):
    list_display = ["title", "profile", "coach", "status", "sport"]
    list_filter = ["status"]
    search_fields = ["title", "profile__user__username"]
    inlines = [TrainingPhaseInline, PlannedSessionInline]


@admin.register(TrainingPhase)
class TrainingPhaseAdmin(admin.ModelAdmin):
    list_display = ["name", "plan", "position", "starts_on", "ends_on"]
    search_fields = ["name", "plan__title"]


@admin.register(PlannedSession)
class PlannedSessionAdmin(admin.ModelAdmin):
    list_display = ["title", "plan", "phase", "scheduled_on", "position"]
    search_fields = ["title", "plan__title"]


@admin.register(WorkoutSession)
class WorkoutSessionAdmin(admin.ModelAdmin):
    list_display = ["profile", "title", "started_at", "ended_at"]
    search_fields = ["profile__user__username", "title"]
    inlines = [WorkoutEntryInline]


@admin.register(WorkoutEntry)
class WorkoutEntryAdmin(admin.ModelAdmin):
    list_display = ["exercise", "session", "set_number", "reps", "weight"]
    list_filter = ["exercise"]
    search_fields = ["exercise__name", "session__profile__user__username"]


@admin.register(WorkoutPartner)
class WorkoutPartnerAdmin(admin.ModelAdmin):
    list_display = ["user", "session"]
    search_fields = ["user__username", "session__profile__user__username"]