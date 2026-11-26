from django.contrib import admin

from .models import (
    Comment,
    EncouragementMessage,
    Mention,
    Post,
    PostMedia,
    PostRevision,
    Reaction,
)


class PostMediaInline(admin.TabularInline):
    model = PostMedia
    extra = 0


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    fields = ["author", "body", "created_at"]
    readonly_fields = ["created_at"]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["author", "post_type", "status", "visibility", "created_at"]
    list_filter = ["post_type", "status", "visibility"]
    search_fields = ["author__username", "body"]
    readonly_fields = ["created_at", "updated_at", "published_at", "edited_at"]
    inlines = [PostMediaInline]
    actions = ["mark_published_selected", "archive_selected"]

    @admin.action(description="Mark selected posts as published")
    def mark_published_selected(self, request, queryset):
        for post in queryset.exclude(status=Post.Status.PUBLISHED):
            post.mark_published()

    @admin.action(description="Archive selected posts")
    def archive_selected(self, request, queryset):
        queryset.update(status=Post.Status.ARCHIVED)


@admin.register(PostMedia)
class PostMediaAdmin(admin.ModelAdmin):
    list_display = ["post", "media", "position"]
    search_fields = ["post__author__username"]


@admin.register(PostRevision)
class PostRevisionAdmin(admin.ModelAdmin):
    list_display = ["post", "edited_by", "edited_at"]
    search_fields = ["post__author__username", "body"]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["author", "target", "created_at"]
    search_fields = ["author__username", "body"]


@admin.register(Reaction)
class ReactionAdmin(admin.ModelAdmin):
    list_display = ["user", "reaction_type", "target", "created_at"]
    list_filter = ["reaction_type"]
    search_fields = ["user__username"]


@admin.register(Mention)
class MentionAdmin(admin.ModelAdmin):
    list_display = ["author", "mentioned", "target", "created_at"]
    search_fields = ["author__username", "mentioned__username"]


@admin.register(EncouragementMessage)
class EncouragementMessageAdmin(admin.ModelAdmin):
    list_display = ["sender", "recipient", "created_at"]
    search_fields = ["sender__username", "recipient__username", "body"]
