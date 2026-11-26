from django.contrib import admin

from .models import (
    CarpoolOffer,
    CarpoolPassenger,
    Event,
    EventGalleryItem,
    EventRegistration,
    EventResult,
    EventSeries,
    EventUpdate,
    ResultCertificate,
    VolunteerShift,
    VolunteerSignup,
)


class EventRegistrationInline(admin.TabularInline):
    model = EventRegistration
    extra = 0


class EventUpdateInline(admin.TabularInline):
    model = EventUpdate
    extra = 0


class VolunteerShiftInline(admin.TabularInline):
    model = VolunteerShift
    extra = 0


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "event_type", "status", "starts_at", "organizer"]
    list_filter = ["event_type", "status", "visibility"]
    search_fields = ["title", "organizer__username"]
    prepopulated_fields = {"slug": ("title",)}
    date_hierarchy = "starts_at"
    inlines = [EventRegistrationInline, EventUpdateInline, VolunteerShiftInline]
    actions = ["publish_selected", "cancel_selected"]

    @admin.action(description="Publish selected events")
    def publish_selected(self, request, queryset):
        for event in queryset.filter(status=Event.Status.DRAFT):
            event.publish()

    @admin.action(description="Cancel selected events")
    def cancel_selected(self, request, queryset):
        for event in queryset.exclude(status=Event.Status.CANCELLED):
            event.cancel()


@admin.register(EventSeries)
class EventSeriesAdmin(admin.ModelAdmin):
    list_display = ["title", "organizer"]
    search_fields = ["title"]
    prepopulated_fields = {"slug": ("title",)}


@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ["user", "event", "status", "created_at"]
    list_filter = ["status", "event__event_type"]
    search_fields = ["user__username", "event__title"]


@admin.register(EventResult)
class EventResultAdmin(admin.ModelAdmin):
    list_display = ["user", "event", "position", "finish_time", "is_personal_best"]
    list_filter = ["is_personal_best"]
    search_fields = ["user__username", "event__title"]


@admin.register(EventUpdate)
class EventUpdateAdmin(admin.ModelAdmin):
    list_display = ["event", "author", "created_at"]
    search_fields = ["event__title", "author__username", "body"]


@admin.register(EventGalleryItem)
class EventGalleryItemAdmin(admin.ModelAdmin):
    list_display = ["event", "media", "position"]
    search_fields = ["event__title"]


@admin.register(CarpoolOffer)
class CarpoolOfferAdmin(admin.ModelAdmin):
    list_display = ["event", "driver", "leaves_at", "seats_available"]
    search_fields = ["event__title", "driver__username"]


@admin.register(CarpoolPassenger)
class CarpoolPassengerAdmin(admin.ModelAdmin):
    list_display = ["user", "offer"]
    search_fields = ["user__username", "offer__event__title"]


@admin.register(VolunteerShift)
class VolunteerShiftAdmin(admin.ModelAdmin):
    list_display = ["title", "event", "starts_at", "slots"]
    search_fields = ["title", "event__title"]


@admin.register(VolunteerSignup)
class VolunteerSignupAdmin(admin.ModelAdmin):
    list_display = ["user", "shift", "status"]
    list_filter = ["status"]
    search_fields = ["user__username", "shift__title"]


@admin.register(ResultCertificate)
class ResultCertificateAdmin(admin.ModelAdmin):
    list_display = ["certificate_number", "user", "event", "issued_on"]
    search_fields = ["certificate_number", "user__username", "event__title"]
