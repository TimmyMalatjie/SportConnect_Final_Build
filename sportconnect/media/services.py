import logging
import uuid
from io import BytesIO
from pathlib import Path

from django.core.files.base import ContentFile
from django.utils import timezone

from .models import MediaAsset, MediaProcessingJob, MediaRendition

logger = logging.getLogger("sportconnect.media")

THUMBNAIL_MAX_EDGE = 512
THUMBNAIL_VARIANT = "thumbnail"


def _image_size(path):
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as image:
            return image.size
    except Exception:
        logger.warning("could not read image dimensions for %s", path)
        return None


def _create_thumbnail(asset):
    from PIL import Image

    with Image.open(asset.file.path) as image:
        image.thumbnail((THUMBNAIL_MAX_EDGE, THUMBNAIL_MAX_EDGE))
        buffer = BytesIO()
        fmt = "PNG" if image.mode in ("RGBA", "LA", "P") else "JPEG"
        image.save(buffer, format=fmt)
        ext = "png" if fmt == "PNG" else "jpg"
    rendition, _ = MediaRendition.objects.get_or_create(
        asset=asset,
        variant=THUMBNAIL_VARIANT,
        defaults={"width": image.width, "height": image.height},
    )
    rendition.file.save(
        f"{asset.pk}_{THUMBNAIL_VARIANT}.{ext}",
        ContentFile(buffer.getvalue()),
        save=True,
    )
    return rendition


def _ffmpeg_binary(name):
    import shutil

    return shutil.which(name)


def _probe_video_duration(path):
    """Return video duration in seconds using ffprobe, or None."""
    import json
    import subprocess

    ffprobe = _ffmpeg_binary("ffprobe")
    if not ffprobe:
        return None
    result = subprocess.run(
        [
            ffprobe, "-v", "error", "-show_entries", "format=duration",
            "-of", "json", path,
        ],
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode != 0:
        return None
    try:
        return float(json.loads(result.stdout)["format"]["duration"])
    except (KeyError, ValueError, TypeError):
        return None


def _extract_video_thumbnail(asset):
    """Grab a frame near the start of the video as the thumbnail rendition."""
    import os
    import subprocess
    from django.core.files.base import ContentFile

    ffmpeg = _ffmpeg_binary("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is not installed; cannot process video assets.")
    out_path = f"{asset.file.path}.thumb.jpg"
    result = subprocess.run(
        [
            ffmpeg, "-y", "-ss", "1", "-i", asset.file.path,
            "-frames:v", "1", "-q:v", "3", out_path,
        ],
        capture_output=True, text=True, timeout=120,
    )
    if result.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError(f"ffmpeg thumbnail extraction failed: {result.stderr[-500:]}")
    with open(out_path, "rb") as fh:
        data = fh.read()
    os.remove(out_path)
    rendition, _ = MediaRendition.objects.get_or_create(
        asset=asset, variant=THUMBNAIL_VARIANT, defaults={"width": 0, "height": 0}
    )
    rendition.file.save(
        f"{asset.pk}_{THUMBNAIL_VARIANT}.jpg", ContentFile(data), save=True
    )
    return rendition


def _process_video_asset(asset, job):
    """Probe duration and generate a thumbnail for a video asset."""
    duration = _probe_video_duration(asset.file.path)
    if duration is not None:
        asset.duration_seconds = int(round(duration))
        asset.save(update_fields=["duration_seconds", "updated_at"])
    if not asset.renditions.filter(variant=THUMBNAIL_VARIANT).exists():
        _extract_video_thumbnail(asset)


def _trim_video_asset(asset, job):
    """Trim a video asset in place using ffmpeg (-ss/-to, stream copy)."""
    import os
    import subprocess
    import tempfile

    ffmpeg = _ffmpeg_binary("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is not installed; cannot trim video assets.")
    params = job.params or {}
    start = float(params.get("start", 0) or 0)
    end = params.get("end")
    duration = _probe_video_duration(asset.file.path)
    if duration is None:
        raise RuntimeError("could not probe video duration for trimming.")
    end = float(end) if end not in (None, "") else duration
    if end <= start or start < 0 or end > duration + 1:
        raise RuntimeError(
            f"invalid trim range {start}-{end} for {duration:.1f}s video."
        )

    suffix = os.path.splitext(asset.file.name)[1] or ".mp4"
    fd, tmp_path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    try:
        cmd = [
            ffmpeg, "-y", "-ss", str(start), "-to", str(end),
            "-i", asset.file.path,
            "-c", "copy", "-avoid_negative_ts", "make_zero", tmp_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0 or not os.path.exists(tmp_path) or os.path.getsize(tmp_path) == 0:
            raise RuntimeError(f"ffmpeg trim failed: {result.stderr[-500:]}")
        with open(tmp_path, "rb") as fh:
            data = fh.read()
        asset.file.save(asset.file.name, ContentFile(data), save=True)
        asset.duration_seconds = int(round(end - start))
        asset.save(update_fields=["duration_seconds", "updated_at"])
        _process_video_asset(asset, job)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


HLS_LADDER = {
    "hls_360": {"height": 360, "video_bitrate": 800, "audio_bitrate": "96k"},
    "hls_720": {"height": 720, "video_bitrate": 2800, "audio_bitrate": "128k"},
}


def _transcode_hls(asset, job):
    """Transcode a video asset to an HLS ladder (360p/720p) with ffmpeg.

    Each variant's ``index.m3u8`` is stored as a MediaRendition; segments
    live alongside it under ``<media>/hls/<asset>/<variant>/`` and are
    referenced relatively so the playlist URL resolves them.
    """
    import os
    import subprocess

    from django.conf import settings

    ffmpeg = _ffmpeg_binary("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is not installed; cannot transcode HLS.")
    src = asset.file.path
    if not os.path.exists(src):
        raise RuntimeError("source asset file is missing.")
    duration = _probe_video_duration(src)
    out_root = os.path.join(
        getattr(settings, "MEDIA_ROOT", "media"), "hls", str(asset.pk)
    )
    os.makedirs(out_root, exist_ok=True)
    for variant, cfg in HLS_LADDER.items():
        variant_dir = os.path.join(out_root, variant)
        os.makedirs(variant_dir, exist_ok=True)
        playlist = os.path.join(variant_dir, "index.m3u8")
        cmd = [
            ffmpeg, "-y", "-i", src,
            "-vf", f"scale=-2:{cfg['height']}",
            "-c:v", "libx264", "-preset", "veryfast",
            "-b:v", f"{cfg['video_bitrate']}k",
            "-maxrate", f"{cfg['video_bitrate']}k",
            "-bufsize", f"{cfg['video_bitrate'] * 2}k",
            "-c:a", "aac", "-b:a", cfg["audio_bitrate"],
            "-hls_time", "6", "-hls_playlist_type", "vod",
            "-hls_segment_filename", os.path.join(variant_dir, "seg_%05d.ts"),
            playlist,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        if result.returncode != 0 or not os.path.exists(playlist):
            raise RuntimeError(f"ffmpeg HLS transcode failed: {result.stderr[-500:]}")
        rendition, _ = MediaRendition.objects.get_or_create(
            asset=asset, variant=variant
        )
        # Store the playlist by relative path under MEDIA_ROOT.
        rel = os.path.relpath(playlist, getattr(settings, "MEDIA_ROOT", "media"))
        rendition.file.name = rel.replace(os.sep, "/")
        rendition.height = cfg["height"]
        rendition.save(update_fields=["file", "height", "updated_at"])
    return asset


def queue_hls_transcode(asset):
    """Queue an HLS transcode job for a video asset."""
    return MediaProcessingJob.objects.create(asset=asset, kind="hls")


def queue_video_trim(asset, start, end=None):
    """Queue a video_trim job for an asset. Returns the job."""
    params = {"start": float(start)}
    if end is not None and end != "":
        params["end"] = float(end)
    return MediaProcessingJob.objects.create(
        asset=asset, kind="video_trim", params=params
    )


def process_media_job(job):
    """Run a single MediaProcessingJob to completion."""
    job.status = MediaProcessingJob.Status.PROCESSING
    job.save(update_fields=["status", "updated_at"])
    asset = job.asset
    is_video = (asset.mime_type or "").startswith("video/") or (
        asset.file and asset.file.name.lower().endswith((".mp4", ".mov", ".webm", ".mkv", ".avi"))
    )
    try:
        if job.kind == "video_trim":
            _trim_video_asset(asset, job)
        elif job.kind == "hls":
            _transcode_hls(asset, job)
        elif is_video or job.kind in ("video", "transcode"):
            _process_video_asset(asset, job)
        else:
            size = _image_size(asset.file.path)
            if size:
                asset.width, asset.height = size
                asset.save(update_fields=["width", "height", "updated_at"])
            if job.kind == THUMBNAIL_VARIANT and size:
                _create_thumbnail(asset)
        job.mark_ready()
    except Exception as exc:
        job.status = MediaProcessingJob.Status.FAILED
        job.error_message = str(exc)
        job.save(update_fields=["status", "error_message", "updated_at"])
        logger.exception("media processing job %s failed", job.pk)
    return job


def process_pending_media_jobs(limit=100):
    """Process queued media jobs oldest first."""
    jobs = MediaProcessingJob.objects.filter(
        status=MediaProcessingJob.Status.UPLOADED
    ).select_related("asset")[:limit]
    return [process_media_job(job) for job in jobs]


def create_media_asset(owner, file, alt_text="", kind=""):
    """Store an upload as a MediaAsset and queue its processing job."""
    asset = MediaAsset.objects.create(
        owner=owner, file=file, alt_text=alt_text
    )
    MediaProcessingJob.objects.create(asset=asset, kind=kind or "thumbnail")
    return asset


def get_asset_or_none(asset_id):
    return MediaAsset.objects.filter(pk=asset_id).first()


def list_assets_for_owner(owner, limit=60):
    return MediaAsset.objects.filter(owner=owner)[:limit]


def asset_is_image(asset):
    return bool(asset.mime_type and asset.mime_type.startswith("image/")) or (
        asset.file and asset.file.name.lower().endswith(
            (".png", ".jpg", ".jpeg", ".gif", ".webp")
        )
    )


def get_thumbnail_rendition(asset):
    return asset.renditions.filter(variant=THUMBNAIL_VARIANT).first()


def get_renditions_for_asset(asset):
    return asset.renditions.all()


def mark_asset_ready(asset):
    for job in asset.processing_jobs.filter(
        status__in=[
            MediaProcessingJob.Status.UPLOADED,
            MediaProcessingJob.Status.PROCESSING,
        ]
    ):
        job.mark_ready()
    return asset


def mark_asset_failed(asset, message=""):
    asset.processing_jobs.filter(
        status__in=[
            MediaProcessingJob.Status.UPLOADED,
            MediaProcessingJob.Status.PROCESSING,
        ]
    ).update(error_message=message)
    return asset


def delete_asset(asset):
    asset.file.delete(save=False)
    asset.delete()
    return True


def get_asset_dimensions(asset):
    return asset.width, asset.height


def count_pending_jobs():
    return MediaProcessingJob.objects.filter(
        status=MediaProcessingJob.Status.UPLOADED
    ).count()


def retry_failed_jobs(limit=50):
    jobs = MediaProcessingJob.objects.filter(
        status=MediaProcessingJob.Status.FAILED
    )[:limit]
    for job in jobs:
        job.status = MediaProcessingJob.Status.UPLOADED
        job.error_message = ""
        job.save(update_fields=["status", "error_message", "updated_at"])
    return len(jobs)


def get_job_status(job):
    return job.status


def list_jobs_for_asset(asset):
    return asset.processing_jobs.all()


def get_rendition_file(rendition):
    return rendition.file


def get_asset_file(asset):
    return asset.file


def get_asset_owner(asset):
    return asset.owner


def get_asset_alt_text(asset):
    return asset.alt_text


def set_asset_alt_text(asset, alt_text):
    asset.alt_text = alt_text
    asset.save(update_fields=["alt_text", "updated_at"])
    return asset


def get_assets_by_ids(asset_ids):
    return MediaAsset.objects.filter(pk__in=asset_ids)


def get_public_assets(limit=24):
    return MediaAsset.objects.all()[:limit]


def get_asset_processing_progress(asset):
    total = asset.processing_jobs.count()
    ready = asset.processing_jobs.filter(
        status=MediaProcessingJob.Status.READY
    ).count()
    return ready, total


def get_thumbnail_url(asset):
    rendition = get_thumbnail_rendition(asset)
    if rendition:
        return rendition.file.url
    return asset.file.url if asset.file else ""


def get_asset_download_name(asset):
    return asset.file.name.rsplit("/", 1)[-1] if asset.file else ""


def queue_asset_processing(asset, kind="thumbnail"):
    return MediaProcessingJob.objects.create(asset=asset, kind=kind)


def get_latest_job_for_asset(asset):
    return asset.processing_jobs.order_by("-created_at").first()


def is_job_terminal(job):
    return job.status in (
        MediaProcessingJob.Status.READY,
        MediaProcessingJob.Status.FAILED,
    )


def get_assets_for_post(post):
    """Return MediaAssets attached to a Post through PostMedia."""
    from posts.models import PostMedia

    return MediaAsset.objects.filter(
        pk__in=PostMedia.objects.filter(post=post).values_list(
            "media_id", flat=True
        )
    )


def _referenced_media_asset_ids():
    """Collect MediaAsset PKs referenced by any FK across installed apps."""
    from django.apps import apps

    referenced = set()
    for model in apps.get_models():
        if model._meta.app_label == "media" and model.__name__ == "MediaAsset":
            continue
        for field in model._meta.get_fields():
            if not getattr(field, "is_relation", False):
                continue
            related = getattr(field, "related_model", None)
            if related is None or related.__name__ != "MediaAsset":
                continue
            if not getattr(field, "many_to_one", False) and not getattr(
                field, "one_to_one", False
            ):
                continue
            attname = getattr(field, "attname", None) or getattr(
                field, "name", None
            )
            if not attname:
                continue
            try:
                referenced.update(
                    model.objects.exclude(**{attname + "__isnull": True})
                    .values_list(attname, flat=True)
                    .distinct()
                )
            except Exception:  # noqa: BLE001 - skip models that can't be queried
                logger.warning(
                    "could not scan %s.%s for media references",
                    model._meta.app_label,
                    model.__name__,
                )
    return referenced


def cleanup_stale_media(hours=24, days=30, dry_run=False):
    """
    Fail stale MediaProcessingJob rows and delete orphaned MediaAssets.

    Jobs stuck in UPLOADED/PROCESSING longer than ``hours`` are marked failed.
    MediaAssets older than ``days`` with no inbound FK references (posts,
    profiles, messages, renditions, processing jobs, etc.) are deleted.

    Returns:
        dict with ``jobs_failed`` and ``assets_deleted`` counts (or the
        counts that would change when ``dry_run`` is True).
    """
    from datetime import timedelta

    from django.utils import timezone

    now = timezone.now()
    stale_jobs = MediaProcessingJob.objects.filter(
        status__in=[
            MediaProcessingJob.Status.UPLOADED,
            MediaProcessingJob.Status.PROCESSING,
        ],
        created_at__lte=now - timedelta(hours=hours),
    )
    referenced = _referenced_media_asset_ids()
    referenced.update(
        MediaRendition.objects.values_list("asset_id", flat=True)
    )
    referenced.update(
        MediaProcessingJob.objects.values_list("asset_id", flat=True)
    )
    orphan_assets = MediaAsset.objects.filter(
        created_at__lte=now - timedelta(days=days)
    ).exclude(pk__in=referenced)

    result = {
        "jobs_failed": stale_jobs.count(),
        "assets_deleted": orphan_assets.count(),
    }
    if dry_run:
        return result
    for job in stale_jobs.iterator():
        job.mark_failed("Timed out")
    for asset in orphan_assets.iterator():
        asset.file.delete(save=False)
        asset.delete()
    logger.info(
        "media cleanup: %s jobs failed, %s orphan assets deleted",
        result["jobs_failed"],
        result["assets_deleted"],
    )
    return result


# ---------------------------------------------------------------------------
# Direct-to-S3 presigned uploads
# ---------------------------------------------------------------------------

PRESIGN_MAX_BYTES = 5 * 1024 ** 3  # S3 single-POST limit
PRESIGN_EXPIRES_SECONDS = 3600


def s3_direct_upload_enabled():
    """True when the default storage backend is S3-compatible."""
    from django.conf import settings
    from django.core.files.storage import default_storage

    if not getattr(settings, "AWS_STORAGE_BUCKET_NAME", ""):
        return False
    return "storages.backends.s3" in default_storage.__class__.__module__


def _s3_client():
    import boto3
    from django.conf import settings

    kwargs = {"region_name": getattr(settings, "AWS_S3_REGION_NAME", "") or None}
    endpoint = getattr(settings, "AWS_S3_ENDPOINT_URL", "")
    if endpoint:
        kwargs["endpoint_url"] = endpoint
    return boto3.client("s3", **kwargs)


def _presign_target_name(filename):
    ext = Path(filename or "file").suffix.lower() or ".bin"
    return (
        f"media/mediaasset/{timezone.now():%Y/%m}/"
        f"{uuid.uuid4().hex}{ext}"
    )


def _storage_object_key(name):
    """Object key as django-storages sees it (location prefix applied)."""
    from django.core.files.storage import default_storage

    location = getattr(default_storage, "location", "") or ""
    name = (name or "").lstrip("/")
    return f"{location.strip('/')}/{name}" if location.strip("/") else name


def create_presigned_upload(owner, filename, content_type="", size_bytes=None, alt_text=""):
    """Create a MediaAsset placeholder and return a presigned S3 POST.

    Returns ``{"asset_id", "upload_url", "fields"}`` for the client to POST
    the file directly to object storage, then call
    :func:`confirm_presigned_upload`.
    """
    from django.core.exceptions import ValidationError

    if not s3_direct_upload_enabled():
        raise ValidationError("Direct S3 upload is not configured.")
    if size_bytes is not None and size_bytes > PRESIGN_MAX_BYTES:
        raise ValidationError("File exceeds the maximum upload size.")
    name = _presign_target_name(filename)
    asset = MediaAsset.objects.create(
        owner=owner, alt_text=alt_text or "", file=name
    )

    key = _storage_object_key(name)
    fields = {"key": key}
    conditions = [["content-length-range", 1, PRESIGN_MAX_BYTES]]
    if content_type:
        fields["Content-Type"] = content_type
        conditions.append(["eq", "$Content-Type", content_type])
    from django.conf import settings

    post = _s3_client().generate_presigned_post(
        Bucket=settings.AWS_STORAGE_BUCKET_NAME,
        Key=key,
        Fields=fields,
        Conditions=conditions,
        Expires=PRESIGN_EXPIRES_SECONDS,
    )
    return {
        "asset_id": asset.pk,
        "upload_url": post["url"],
        "fields": post["fields"],
        "key": name,
    }


def _job_kind_for_asset(asset):
    if (asset.mime_type or "").startswith("video/") or (
        asset.file and asset.file.name.lower().endswith(
            (".mp4", ".mov", ".webm", ".mkv", ".avi")
        )
    ):
        return "video"
    return "thumbnail"


def confirm_presigned_upload(asset, expected_key=None):
    """Verify the object landed in S3, then queue processing.

    Returns the asset on success; raises ``FileNotFoundError`` when the
    object is missing.
    """
    from botocore.exceptions import ClientError
    from django.conf import settings

    if not s3_direct_upload_enabled():
        raise ValidationError("Direct S3 upload is not configured.")
    key = expected_key or _storage_object_key(asset.file.name)
    try:
        head = _s3_client().head_object(
            Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=key
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            raise FileNotFoundError("Uploaded object not found in storage.")
        raise
    asset.mime_type = head.get("ContentType", "") or asset.mime_type
    asset.save(update_fields=["mime_type", "updated_at"])
    MediaProcessingJob.objects.get_or_create(
        asset=asset,
        kind=_job_kind_for_asset(asset),
        defaults={"status": MediaProcessingJob.Status.UPLOADED},
    )
    return asset
