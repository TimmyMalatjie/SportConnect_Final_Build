from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    EmailVerificationToken,
    PhoneVerificationCode,
    SocialLoginLink,
    TwoFactorDevice,
    User,
)
from .services import grant_role, revoke_role

ROLE_CHOICES = [value for value, _ in User.SignupRole.choices]


def _set_roles(modeladmin, request, queryset, roles, grant):
    for user in queryset:
        for role in roles:
            try:
                if grant:
                    grant_role(user, role, actor=request.user)
                else:
                    revoke_role(user, role, actor=request.user)
            except ValueError:
                continue


@admin.register(User)
class UserAdmin(UserAdmin):
    list_display = ["username", "email", "signup_role", "is_staff"]
    list_filter = ["signup_role", "is_staff", "groups"]
    filter_horizontal = ["groups", "user_permissions"]
    actions = ["grant_coach_role", "grant_athlete_role", "grant_team_manager_role"]
    fieldsets = UserAdmin.fieldsets + (
        ("SportConnect", {"fields": ("signup_role",)}),
    )

    def _role_action(self, request, queryset, role, grant):
        _set_roles(self, request, queryset, [role], grant)

    @admin.action(description="Grant coach role")
    def grant_coach_role(self, request, queryset):
        self._role_action(request, queryset, "coach", True)

    @admin.action(description="Grant athlete role")
    def grant_athlete_role(self, request, queryset):
        self._role_action(request, queryset, "athlete", True)

    @admin.action(description="Grant team manager role")
    def grant_team_manager_role(self, request, queryset):
        self._role_action(request, queryset, "team_manager", True)


@admin.register(EmailVerificationToken)
class EmailVerificationTokenAdmin(admin.ModelAdmin):
    list_display = ["email", "user", "expires_at", "created_at"]
    search_fields = ["email", "user__username"]
    readonly_fields = ["token", "created_at", "updated_at"]


@admin.register(PhoneVerificationCode)
class PhoneVerificationCodeAdmin(admin.ModelAdmin):
    list_display = ["phone", "user", "expires_at", "attempts", "verified_at"]
    search_fields = ["phone", "user__username"]
    readonly_fields = ["code", "created_at", "updated_at"]


@admin.register(TwoFactorDevice)
class TwoFactorDeviceAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "is_confirmed"]
    search_fields = ["name", "user__username"]
    readonly_fields = ["secret", "created_at", "updated_at"]


@admin.register(SocialLoginLink)
class SocialLoginLinkAdmin(admin.ModelAdmin):
    list_display = ["provider", "provider_user_id", "user", "email"]
    list_filter = ["provider"]
    search_fields = ["provider_user_id", "user__username", "email"]
