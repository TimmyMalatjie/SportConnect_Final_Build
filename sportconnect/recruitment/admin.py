from django.contrib import admin

from .models import (
    EvaluationCriterion,
    EvaluationForm,
    EvaluationResult,
    RecruitmentApplication,
    RecruitmentPost,
    TrialInvitation,
    TrialSession,
)


@admin.register(RecruitmentPost)
class RecruitmentPostAdmin(admin.ModelAdmin):
    list_display = ["title", "team", "post_kind", "status", "deadline_on"]
    list_filter = ["post_kind", "status"]
    search_fields = ["title", "team__name"]
    prepopulated_fields = {"slug": ("title",)}
    actions = ["open_selected", "close_selected"]

    @admin.action(description="Activate selected posts")
    def open_selected(self, request, queryset):
        queryset.filter(status="draft").update(status="active")

    @admin.action(description="Expire selected posts")
    def close_selected(self, request, queryset):
        queryset.exclude(status__in=["filled", "expired"]).update(status="expired")


@admin.register(RecruitmentApplication)
class RecruitmentApplicationAdmin(admin.ModelAdmin):
    list_display = ["applicant", "post", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["applicant__username", "post__title"]


@admin.register(TrialSession)
class TrialSessionAdmin(admin.ModelAdmin):
    list_display = ["title", "post", "starts_at", "status", "capacity"]
    list_filter = ["status"]


@admin.register(TrialInvitation)
class TrialInvitationAdmin(admin.ModelAdmin):
    list_display = ["application", "trial_session", "status"]
    list_filter = ["status"]


@admin.register(EvaluationForm)
class EvaluationFormAdmin(admin.ModelAdmin):
    list_display = ["name", "post"]


@admin.register(EvaluationCriterion)
class EvaluationCriterionAdmin(admin.ModelAdmin):
    list_display = ["name", "form", "weight", "position"]


@admin.register(EvaluationResult)
class EvaluationResultAdmin(admin.ModelAdmin):
    list_display = ["application", "evaluator", "outcome", "overall_score"]
    list_filter = ["outcome"]
