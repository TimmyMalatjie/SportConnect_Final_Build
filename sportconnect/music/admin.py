from django.contrib import admin

from .models import MusicAccountLink, MusicChallenge, MusicChallengeEntry, MusicPlaylist, MusicTrackLink


@admin.register(MusicAccountLink)
class MusicAccountLinkAdmin(admin.ModelAdmin):
    list_display = ["user", "platform", "display_name", "is_active", "linked_at"]
    list_filter = ["platform", "is_active"]


@admin.register(MusicPlaylist)
class MusicPlaylistAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "platform", "visibility"]


@admin.register(MusicTrackLink)
class MusicTrackLinkAdmin(admin.ModelAdmin):
    list_display = ["title", "artist", "playlist", "position"]


@admin.register(MusicChallenge)
class MusicChallengeAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "status", "starts_on", "ends_on", "target_count"]
    list_filter = ["status"]
    prepopulated_fields = {"slug": ("title",)}


@admin.register(MusicChallengeEntry)
class MusicChallengeEntryAdmin(admin.ModelAdmin):
    list_display = ["challenge", "user", "submitted_on"]
