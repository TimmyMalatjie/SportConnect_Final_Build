from django.contrib import admin

from .models import ReleaseNote, ReleaseNoteView


class ReleaseNoteViewInline(admin.TabularInline):
    model = ReleaseNoteView
    extra = 0
    readonly_fields = ["user", "viewed_at"]


@admin.register(ReleaseNote)
class ReleaseNoteAdmin(admin.ModelAdmin):
    list_display = ["title", "version", "audience", "status", "published_at", "author"]
    list_filter = ["status", "audience"]
    search_fields = ["title", "summary"]
    readonly_fields = ["slug", "created_at", "updated_at"]
    prepopulated_fields = {}
    inlines = [ReleaseNoteViewInline]
    actions = ["publish_selected", "archive_selected"]

    @admin.action(description="Publish selected notes")
    def publish_selected(self, request, queryset):
        from .services import publish_releasenote

        for note in queryset.exclude(status=ReleaseNote.Status.PUBLISHED):
            publish_releasenote(note, author=request.user)

    @admin.action(description="Archive selected notes")
    def archive_selected(self, request, queryset):
        from .services import archive_releasenote

        for note in queryset.exclude(status=ReleaseNote.Status.ARCHIVED):
            archive_releasenote(note)


@admin.register(ReleaseNoteView)
class ReleaseNoteViewAdmin(admin.ModelAdmin):
    list_display = ["user", "note", "viewed_at"]
    search_fields = ["user__username", "note__title"]
