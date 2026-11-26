from django.contrib import admin

from .models import ContentImpression, ConversionEvent, DailyMetric, ProfileViewEvent


@admin.register(ProfileViewEvent)
class ProfileViewEventAdmin(admin.ModelAdmin):
    list_display = ["profile", "viewer", "created_at"]


@admin.register(ContentImpression)
class ContentImpressionAdmin(admin.ModelAdmin):
    list_display = ["user", "target", "surface", "created_at"]


@admin.register(ConversionEvent)
class ConversionEventAdmin(admin.ModelAdmin):
    list_display = ["user", "kind", "value_amount", "currency_code", "created_at"]
    list_filter = ["kind"]


@admin.register(DailyMetric)
class DailyMetricAdmin(admin.ModelAdmin):
    list_display = ["metric_name", "metric_date", "value"]
    list_filter = ["metric_name"]
