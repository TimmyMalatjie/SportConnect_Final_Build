from django.contrib import admin

from .models import VerificationDocument, VerificationRequest


class VerificationDocumentInline(admin.TabularInline):
    model = VerificationDocument
    extra = 0


@admin.register(VerificationRequest)
class VerificationRequestAdmin(admin.ModelAdmin):
    list_display = ["public_id", "user", "kind", "status", "created_at"]
    list_filter = ["kind", "status"]
    search_fields = ["user__username", "public_id"]
    readonly_fields = ["public_id", "created_at", "updated_at"]
    inlines = [VerificationDocumentInline]
    actions = ["approve_selected", "reject_selected"]

    @admin.action(description="Approve selected requests")
    def approve_selected(self, request, queryset):
        for obj in queryset.filter(status=VerificationRequest.Status.PENDING):
            obj.approve(request.user)

    @admin.action(description="Reject selected requests")
    def reject_selected(self, request, queryset):
        for obj in queryset.filter(status=VerificationRequest.Status.PENDING):
            obj.reject(request.user)


@admin.register(VerificationDocument)
class VerificationDocumentAdmin(admin.ModelAdmin):
    list_display = ["document_type", "request", "created_at"]
    list_filter = ["document_type"]
    search_fields = ["request__user__username"]
