"""
Media selectors module.

Read queries for MediaAsset, MediaRendition, and MediaProcessingJob models.
"""

from typing import List, Optional

from django.conf import settings
from django.db.models import QuerySet, Count, Q

from accounts.models import User
from media.models import MediaAsset, MediaRendition, MediaProcessingJob


# MediaAsset queries
def get_media_asset(pk: int) -> Optional[MediaAsset]:
    """
    Get a single media asset by primary key.
    
    Args:
        pk: The primary key of the asset
    
    Returns:
        MediaAsset instance or None if not found
    """
    try:
        return MediaAsset.objects.get(pk=pk)
    except MediaAsset.DoesNotExist:
        return None


def list_media_assets_for_user(user: User) -> QuerySet:
    """
    List all media assets owned by a user.
    
    Args:
        user: The owner of the assets
    
    Returns:
        QuerySet of MediaAsset instances
    """
    return MediaAsset.objects.filter(owner=user).order_by("-created_at")


def list_all_media_assets() -> QuerySet:
    """
    List all media assets ordered by creation date.
    
    Returns:
        QuerySet of MediaAsset instances
    """
    return MediaAsset.objects.all().order_by("-created_at")


def count_media_assets_for_user(user: User) -> int:
    """
    Count media assets owned by a user.
    
    Args:
        user: The owner
    
    Returns:
        Count of assets
    """
    return MediaAsset.objects.filter(owner=user).count()


def list_media_assets_with_rendition_count() -> QuerySet:
    """
    List all media assets with count of renditions.
    
    Returns:
        QuerySet of MediaAsset instances annotated with rendition_count
    """
    return MediaAsset.objects.annotate(
        rendition_count=Count("renditions", distinct=True)
    ).order_by("-created_at")


def search_media_assets_by_alt_text(query: str) -> QuerySet:
    """
    Search media assets by alt text.
    
    Args:
        query: Search query string
    
    Returns:
        QuerySet of matching MediaAsset instances
    """
    return MediaAsset.objects.filter(
        alt_text__icontains=query
    ).order_by("-created_at")


def list_media_assets_by_mime_type(mime_type: str) -> QuerySet:
    """
    List media assets filtered by MIME type.
    
    Args:
        mime_type: The MIME type to filter by (e.g., 'image/jpeg')
    
    Returns:
        QuerySet of MediaAsset instances
    """
    return MediaAsset.objects.filter(
        mime_type__icontains=mime_type
    ).order_by("-created_at")


def list_image_assets() -> QuerySet:
    """
    List all image assets.
    
    Returns:
        QuerySet of image MediaAsset instances
    """
    return MediaAsset.objects.filter(
        mime_type__startswith="image/"
    ).order_by("-created_at")


def list_video_assets() -> QuerySet:
    """
    List all video assets.
    
    Returns:
        QuerySet of video MediaAsset instances
    """
    return MediaAsset.objects.filter(
        mime_type__startswith="video/"
    ).order_by("-created_at")


# MediaRendition queries
def get_media_rendition(pk: int) -> Optional[MediaRendition]:
    """
    Get a single media rendition by primary key.
    
    Args:
        pk: The primary key of the rendition
    
    Returns:
        MediaRendition instance or None if not found
    """
    try:
        return MediaRendition.objects.get(pk=pk)
    except MediaRendition.DoesNotExist:
        return None


def get_rendition_for_asset(asset: MediaAsset, variant: str) -> Optional[MediaRendition]:
    """
    Get a specific rendition variant for an asset.
    
    Args:
        asset: The media asset
        variant: The rendition variant (e.g., 'thumbnail', 'medium', 'large')
    
    Returns:
        MediaRendition instance or None if not found
    """
    try:
        return MediaRendition.objects.get(asset=asset, variant=variant)
    except MediaRendition.DoesNotExist:
        return None


def list_renditions_for_asset(asset: MediaAsset) -> QuerySet:
    """
    List all renditions for a media asset.
    
    Args:
        asset: The media asset
    
    Returns:
        QuerySet of MediaRendition instances
    """
    return MediaRendition.objects.filter(asset=asset).order_by("variant")


def list_all_renditions() -> QuerySet:
    """
    List all media renditions.
    
    Returns:
        QuerySet of MediaRendition instances
    """
    return MediaRendition.objects.all().order_by("-created_at")


def count_renditions_for_asset(asset: MediaAsset) -> int:
    """
    Count renditions for a media asset.
    
    Args:
        asset: The media asset
    
    Returns:
        Count of renditions
    """
    return MediaRendition.objects.filter(asset=asset).count()


def list_renditions_by_variant(variant: str) -> QuerySet:
    """
    List all renditions with a specific variant name.
    
    Args:
        variant: The variant name
    
    Returns:
        QuerySet of MediaRendition instances
    """
    return MediaRendition.objects.filter(variant=variant).order_by("-created_at")


# MediaProcessingJob queries
def get_media_processing_job(pk: int) -> Optional[MediaProcessingJob]:
    """
    Get a single media processing job by primary key.
    
    Args:
        pk: The primary key of the job
    
    Returns:
        MediaProcessingJob instance or None if not found
    """
    try:
        return MediaProcessingJob.objects.get(pk=pk)
    except MediaProcessingJob.DoesNotExist:
        return None


def list_processing_jobs_for_asset(asset: MediaAsset) -> QuerySet:
    """
    List all processing jobs for a media asset.
    
    Args:
        asset: The media asset
    
    Returns:
        QuerySet of MediaProcessingJob instances
    """
    return MediaProcessingJob.objects.filter(asset=asset).order_by("-created_at")


def list_all_processing_jobs() -> QuerySet:
    """
    List all media processing jobs.
    
    Returns:
        QuerySet of MediaProcessingJob instances
    """
    return MediaProcessingJob.objects.all().order_by("-created_at")


def list_pending_processing_jobs() -> QuerySet:
    """
    List all processing jobs that are pending or processing.
    
    Returns:
        QuerySet of pending MediaProcessingJob instances
    """
    return MediaProcessingJob.objects.filter(
        status__in=["uploaded", "processing"]
    ).order_by("created_at")


def list_failed_processing_jobs() -> QuerySet:
    """
    List all failed processing jobs.
    
    Returns:
        QuerySet of failed MediaProcessingJob instances
    """
    return MediaProcessingJob.objects.filter(
        status="failed"
    ).order_by("-created_at")


def list_ready_processing_jobs() -> QuerySet:
    """
    List all processing jobs that are ready.
    
    Returns:
        QuerySet of ready MediaProcessingJob instances
    """
    return MediaProcessingJob.objects.filter(
        status="ready"
    ).order_by("-created_at")


def count_pending_processing_jobs() -> int:
    """
    Count processing jobs that are pending or processing.
    
    Returns:
        Count of pending jobs
    """
    return MediaProcessingJob.objects.filter(
        status__in=["uploaded", "processing"]
    ).count()


def count_failed_processing_jobs() -> int:
    """
    Count failed processing jobs.
    
    Returns:
        Count of failed jobs
    """
    return MediaProcessingJob.objects.filter(status="failed").count()


def list_processing_jobs_by_kind(kind: str) -> QuerySet:
    """
    List processing jobs filtered by job kind.
    
    Args:
        kind: The job kind (e.g., 'thumbnail', 'transcode')
    
    Returns:
        QuerySet of MediaProcessingJob instances
    """
    return MediaProcessingJob.objects.filter(kind=kind).order_by("-created_at")


def list_processing_jobs_for_user(user: User) -> QuerySet:
    """
    List all processing jobs for assets owned by a user.
    
    Args:
        user: The asset owner
    
    Returns:
        QuerySet of MediaProcessingJob instances
    """
    return MediaProcessingJob.objects.filter(
        asset__owner=user
    ).order_by("-created_at")


def storage_usage_summary() -> dict:
    """Aggregate MediaAsset storage usage by owner and file type."""
    total_assets = 0
    total_bytes = 0
    by_owner = {}
    by_type = {"image": 0, "video": 0, "audio": 0, "file": 0}

    for asset in MediaAsset.objects.select_related("owner").only(
        "owner_id", "owner__username", "file", "mime_type"
    ):
        size = asset.file_size
        total_assets += 1
        total_bytes += size
        if asset.is_image:
            by_type["image"] += 1
        elif asset.is_video:
            by_type["video"] += 1
        elif asset.is_audio:
            by_type["audio"] += 1
        else:
            by_type["file"] += 1
        row = by_owner.setdefault(
            asset.owner_id,
            {"username": asset.owner.username, "count": 0, "bytes": 0},
        )
        row["count"] += 1
        row["bytes"] += size

    owners = sorted(by_owner.values(), key=lambda r: r["bytes"], reverse=True)
    return {
        "total_assets": total_assets,
        "total_bytes": total_bytes,
        "by_type": by_type,
        "by_owner": owners,
    }
