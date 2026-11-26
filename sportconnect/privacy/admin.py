from django.contrib import admin

from .models import (
    AuditLogEntry,
    ConsentRecord,
    DataDeletionRequest,
    DataExportRequest,
    LegalAcceptance,
    LegalDocument,
    ParentalConsent,
    PrivacySetting,
)


@admin.register(PrivacySetting)
class PrivacySettingAdmin(admin.ModelAdmin):
    list_display = ["user", "visibility", "allow_messages", "allow_health_data_sharing"]
    list_filter = ["visibility", "allow_messages"]
    search_fields = ["user__username"]


@admin.register(ConsentRecord)
class ConsentRecordAdmin(admin.ModelAdmin):
    list_display = ["user", "consent_type", "is_granted", "version", "created_at"]
    list_filter = ["consent_type", "is_granted"]
    search_fields = ["user__username"]


@admin.register(ParentalConsent)
class ParentalConsentAdmin(admin.ModelAdmin):
    list_display = ["user", "parent", "guardian_name", "consented_on"]
    search_fields = ["user__username", "guardian_name"]


@admin.register(LegalDocument)
class LegalDocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "version", "slug", "published_at"]
    search_fields = ["title"]
    prepopulated_fields = {"slug": ("title",)}


@admin.register(LegalAcceptance)
class LegalAcceptanceAdmin(admin.ModelAdmin):
    list_display = ["user", "document", "created_at"]
    search_fields = ["user__username", "document__title"]


@admin.register(DataExportRequest)
class DataExportRequestAdmin(admin.ModelAdmin):
    list_display = ["user", "status", "created_at", "expires_at"]
    list_filter = ["status"]
    search_fields = ["user__username"]


@admin.register(DataDeletionRequest)
class DataDeletionRequestAdmin(admin.ModelAdmin):
    list_display = ["user", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["user__username"]


@admin.register(AuditLogEntry)
class AuditLogEntryAdmin(admin.ModelAdmin):
    list_display = ["action", "actor", "content_type", "object_id", "created_at"]
    list_filter = ["action", "content_type"]
    search_fields = ["actor__username", "action"]
    readonly_fields = ["created_at", "updated_at"]
