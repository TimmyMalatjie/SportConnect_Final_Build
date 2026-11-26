from django.contrib import admin

from .models import (
    Block,
    Connection,
    ConnectionRequest,
    Follow,
    MentorshipPairing,
    Mute,
    MutedKeyword,
    TrainingCircle,
    TrainingCircleMember,
    TrainingPartnerRequest,
)


class TrainingCircleMemberInline(admin.TabularInline):
    model = TrainingCircleMember
    extra = 0


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ["user", "content_type", "object_id", "created_at"]
    list_filter = ["content_type"]
    search_fields = ["user__username"]


@admin.register(ConnectionRequest)
class ConnectionRequestAdmin(admin.ModelAdmin):
    list_display = ["sender", "recipient", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["sender__username", "recipient__username"]


@admin.register(Connection)
class ConnectionAdmin(admin.ModelAdmin):
    list_display = ["user", "partner", "connected_on"]
    search_fields = ["user__username", "partner__username"]


@admin.register(TrainingCircle)
class TrainingCircleAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "sport", "visibility", "join_policy", "member_count"]
    list_filter = ["visibility", "join_policy"]
    search_fields = ["name", "owner__username"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [TrainingCircleMemberInline]


@admin.register(TrainingCircleMember)
class TrainingCircleMemberAdmin(admin.ModelAdmin):
    list_display = ["user", "circle", "status", "role", "joined_on"]
    list_filter = ["status", "role"]
    search_fields = ["user__username", "circle__name"]


@admin.register(TrainingPartnerRequest)
class TrainingPartnerRequestAdmin(admin.ModelAdmin):
    list_display = ["requester", "recipient", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["requester__username", "recipient__username"]


@admin.register(MentorshipPairing)
class MentorshipPairingAdmin(admin.ModelAdmin):
    list_display = ["mentor", "mentee", "status", "started_on"]
    list_filter = ["status"]
    search_fields = ["mentor__username", "mentee__username"]


@admin.register(Block)
class BlockAdmin(admin.ModelAdmin):
    list_display = ["blocker", "blocked", "created_at"]
    search_fields = ["blocker__username", "blocked__username"]


@admin.register(Mute)
class MuteAdmin(admin.ModelAdmin):
    list_display = ["user", "muted", "created_at"]
    search_fields = ["user__username", "muted__username"]


@admin.register(MutedKeyword)
class MutedKeywordAdmin(admin.ModelAdmin):
    list_display = ["user", "keyword"]
    search_fields = ["user__username", "keyword"]
