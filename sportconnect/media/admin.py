from django.contrib import admin

from .models import MediaAsset, MediaProcessingJob, MediaRendition


class MediaRenditionInline(admin.TabularInline):
    model = MediaRendition
    extra = 0


class MediaProcessingJobInline(admin.TabularInline):
    model = MediaProcessingJob
    extra = 0


@admin.register(MediaAsset)
class MediaAssetAdmin(admin.ModelAdmin):
    list_display = ["id", "owner", "mime_type", "created_at"]
    list_filter = ["mime_type"]
    search_fields = ["owner__username", "file"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [MediaRenditionInline, MediaProcessingJobInline]


@admin.register(MediaRendition)
class MediaRenditionAdmin(admin.ModelAdmin):
    list_display = ["asset", "variant", "width", "height"]
    list_filter = ["variant"]
    search_fields = ["asset__owner__username"]


@admin.register(MediaProcessingJob)
class MediaProcessingJobAdmin(admin.ModelAdmin):
    list_display = ["asset", "kind", "status", "created_at"]
    list_filter = ["status", "kind"]
    search_fields = ["asset__owner__username"]
    actions = ["mark_ready_selected"]

    @admin.action(description="Mark selected jobs as ready")
    def mark_ready_selected(self, request, queryset):
        for job in queryset:
            job.mark_ready()
