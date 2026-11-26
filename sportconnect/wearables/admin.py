
from django.contrib import admin
from .models import (
    DailyActivitySummary,
    ImportedActivity,
    NutritionLogEntry,
    RecoveryMetric,
    SleepRecord,
    WearableConnection,
    WearableWebhookEvent,
    WearableSyncRun,
)


class ImportedActivityInline(admin.TabularInline):
    model = ImportedActivity
    extra = 0


class WearableSyncRunInline(admin.TabularInline):
    model = WearableSyncRun
    extra = 0


@admin.register(WearableConnection)
class WearableConnectionAdmin(admin.ModelAdmin):
    list_display = ["user", "provider", "status", "last_synced_at"]
    list_filter = ["provider", "status"]
    search_fields = ["user__username", "external_id"]
    readonly_fields = ["access_token", "refresh_token", "created_at", "updated_at"]
    inlines = [ImportedActivityInline, WearableSyncRunInline]


@admin.register(WearableSyncRun)
class WearableSyncRunAdmin(admin.ModelAdmin):
    list_display = ["connection", "status", "activities_imported", "created_at"]
    list_filter = ["status"]
    search_fields = ["connection__user__username", "connection__provider"]


@admin.register(WearableWebhookEvent)
class WearableWebhookEventAdmin(admin.ModelAdmin):
    list_display = ["provider", "event_type", "external_id", "is_processed"]
    list_filter = ["provider", "is_processed"]
    search_fields = ["external_id", "event_type"]


@admin.register(ImportedActivity)
class ImportedActivityAdmin(admin.ModelAdmin):
    list_display = ["name", "connection", "activity_type", "started_at"]
    list_filter = ["activity_type", "connection__provider"]
    search_fields = ["name", "external_id"]


@admin.register(DailyActivitySummary)
class DailyActivitySummaryAdmin(admin.ModelAdmin):
    list_display = ["user", "date", "steps", "distance_m", "calories"]
    search_fields = ["user__username"]


@admin.register(SleepRecord)
class SleepRecordAdmin(admin.ModelAdmin):
    list_display = ["user", "recorded_on", "duration_minutes", "quality"]
    search_fields = ["user__username"]


@admin.register(RecoveryMetric)
class RecoveryMetricAdmin(admin.ModelAdmin):
    list_display = ["user", "metric", "value", "unit", "recorded_on"]
    list_filter = ["metric"]
    search_fields = ["user__username"]


@admin.register(NutritionLogEntry)
class NutritionLogEntryAdmin(admin.ModelAdmin):
    list_display = ["user", "logged_on", "meal_type", "description", "calories"]
    list_filter = ["meal_type"]
    search_fields = ["user__username", "description"]