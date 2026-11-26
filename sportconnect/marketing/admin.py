from django.contrib import admin

from .models import AdPlacement, Referral, RevenueShare, Sponsor, Sponsorship


class SponsorshipInline(admin.TabularInline):
    model = Sponsorship
    extra = 0


@admin.register(Sponsor)
class SponsorAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "contact_email", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "contact_email")
    inlines = [SponsorshipInline]


@admin.register(Sponsorship)
class SponsorshipAdmin(admin.ModelAdmin):
    list_display = ("sponsor", "title", "amount", "currency_code", "status", "starts_on", "ends_on")
    list_filter = ("status",)
    search_fields = ("title", "sponsor__name")


@admin.register(AdPlacement)
class AdPlacementAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "slot", "sponsor", "status", "impression_count", "click_count")
    list_filter = ("kind", "slot", "status", "is_active")
    search_fields = ("title", "sponsor__name", "target_url")


@admin.register(RevenueShare)
class RevenueShareAdmin(admin.ModelAdmin):
    list_display = ("owner", "period_start", "period_end", "amount", "currency_code", "status")
    list_filter = ("status",)
    search_fields = ("owner__username",)


@admin.register(Referral)
class ReferralAdmin(admin.ModelAdmin):
    list_display = ("referrer", "referee", "referral_code", "status", "reward_amount")
    list_filter = ("status",)
    search_fields = ("referrer__username", "referee__username", "referral_code")
