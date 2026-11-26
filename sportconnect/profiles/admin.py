from django.contrib import admin

from .models import (
    Achievement,
    AthleteProfile,
    ProfessionalProfile,
    Profile,
    Qualification,
    Specialization,
)


class QualificationInline(admin.TabularInline):
    model = Qualification
    extra = 0


class SpecializationInline(admin.TabularInline):
    model = Specialization
    extra = 0


class AchievementInline(admin.TabularInline):
    model = Achievement
    extra = 0


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "location", "created_at"]
    search_fields = ["user__username", "user__email"]
    prepopulated_fields = {"slug": ("user",)}
    inlines = [QualificationInline, SpecializationInline, AchievementInline]


@admin.register(AthleteProfile)
class AthleteProfileAdmin(admin.ModelAdmin):
    list_display = ["profile", "height_cm", "weight_kg"]
    search_fields = ["profile__user__username"]


@admin.register(ProfessionalProfile)
class ProfessionalProfileAdmin(admin.ModelAdmin):
    list_display = ["profile"]
    search_fields = ["profile__user__username"]


@admin.register(Qualification)
class QualificationAdmin(admin.ModelAdmin):
    list_display = ["name", "profile", "issuer", "year_obtained"]
    search_fields = ["name", "profile__user__username"]
    list_select_related = ["profile"]


@admin.register(Specialization)
class SpecializationAdmin(admin.ModelAdmin):
    list_display = ["name", "profile"]
    search_fields = ["name", "profile__user__username"]
    list_select_related = ["profile"]


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ["title", "profile", "achieved_on"]
    search_fields = ["title", "profile__user__username"]
