from django.contrib import admin

from .models import (
    City,
    Province,
    Route,
    SafetyRating,
    Suburb,
    Venue,
    VenueCheckIn,
    WeatherSnapshot,
)


class CityInline(admin.TabularInline):
    model = City
    extra = 0


class SuburbInline(admin.TabularInline):
    model = Suburb
    extra = 0


@admin.register(Province)
class ProvinceAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    search_fields = ["name"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [CityInline]


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ["name", "province"]
    list_filter = ["province"]
    search_fields = ["name", "province__name"]
    inlines = [SuburbInline]


@admin.register(Suburb)
class SuburbAdmin(admin.ModelAdmin):
    list_display = ["name", "city"]
    list_filter = ["city__province"]
    search_fields = ["name", "city__name"]


class VenueCheckInInline(admin.TabularInline):
    model = VenueCheckIn
    extra = 0
    readonly_fields = ["created_at"]


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ["name", "venue_type", "suburb", "city"]
    list_filter = ["suburb__city__province"]
    search_fields = ["name", "suburb__name"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [VenueCheckInInline]

    @admin.display(description="City")
    def city(self, obj):
        return obj.suburb.city


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "distance_km"]
    search_fields = ["name", "owner__username"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(SafetyRating)
class SafetyRatingAdmin(admin.ModelAdmin):
    list_display = ["target", "user", "rating", "created_at"]
    list_filter = ["rating", "content_type"]
    search_fields = ["user__username", "comment"]


@admin.register(WeatherSnapshot)
class WeatherSnapshotAdmin(admin.ModelAdmin):
    list_display = ["venue", "temperature_c", "condition", "recorded_at"]
    list_filter = ["condition"]
    search_fields = ["venue__name", "condition"]
