from django.contrib import admin

from .models import (
    Appeal,
    BannedIdentifier,
    ContentFilterRule,
    ModerationAction,
    ModerationCase,
    Report,
    Suspension,
)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["reporter", "reason", "status", "created_at"]
    list_filter = ["reason", "status"]
    search_fields = ["reporter__username"]


@admin.register(ModerationCase)
class ModerationCaseAdmin(admin.ModelAdmin):
    list_display = ["pk", "subject_user", "status", "priority", "assigned_to"]
    list_filter = ["status", "priority"]


@admin.register(ModerationAction)
class ModerationActionAdmin(admin.ModelAdmin):
    list_display = ["case", "moderator", "action", "created_at"]
    list_filter = ["action"]


@admin.register(Appeal)
class AppealAdmin(admin.ModelAdmin):
    list_display = ["user", "moderation_case", "status", "reviewed_by"]
    list_filter = ["status"]


@admin.register(Suspension)
class SuspensionAdmin(admin.ModelAdmin):
    list_display = ["user", "starts_at", "ends_at", "is_active", "issued_by"]
    list_filter = ["is_active"]


@admin.register(BannedIdentifier)
class BannedIdentifierAdmin(admin.ModelAdmin):
    list_display = ["kind", "value", "is_active", "reason"]
    list_filter = ["kind", "is_active"]


@admin.register(ContentFilterRule)
class ContentFilterRuleAdmin(admin.ModelAdmin):
    list_display = ["pattern", "action", "is_active", "scope"]
    list_filter = ["action", "is_active"]
