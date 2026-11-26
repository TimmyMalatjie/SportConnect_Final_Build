from django.contrib import admin

from .models import (
    LiveStream, Reel, StreamChatMessage, StreamCoHost, StreamPoll, StreamPollOption,
    StreamPollVote, Video, VideoCaption, VideoChapter, VideoPlaylist, VideoPlaylistItem,
)


class VideoChapterInline(admin.TabularInline):
    model = VideoChapter
    extra = 0


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ["title", "uploader", "status", "view_count", "published_at"]
    list_filter = ["status"]
    search_fields = ["title", "uploader__username"]
    prepopulated_fields = {"slug": ("title",)}
    inlines = [VideoChapterInline]


@admin.register(VideoCaption)
class VideoCaptionAdmin(admin.ModelAdmin):
    list_display = ["video", "language", "is_default"]


@admin.register(VideoPlaylist)
class VideoPlaylistAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "visibility"]


@admin.register(VideoPlaylistItem)
class VideoPlaylistItemAdmin(admin.ModelAdmin):
    list_display = ["playlist", "video", "position"]


@admin.register(LiveStream)
class LiveStreamAdmin(admin.ModelAdmin):
    list_display = ["title", "host", "status", "viewer_count", "scheduled_at"]
    list_filter = ["status"]
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Reel)
class ReelAdmin(admin.ModelAdmin):
    list_display = ["pk", "uploader", "sport", "view_count", "published_at", "visibility"]
    list_filter = ["visibility"]
    search_fields = ["caption", "uploader__username"]


@admin.register(StreamCoHost)
class StreamCoHostAdmin(admin.ModelAdmin):
    list_display = ["stream", "user", "status"]
    list_filter = ["status"]


@admin.register(StreamChatMessage)
class StreamChatMessageAdmin(admin.ModelAdmin):
    list_display = ["stream", "author", "is_pinned", "created_at"]
    list_filter = ["is_pinned"]


@admin.register(StreamPoll)
class StreamPollAdmin(admin.ModelAdmin):
    list_display = ["stream", "question", "is_active"]


@admin.register(StreamPollOption)
class StreamPollOptionAdmin(admin.ModelAdmin):
    list_display = ["poll", "text", "position"]


@admin.register(StreamPollVote)
class StreamPollVoteAdmin(admin.ModelAdmin):
    list_display = ["poll", "option", "user"]
