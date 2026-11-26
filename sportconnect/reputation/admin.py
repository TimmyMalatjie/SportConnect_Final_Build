from django.contrib import admin

from .models import Endorsement, ReputationScore, Review, ReviewResponse, Testimonial


@admin.register(Endorsement)
class EndorsementAdmin(admin.ModelAdmin):
    list_display = ["endorser", "endorsee", "skill", "created_at"]
    list_filter = ["skill"]
    search_fields = ["endorser__username", "endorsee__username"]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["reviewer", "reviewee", "rating", "is_published", "created_at"]
    list_filter = ["rating", "is_published"]


@admin.register(ReviewResponse)
class ReviewResponseAdmin(admin.ModelAdmin):
    list_display = ["review", "author", "created_at"]


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ["author", "subject", "is_public", "created_at"]
    list_filter = ["is_public"]


@admin.register(ReputationScore)
class ReputationScoreAdmin(admin.ModelAdmin):
    list_display = ["user", "score", "review_count", "endorsement_count", "last_calculated_at"]
