from django.utils import timezone

from media.services import create_media_asset

from .exceptions import LivestreamStateError, StreamChatRateLimitError
from .models import (
    LiveStream,
    StreamChatMessage,
    StreamCoHost,
    StreamPoll,
    StreamPollOption,
    StreamPollVote,
    Video,
    VideoCaption,
    VideoPlaylist,
    VideoPlaylistItem,
)


def create_video(uploader, form, video_file=None, thumbnail_file=None):
    video = form.save(commit=False)
    video.uploader = uploader
    if video_file:
        video.video_asset = create_media_asset(owner=uploader, file=video_file, kind="video")
    if thumbnail_file:
        video.thumbnail_asset = create_media_asset(owner=uploader, file=thumbnail_file, kind="image")
    if video.status == Video.Status.PUBLISHED and not video.published_at:
        video.published_at = timezone.now()
    video.save()
    if video.status == Video.Status.PUBLISHED and video.video_asset_id:
        _maybe_queue_hls(video)
    return video


def _maybe_queue_hls(video):
    """Queue an HLS transcode for longer videos once per asset."""
    asset = video.video_asset
    if asset is None:
        return
    if asset.renditions.filter(variant__startswith="hls_").exists():
        return
    from media.models import MediaProcessingJob

    already = MediaProcessingJob.objects.filter(
        asset=asset, kind="hls"
    ).exclude(status=MediaProcessingJob.Status.FAILED).exists()
    if already:
        return
    from media.services import queue_hls_transcode

    queue_hls_transcode(asset)


def create_playlist(owner, name, description="", visibility="private"):
    return VideoPlaylist.objects.create(owner=owner, name=name, description=description, visibility=visibility)


def add_video_to_playlist(playlist, video):
    position = (playlist.items.count() or 0) + 1
    item, _ = VideoPlaylistItem.objects.get_or_create(
        playlist=playlist, video=video, defaults={"position": position}
    )
    return item


def remove_video_from_playlist(playlist, item_id):
    VideoPlaylistItem.objects.filter(playlist=playlist, pk=item_id).delete()


def create_livestream(host, **kwargs):
    stream = LiveStream.objects.create(host=host, **kwargs)
    provider_name = kwargs.get("provider") or LiveStream.Provider.MANUAL
    if provider_name != LiveStream.Provider.MANUAL:
        try:
            from .providers import get_stream_provider

            get_stream_provider(provider_name).create_broadcast(stream)
        except Exception:  # noqa: BLE001 - stream still usable via manual URL
            import logging

            logging.getLogger("sportconnect.videos").exception(
                "livestream broadcast provisioning failed for stream %s", stream.pk
            )
    return stream


def start_livestream(stream):
    if stream.status != LiveStream.Status.SCHEDULED:
        raise LivestreamStateError(
            "Only scheduled livestreams can be started."
        )
    stream.status = LiveStream.Status.LIVE
    stream.started_at = timezone.now()
    stream.save(update_fields=["status", "started_at", "updated_at"])
    _notify_livestream_goes_live(stream)
    return stream


def _notify_livestream_goes_live(stream):
    """Notify the host's followers and linked-event attendees that the
    stream is live. Best-effort: notification failures must not break go-live.
    """
    from django.contrib.auth import get_user_model
    from django.contrib.contenttypes.models import ContentType

    from connections.models import Follow
    from notifications.services import send_notification

    User = get_user_model()
    watch_url = stream.get_watch_url()
    recipients = {}

    user_ct = ContentType.objects.get_for_model(User)
    follower_ids = Follow.objects.filter(
        content_type=user_ct, object_id=stream.host_id
    ).values_list("user_id", flat=True)
    for uid in follower_ids:
        recipients[uid] = None

    if stream.linked_event_id:
        from events.models import EventRegistration

        for uid in EventRegistration.objects.filter(
            event_id=stream.linked_event_id,
            status__in=[
                EventRegistration.Status.GOING,
                EventRegistration.Status.INTERESTED,
            ],
        ).values_list("user_id", flat=True):
            recipients.setdefault(uid, None)

    for uid in recipients:
        recipient = User.objects.filter(pk=uid).first()
        if recipient is None or recipient.pk == stream.host_id:
            continue
        try:
            send_notification(
                recipient,
                "livestream",
                f"{stream.host.username} is live: {stream.title}",
                url=watch_url,
                content_object=stream,
            )
        except Exception:  # noqa: BLE001 - go-live must not fail on notify
            pass


def end_livestream(stream):
    if stream.status != LiveStream.Status.LIVE:
        raise LivestreamStateError(
            "Only live livestreams can be ended."
        )
    stream.status = LiveStream.Status.ENDED
    stream.ended_at = timezone.now()
    stream.save(update_fields=["status", "ended_at", "updated_at"])
    if stream.auto_archive:
        archive_livestream(stream)
    return stream


def archive_livestream(stream):
    if stream.status != LiveStream.Status.ENDED:
        raise LivestreamStateError(
            "Only ended livestreams can be archived."
        )
    stream.status = LiveStream.Status.ARCHIVED
    stream.save(update_fields=["status", "updated_at"])
    return stream


def promote_recording_to_replay(stream, recording_url):
    """Best-effort stream→recording→Video promotion.

    Stores the provider recording URL on the stream and, when the stream has
    ``recording_enabled`` and no replay yet, creates a draft ``Video`` so the
    host can review/publish it. The draft has no ``video_asset`` — the
    recording lives at the provider URL until an ingest step downloads it.
    """
    stream.recording_url = recording_url or ""
    stream.save(update_fields=["recording_url", "updated_at"])
    if stream.replay_video_id or not stream.recording_enabled:
        return stream
    video = Video.objects.create(
        uploader=stream.host,
        title=f"Replay: {stream.title}",
        description=(
            f"Recording of the livestream \"{stream.title}\". "
            "Source: " + (recording_url or "provider recording")
        ),
        sport=stream.sport,
        status=Video.Status.DRAFT,
    )
    stream.replay_video = video
    stream.save(update_fields=["replay_video", "updated_at"])
    return stream


STREAM_CHAT_RATE_LIMIT = 10
STREAM_CHAT_RATE_WINDOW = 60


def post_stream_chat(stream, author, body):
    """Single write path for stream chat (HTTP + WebSocket).

    Enforces the live/scheduled status gate and a per-user rate limit so
    both transports share the same rules.
    """
    if stream.status not in (
        LiveStream.Status.LIVE,
        LiveStream.Status.SCHEDULED,
    ):
        raise LivestreamStateError("Chat is closed for this stream.")
    from django.core.cache import cache

    key = f"streamchat_rl:{stream.pk}:{author.pk}"
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, STREAM_CHAT_RATE_WINDOW)
        count = 1
    if count > STREAM_CHAT_RATE_LIMIT:
        raise StreamChatRateLimitError(retry_after=STREAM_CHAT_RATE_WINDOW)
    return StreamChatMessage.objects.create(stream=stream, author=author, body=body)


def create_stream_poll(stream, question, options, closes_at=None):
    poll = StreamPoll.objects.create(
        stream=stream, question=question, is_active=True, closes_at=closes_at
    )
    for i, text in enumerate(options):
        if text and text.strip():
            StreamPollOption.objects.create(poll=poll, text=text.strip(), position=i)
    return poll


def close_stream_poll(poll):
    poll.is_active = False
    poll.save(update_fields=["is_active", "updated_at"])
    return poll


def vote_stream_poll(poll, user, option):
    vote, _ = StreamPollVote.objects.update_or_create(poll=poll, user=user, defaults={"option": option})
    return vote


def add_video_caption(video, language, vtt_asset=None, is_default=False):
    """Attach a caption track to a video; replaces any track for the language."""
    caption, _ = VideoCaption.objects.update_or_create(
        video=video,
        language=language,
        defaults={"vtt_asset": vtt_asset, "is_default": is_default},
    )
    if is_default:
        VideoCaption.objects.filter(video=video).exclude(pk=caption.pk).update(
            is_default=False
        )
    return caption


def remove_video_caption(caption):
    caption.delete()
    return True


def set_default_video_caption(video, caption):
    VideoCaption.objects.filter(video=video).update(is_default=False)
    caption.is_default = True
    caption.save(update_fields=["is_default", "updated_at"])
    return caption


def record_video_progress(user, video, position_seconds, duration_seconds=None):
    """Upsert the user's watch position; marks completed near the end."""
    from .models import VideoProgress

    position = max(0, int(position_seconds or 0))
    duration = int(duration_seconds) if duration_seconds else video.duration_seconds
    completed = bool(duration and position >= duration * 0.9)
    progress, _ = VideoProgress.objects.update_or_create(
        video=video,
        user=user,
        defaults={
            "position_seconds": position,
            "duration_seconds": duration,
            "completed": completed,
        },
    )
    return progress
