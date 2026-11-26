from django.contrib import admin

from .models import AvailabilityException, AvailabilityRule, Booking, Service, ServicePackage


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "duration_minutes"]
    search_fields = ["name", "owner__username"]
    list_select_related = ["owner"]


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ["owner", "service", "starts_at", "status", "session_mode"]
    list_filter = ["status", "session_mode"]
    search_fields = ["owner__username", "service__name"]
    list_select_related = ["owner", "service"]


@admin.register(ServicePackage)
class ServicePackageAdmin(admin.ModelAdmin):
    list_display = ["name", "service", "session_count", "price_amount", "currency_code", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name", "service__name"]


@admin.register(AvailabilityRule)
class AvailabilityRuleAdmin(admin.ModelAdmin):
    list_display = ["owner", "weekday", "start_time", "end_time"]
    search_fields = ["owner__username"]


@admin.register(AvailabilityException)
class AvailabilityExceptionAdmin(admin.ModelAdmin):
    list_display = ["owner", "kind", "starts_at", "ends_at", "reason"]
    list_filter = ["kind"]
    search_fields = ["owner__username"]
