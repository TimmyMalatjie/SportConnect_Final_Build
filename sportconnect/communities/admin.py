from django.contrib import admin

from .models import (
    Community,
    CommunityAnnouncement,
    CommunityMembership,
    CommunityResource,
    DiscussionReply,
    DiscussionThread,
)


class CommunityMembershipInline(admin.TabularInline):
    model = CommunityMembership
    extra = 0


class CommunityAnnouncementInline(admin.TabularInline):
    model = CommunityAnnouncement
    extra = 0


class DiscussionThreadInline(admin.TabularInline):
    model = DiscussionThread
    extra = 0


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ["name", "community_type", "join_policy", "member_count"]
    list_filter = ["community_type", "join_policy", "visibility"]
    search_fields = ["name", "owner__username"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [CommunityMembershipInline, CommunityAnnouncementInline, DiscussionThreadInline]


@admin.register(CommunityMembership)
class CommunityMembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "community", "role", "status", "joined_on"]
    list_filter = ["status", "role"]
    search_fields = ["user__username", "community__name"]


@admin.register(CommunityAnnouncement)
class CommunityAnnouncementAdmin(admin.ModelAdmin):
    list_display = ["title", "community", "author", "created_at"]
    search_fields = ["title", "community__name"]


@admin.register(CommunityResource)
class CommunityResourceAdmin(admin.ModelAdmin):
    list_display = ["title", "community", "url"]
    search_fields = ["title", "community__name"]


@admin.register(DiscussionThread)
class DiscussionThreadAdmin(admin.ModelAdmin):
    list_display = ["title", "community", "author", "is_pinned", "is_locked"]
    list_filter = ["is_pinned", "is_locked"]
    search_fields = ["title", "community__name", "author__username"]


@admin.register(DiscussionReply)
class DiscussionReplyAdmin(admin.ModelAdmin):
    list_display = ["thread", "author", "created_at"]
    search_fields = ["author__username", "body"]
