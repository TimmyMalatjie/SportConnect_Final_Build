from django.contrib import admin

from .models import FeedPreference, Recommendation, SavedSearch, SearchQueryLog


@admin.register(SavedSearch)
class SavedSearchAdmin(admin.ModelAdmin):
    list_display = ["user", "name", "alert_enabled", "created_at"]
    list_filter = ["alert_enabled"]


@admin.register(SearchQueryLog)
class SearchQueryLogAdmin(admin.ModelAdmin):
    list_display = ["query", "user", "result_count", "created_at"]
    search_fields = ["query"]


@admin.register(FeedPreference)
class FeedPreferenceAdmin(admin.ModelAdmin):
    list_display = ["user", "interests_weight", "following_weight", "recency_weight"]


@admin.register(Recommendation)
class RecommendationAdmin(admin.ModelAdmin):
    list_display = ["user", "kind", "score", "created_at"]
    list_filter = ["kind"]
