from django.contrib import admin

from .models import (
    ApplicationStatusEvent,
    InterviewSchedule,
    JobAlert,
    JobApplication,
    JobListing,
    ReferenceRequest,
)


@admin.register(JobListing)
class JobListingAdmin(admin.ModelAdmin):
    list_display = ["title", "employer", "listing_type", "status", "closes_on"]
    list_filter = ["listing_type", "status"]
    search_fields = ["title", "employer__name", "poster__username"]
    prepopulated_fields = {"slug": ("title",)}
    actions = ["open_selected", "close_selected"]

    @admin.action(description="Activate selected listings")
    def open_selected(self, request, queryset):
        queryset.filter(status="draft").update(status="active")

    @admin.action(description="Expire selected listings")
    def close_selected(self, request, queryset):
        queryset.exclude(status__in=["filled", "expired"]).update(status="expired")


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ["applicant", "listing", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["applicant__username", "listing__title"]


@admin.register(ApplicationStatusEvent)
class ApplicationStatusEventAdmin(admin.ModelAdmin):
    list_display = ["application", "to_status", "changed_by", "created_at"]


@admin.register(InterviewSchedule)
class InterviewScheduleAdmin(admin.ModelAdmin):
    list_display = ["application", "interviewer", "starts_at", "status"]
    list_filter = ["status"]


@admin.register(ReferenceRequest)
class ReferenceRequestAdmin(admin.ModelAdmin):
    list_display = ["application", "referee_name", "status"]
    list_filter = ["status"]


@admin.register(JobAlert)
class JobAlertAdmin(admin.ModelAdmin):
    list_display = ["user", "keywords", "city", "is_active"]
    list_filter = ["is_active"]
