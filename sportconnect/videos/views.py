from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Case, F, IntegerField, Q, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.managers import publicly_visible
from core.permissions import is_staff_or_owner
from media.services import create_media_asset

from .exceptions import LivestreamStateError, StreamChatRateLimitError
from .forms import (
    AddVideoToPlaylistForm,
    LiveStreamForm,
    ReelForm,
    StreamChatForm,
    StreamPollCreateForm,
    VideoCaptionForm,
    VideoChapterForm,
    VideoPlaylistForm,
    VideoUploadForm,
)
from .models import (
    LiveStream,
    Reel,
    StreamChatMessage,
    StreamCoHost,
    StreamPoll,
    StreamPollOption,
    StreamPollVote,
    Video,
    VideoCaption,
    VideoChapter,
    VideoPlaylist,
    VideoPlaylistItem,
)
from .services import (
    add_video_caption,
    add_video_to_playlist,
    archive_livestream,
    close_stream_poll,
    create_livestream,
    create_playlist,
    create_stream_poll,
    create_video,
    end_livestream,
    post_stream_chat,
    record_video_progress,
    remove_video_caption,
    remove_video_from_playlist,
    start_livestream,
    vote_stream_poll,
)
from core.view_mixins import (
    OwnerScopedQuerysetMixin,
    apply_search,
    status_tab_context,
)


def _stream_manager_ids(stream):
    """User ids allowed to manage a stream: host + accepted co-hosts."""
    ids = {stream.host_id}
    ids.update(
        StreamCoHost.objects.filter(
            stream=stream, status="accepted"
        ).values_list("user_id", flat=True)
    )
    return ids


def _can_manage_stream(user, stream):
    return user.is_authenticated and (
        user.is_staff or user.pk in _stream_manager_ids(stream)
    )


def _polls_with_results(stream, user):
    """Polls annotated with tallies, percentages and the viewer's vote."""
    polls = stream.polls.prefetch_related("options__votes", "votes").all()
    result = []
    for poll in polls:
        total = poll.votes.count()
        user_vote = None
        if user.is_authenticated:
            user_vote = poll.votes.filter(user=user).select_related("option").first()
        options = [
            {
                "option": opt,
                "count": opt.votes.count(),
                "percent": round(opt.votes.count() / total * 100) if total else 0,
            }
            for opt in poll.options.all()
        ]
        result.append(
            {
                "poll": poll,
                "options": options,
                "total": total,
                "user_vote": user_vote,
            }
        )
    return result


def _stream_chat_json(stream, limit=50):
    messages = list(
        stream.chat_messages.select_related("author")
        .order_by("-created_at")[:limit]
    )
    messages.reverse()
    return [
        {
            "id": m.pk,
            "author": m.author.username,
            "author_id": m.author_id,
            "body": m.body,
            "is_pinned": m.is_pinned,
            "created_at": m.created_at.isoformat(),
        }
        for m in messages
    ]


class VideoListView(ListView):
    model = Video
    paginate_by = 20

    def get_queryset(self):
        if self.request.GET.get("scope") == "mine":
            if not self.request.user.is_authenticated:
                return Video.objects.none()
            from django.db.models import OuterRef, Subquery
            from media.models import MediaProcessingJob

            latest_job = MediaProcessingJob.objects.filter(
                asset=OuterRef("video_asset")
            ).order_by("-created_at")
            queryset = (
                Video.objects.filter(uploader=self.request.user)
                .select_related("uploader", "sport", "video_asset")
                .annotate(
                    processing_status=Subquery(latest_job.values("status")[:1]),
                    processing_error=Subquery(
                        latest_job.values("error_message")[:1]
                    ),
                )
            )
            self._base_qs = queryset
            status = self.request.GET.get("status", "")
            if status in Video.Status.values:
                queryset = queryset.filter(status=status)
            return apply_search(
                queryset, self.request, ["title", "description", "topic"]
            )
        queryset = Video.objects.published().visible_to(self.request.user)
        topic = self.request.GET.get("topic", "").strip()
        sport = self.request.GET.get("sport", "")
        skill_level = self.request.GET.get("skill_level", "")
        if topic:
            queryset = queryset.filter(
                Q(topic__icontains=topic)
                | Q(title__icontains=topic)
                | Q(description__icontains=topic)
            )
        if sport:
            queryset = queryset.filter(sport_id=sport)
        if skill_level in ("beginner", "intermediate", "advanced"):
            queryset = queryset.filter(skill_level=skill_level)
        return queryset.select_related("uploader", "sport")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.GET.get("scope") == "mine" and hasattr(self, "_base_qs"):
            context.update(
                status_tab_context(
                    self._base_qs,
                    self.request.GET.get("status", ""),
                    Video.Status.choices,
                )
            )
            context["scope"] = "mine"
        elif self.request.user.is_authenticated:
            from .models import VideoProgress
            progress = (
                VideoProgress.objects.filter(
                    user=self.request.user, completed=False, position_seconds__gt=30
                )
                .select_related("video", "video__video_asset")
                .exclude(video__status=Video.Status.REMOVED)
                .order_by("-updated_at")[:10]
            )
            context["continue_watching"] = [
                {
                    "video": p.video,
                    "percent": (
                        round(p.position_seconds / p.duration_seconds * 100)
                        if p.duration_seconds else None
                    ),
                }
                for p in progress
            ]
        return context


class VideoDetailView(DetailView):
    model = Video

    def get_queryset(self):
        return publicly_visible(
            Video.objects.visible_to(self.request.user),
            self.request.user,
            "uploader",
            [Video.Status.PUBLISHED, Video.Status.DRAFT, Video.Status.SCHEDULED],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from django.contrib.contenttypes.models import ContentType
        from posts.models import Reaction
        ct = ContentType.objects.get_for_model(self.object)
        context["like_count"] = Reaction.objects.filter(
            content_type=ct,
            object_id=self.object.pk,
            reaction_type=Reaction.ReactionType.LIKE,
        ).count()
        context["playlist_count"] = self.object.playlist_items.count()
        if self.request.user.is_authenticated:
            from posts.models import Reaction
            from django.contrib.contenttypes.models import ContentType
            ct = ContentType.objects.get_for_model(self.object)
            context["is_liked"] = Reaction.objects.filter(
                user=self.request.user,
                content_type=ct,
                object_id=self.object.pk,
                reaction_type=Reaction.ReactionType.LIKE,
            ).exists()
        if self.object.status == Video.Status.PUBLISHED:
            Video.objects.filter(pk=self.object.pk).update(
                view_count=self.object.view_count + 1
            )
            self.object.refresh_from_db(fields=["view_count"])
        context["learning_comments"] = []
        try:
            from django.contrib.contenttypes.models import ContentType
            from posts.models import Comment
            ct = ContentType.objects.get_for_model(self.object)
            context["learning_comments"] = Comment.objects.filter(
                content_type=ct,
                object_id=self.object.pk,
                parent__isnull=True,
            ).select_related("author").prefetch_related("replies__author").order_by("-created_at")
        except Exception:
            pass
        context["progress_url"] = reverse("videos:video_progress", args=[self.object.pk])
        context["resume_position"] = 0
        context["captions"] = self.object.captions.select_related("vtt_asset")
        context["video_caption_form"] = VideoCaptionForm()
        context["hls_url"] = ""
        if self.object.video_asset_id:
            rendition = (
                self.object.video_asset.renditions.filter(variant__startswith="hls_")
                .order_by("-height")
                .first()
            )
            if rendition:
                context["hls_url"] = rendition.file.url
        if self.request.user.is_authenticated:
            from .models import VideoProgress
            progress = VideoProgress.objects.filter(
                video=self.object, user=self.request.user
            ).first()
            if progress and not progress.completed:
                context["resume_position"] = progress.position_seconds
        return context


def video_progress(request, pk):
    """JSON heartbeat endpoint for watch-position tracking."""
    if not request.user.is_authenticated or request.method != "POST":
        return JsonResponse({"ok": False}, status=403)
    import json as _json

    try:
        payload = _json.loads(request.body or b"{}")
    except _json.JSONDecodeError:
        return JsonResponse({"ok": False}, status=400)
    position = int(payload.get("position", 0) or 0)
    duration = int(payload.get("duration", 0) or 0) or None
    video = get_object_or_404(Video, pk=pk)
    record_video_progress(
        request.user, video, position_seconds=position,
        duration_seconds=duration,
    )
    return JsonResponse({"ok": True})


class VideoCreateView(LoginRequiredMixin, CreateView):
    model = Video
    form_class = VideoUploadForm
    template_name = "videos/video_form.html"

    def form_valid(self, form):
        video_file = self.request.FILES.get("video_file")
        thumbnail_file = self.request.FILES.get("thumbnail_file")
        self.object = create_video(self.request.user, form, video_file=video_file, thumbnail_file=thumbnail_file)
        messages.success(self.request, "Video saved.")
        return redirect(self.object.get_absolute_url())


class VideoUpdateView(LoginRequiredMixin, UpdateView):
    model = Video
    form_class = VideoUploadForm
    template_name = "videos/video_form.html"

    def get_queryset(self):
        return Video.objects.filter(uploader=self.request.user)

    def form_valid(self, form):
        video = form.save(commit=False)
        video_file = self.request.FILES.get("video_file")
        thumbnail_file = self.request.FILES.get("thumbnail_file")
        if video_file:
            video.video_asset = create_media_asset(owner=self.request.user, file=video_file, kind="video")
        if thumbnail_file:
            video.thumbnail_asset = create_media_asset(owner=self.request.user, file=thumbnail_file, kind="image")
        video.save()
        messages.success(self.request, "Video updated.")
        return redirect(video.get_absolute_url())


@login_required
@require_POST
def video_caption_add(request, pk):
    """Attach a WebVTT caption track to a video (owner/staff only)."""
    video = get_object_or_404(Video, pk=pk)
    if video.uploader_id != request.user.pk and not request.user.is_staff:
        raise PermissionDenied
    form = VideoCaptionForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, "Please choose a language and a .vtt/.srt file.")
        return redirect("videos:video_detail", pk=video.pk)
    vtt = form.cleaned_data["vtt_file"]
    asset = create_media_asset(owner=request.user, file=vtt, kind="caption")
    add_video_caption(
        video,
        language=form.cleaned_data["language"],
        vtt_asset=asset,
        is_default=form.cleaned_data["is_default"],
    )
    messages.success(request, "Caption track added.")
    return redirect("videos:video_detail", pk=video.pk)


@login_required
@require_POST
def video_caption_delete(request, caption_id):
    """Remove a caption track (video owner/staff only)."""
    caption = get_object_or_404(
        VideoCaption.objects.select_related("video"), pk=caption_id
    )
    if caption.video.uploader_id != request.user.pk and not request.user.is_staff:
        raise PermissionDenied
    video_pk = caption.video_id
    remove_video_caption(caption)
    messages.success(request, "Caption track removed.")
    return redirect("videos:video_detail", pk=video_pk)


class VideoDeleteView(LoginRequiredMixin, DeleteView):
    model = Video
    template_name = "videos/video_confirm_delete.html"
    success_url = "/videos/"  # videos:video_list

    def get_queryset(self):
        return Video.objects.filter(uploader=self.request.user)


class VideoPlaylistListView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = VideoPlaylist
    template_name = "videos/videoplaylist_list.html"
    context_object_name = "playlist_list"
    paginate_by = 20

    def get_queryset(self):
        return apply_search(
            super().get_queryset(), self.request, ["name", "description"]
        )


@login_required
def playlist_create(request):
    if request.method == "POST":
        form = VideoPlaylistForm(request.POST)
        if form.is_valid():
            playlist = create_playlist(
                request.user,
                form.cleaned_data["name"],
                description=form.cleaned_data.get("description", ""),
                visibility=form.cleaned_data.get("visibility", "private"),
            )
            messages.success(request, "Playlist created.")
            return redirect("videos:playlist_detail", pk=playlist.pk)
    else:
        form = VideoPlaylistForm()
    return render(request, "videos/videoplaylist_form.html", {"form": form})


@login_required
def playlist_detail(request, pk):
    playlist = get_object_or_404(VideoPlaylist, pk=pk)
    can_edit = is_staff_or_owner(request.user, playlist, "owner")
    if not can_edit and playlist.visibility == "private":
        messages.error(request, "Not found.")
        return redirect("videos:playlist_list")
    items = playlist.items.select_related("video").all()
    add_form = AddVideoToPlaylistForm()
    return render(request, "videos/videoplaylist_detail.html", {"playlist": playlist, "items": items, "can_edit": can_edit, "add_form": add_form})


@login_required
def playlist_update(request, pk):
    playlist = get_object_or_404(VideoPlaylist, pk=pk, owner=request.user)
    if request.method == "POST":
        form = VideoPlaylistForm(request.POST, instance=playlist)
        if form.is_valid():
            form.save()
            messages.success(request, "Playlist updated.")
            return redirect("videos:playlist_detail", pk=playlist.pk)
    else:
        form = VideoPlaylistForm(instance=playlist)
    return render(request, "videos/videoplaylist_form.html", {"form": form, "playlist": playlist})


@login_required
@require_POST
def playlist_delete(request, pk):
    playlist = get_object_or_404(VideoPlaylist, pk=pk, owner=request.user)
    playlist.delete()
    messages.success(request, "Playlist deleted.")
    return redirect("videos:playlist_list")


@login_required
@require_POST
def playlist_add_video(request, pk):
    playlist = get_object_or_404(VideoPlaylist, pk=pk, owner=request.user)
    video_id = request.POST.get("video_id")
    video = Video.objects.filter(pk=video_id).first()
    if video:
        add_video_to_playlist(playlist, video)
        messages.success(request, "Video added to playlist.")
    else:
        messages.error(request, "Video not found.")
    return redirect("videos:playlist_detail", pk=pk)


@login_required
@require_POST
def playlist_remove_item(request, pk, item_id):
    playlist = get_object_or_404(VideoPlaylist, pk=pk, owner=request.user)
    remove_video_from_playlist(playlist, item_id)
    messages.success(request, "Item removed.")
    return redirect("videos:playlist_detail", pk=pk)


def _get_owned_chapter(request, chapter_id):
    chapter = get_object_or_404(
        VideoChapter.objects.select_related("video"), pk=chapter_id
    )
    if not is_staff_or_owner(request.user, chapter.video, "uploader"):
        raise PermissionDenied("You do not own this video.")
    return chapter


@login_required
def videochapter_create(request, video_pk):
    video = get_object_or_404(Video, pk=video_pk)
    if not is_staff_or_owner(request.user, video, "uploader"):
        raise PermissionDenied("You do not own this video.")
    if request.method == "POST":
        form = VideoChapterForm(request.POST)
        form.video = video
        if form.is_valid():
            chapter = form.save(commit=False)
            chapter.video = video
            chapter.save()
            messages.success(request, "Chapter added.")
            return redirect("videos:video_detail", pk=video.pk)
    else:
        form = VideoChapterForm()
        form.video = video
    return render(
        request,
        "videos/videochapter_form.html",
        {"form": form, "video": video, "chapter": None},
    )


@login_required
def videochapter_update(request, chapter_id):
    chapter = _get_owned_chapter(request, chapter_id)
    if request.method == "POST":
        form = VideoChapterForm(request.POST, instance=chapter)
        if form.is_valid():
            form.save()
            messages.success(request, "Chapter updated.")
            return redirect("videos:video_detail", pk=chapter.video.pk)
    else:
        form = VideoChapterForm(instance=chapter)
    return render(
        request,
        "videos/videochapter_form.html",
        {"form": form, "video": chapter.video, "chapter": chapter},
    )


@login_required
@require_POST
def videochapter_delete(request, chapter_id):
    chapter = _get_owned_chapter(request, chapter_id)
    video_pk = chapter.video.pk
    chapter.delete()
    messages.success(request, "Chapter deleted.")
    return redirect("videos:video_detail", pk=video_pk)


@login_required
@require_POST
def videochapter_move(request, chapter_id, direction):
    chapter = _get_owned_chapter(request, chapter_id)
    siblings = list(chapter.video.chapters.order_by("position", "pk"))
    index = next((i for i, c in enumerate(siblings) if c.pk == chapter.pk), None)
    if index is None:
        return redirect("videos:video_detail", pk=chapter.video.pk)
    swap_index = index - 1 if direction == "up" else index + 1
    if 0 <= swap_index < len(siblings):
        other = siblings[swap_index]
        chapter.position, other.position = other.position, chapter.position
        chapter.save(update_fields=["position", "updated_at"])
        other.save(update_fields=["position", "updated_at"])
    return redirect("videos:video_detail", pk=chapter.video.pk)


class LiveStreamListView(ListView):
    model = LiveStream
    template_name = "videos/livestream_list.html"
    context_object_name = "livestream_list"
    paginate_by = 20

    def get_queryset(self):
        if self.request.GET.get("scope") == "mine":
            if not self.request.user.is_authenticated:
                return LiveStream.objects.none()
            queryset = LiveStream.objects.filter(
                host=self.request.user
            ).select_related("host", "sport", "linked_event")
            self._base_qs = queryset
        else:
            queryset = LiveStream.objects.visible_to(self.request.user)
            self._base_qs = queryset
        status = self.request.GET.get("status", "").strip()
        if status in LiveStream.Status.values:
            queryset = queryset.filter(status=status)
        elif status == "upcoming":
            queryset = queryset.filter(
                status=LiveStream.Status.SCHEDULED,
                scheduled_at__gte=timezone.now(),
            )
        queryset = queryset.annotate(
            status_rank=Case(
                When(status=LiveStream.Status.LIVE, then=Value(0)),
                When(status=LiveStream.Status.SCHEDULED, then=Value(1)),
                default=Value(2),
                output_field=IntegerField(),
            )
        ).order_by("status_rank", "-scheduled_at", "-created_at")
        return apply_search(
            queryset,
            self.request,
            ["title", "description", "home_team", "away_team"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        status = self.request.GET.get("status", "").strip()
        tabs = status_tab_context(
            self._base_qs, status, LiveStream.Status.choices
        )
        upcoming_count = self._base_qs.filter(
            status=LiveStream.Status.SCHEDULED,
            scheduled_at__gte=timezone.now(),
        ).count()
        tabs["items"].append(
            {"value": "upcoming", "label": "Upcoming", "count": upcoming_count}
        )
        if status == "upcoming":
            tabs["current"] = "upcoming"
        context.update(tabs)
        if self.request.GET.get("scope") == "mine":
            context["scope"] = "mine"
        if self.request.user.is_authenticated:
            context["stream_invites"] = (
                StreamCoHost.objects.filter(
                    user=self.request.user, status="invited"
                )
                .select_related("stream", "invited_by")
                .order_by("-created_at")
            )
        return context


class LiveStreamDetailView(DetailView):
    model = LiveStream
    template_name = "videos/livestream_detail.html"
    context_object_name = "livestream"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return LiveStream.objects.visible_to(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        stream = self.object
        # Approximate live viewership: count each signed-in viewer once per
        # session while the stream is live (no leave/presence tracking).
        if (
            stream.status == LiveStream.Status.LIVE
            and self.request.user.is_authenticated
        ):
            session_key = f"livestream_viewed_{stream.pk}"
            if not self.request.session.get(session_key):
                LiveStream.objects.filter(pk=stream.pk).update(
                    viewer_count=F("viewer_count") + 1
                )
                stream.viewer_count += 1
                self.request.session[session_key] = True
        context["chat_messages"] = stream.chat_messages.select_related("author").order_by("-created_at")[:50]
        context["polls"] = _polls_with_results(stream, self.request.user)
        context["chat_form"] = StreamChatForm()
        context["poll_form"] = StreamPollCreateForm()
        context["can_manage"] = _can_manage_stream(self.request.user, stream)
        context["co_hosts"] = (
            stream.co_hosts.select_related("user", "invited_by").all()
        )
        context["my_cohost"] = (
            stream.co_hosts.filter(user=self.request.user).first()
            if self.request.user.is_authenticated
            else None
        )
        try:
            from marketing.models import Sponsorship
            context["sponsors"] = Sponsorship.objects.filter(
                sponsored_object_type="livestream",
                sponsored_object_id=stream.pk,
                status=Sponsorship.Status.ACTIVE,
            ).select_related("sponsor")
        except Exception:
            context["sponsors"] = []
        return context


@login_required
def livestream_create(request):
    if request.method == "POST":
        form = LiveStreamForm(request.POST)
        if form.is_valid():
            stream = form.save(commit=False)
            stream.host = request.user
            stream.save()
            messages.success(request, "Livestream created.")
            return redirect("videos:livestream_detail", slug=stream.slug)
    else:
        form = LiveStreamForm()
    return render(request, "videos/livestream_form.html", {"form": form})


@login_required
def livestream_update(request, slug):
    stream = get_object_or_404(LiveStream, slug=slug, host=request.user)
    if request.method == "POST":
        form = LiveStreamForm(request.POST, instance=stream)
        if form.is_valid():
            form.save()
            messages.success(request, "Livestream updated.")
            return redirect("videos:livestream_detail", slug=stream.slug)
    else:
        form = LiveStreamForm(instance=stream)
    return render(request, "videos/livestream_form.html", {"form": form, "livestream": stream})


@login_required
@require_POST
def livestream_delete(request, slug):
    stream = get_object_or_404(LiveStream, slug=slug, host=request.user)
    stream.delete()
    messages.success(request, "Livestream deleted.")
    return redirect("videos:livestream_list")


@login_required
@require_POST
def livestream_start(request, slug):
    stream = get_object_or_404(LiveStream, slug=slug, host=request.user)
    try:
        start_livestream(stream)
    except LivestreamStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Livestream started.")
    return redirect("videos:livestream_detail", slug=slug)


@login_required
@require_POST
def livestream_end(request, slug):
    stream = get_object_or_404(LiveStream, slug=slug, host=request.user)
    try:
        end_livestream(stream)
    except LivestreamStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Livestream ended.")
    return redirect("videos:livestream_detail", slug=slug)


@login_required
@require_POST
def livestream_archive(request, slug):
    stream = get_object_or_404(LiveStream, slug=slug, host=request.user)
    try:
        archive_livestream(stream)
    except LivestreamStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Livestream archived.")
    return redirect("videos:livestream_detail", slug=slug)


def _stream_redirect(request, slug):
    if request.POST.get("next") == "watch":
        return redirect("videos:livestream_watch", slug=slug)
    return redirect("videos:livestream_detail", slug=slug)


@login_required
@require_POST
def livestream_chat(request, slug):
    stream = get_object_or_404(LiveStream.objects.visible_to(request.user), slug=slug)
    form = StreamChatForm(request.POST)
    if form.is_valid():
        try:
            post_stream_chat(stream, request.user, form.cleaned_data["body"])
        except (LivestreamStateError, StreamChatRateLimitError) as exc:
            messages.error(request, exc.message)
    return _stream_redirect(request, slug)


@login_required
@require_POST
def video_comment(request, pk):
    video = get_object_or_404(
        publicly_visible(
            Video.objects.visible_to(request.user),
            request.user,
            "uploader",
            [Video.Status.PUBLISHED, Video.Status.DRAFT, Video.Status.SCHEDULED],
        ),
        pk=pk,
    )
    body = request.POST.get("body", "").strip()
    if body:
        from posts.forms import CommentForm
        from posts.services import add_comment, create_mentions
        form = CommentForm({"body": body})
        if form.is_valid():
            parent = None
            parent_id = request.POST.get("parent")
            if parent_id:
                from posts.models import Comment
                parent = get_object_or_404(
                    Comment,
                    pk=parent_id,
                    content_type__app_label="videos",
                    content_type__model="video",
                    object_id=video.pk,
                )
            comment = add_comment(
                request.user,
                video,
                form.cleaned_data["body"],
                parent=parent,
            )
            create_mentions(request.user, comment)
            messages.success(request, "Comment added.")
    return redirect(video.get_absolute_url())


@login_required
@require_POST
def video_like(request, pk):
    video = get_object_or_404(Video.objects.visible_to(request.user), pk=pk)
    from django.contrib.contenttypes.models import ContentType
    from posts.models import Reaction
    ct = ContentType.objects.get_for_model(video)
    reaction = Reaction.objects.filter(
        user=request.user,
        content_type=ct,
        object_id=video.pk,
        reaction_type=Reaction.ReactionType.LIKE,
    ).first()
    if reaction:
        reaction.delete()
    else:
        Reaction.objects.create(
            user=request.user,
            content_type=ct,
            object_id=video.pk,
            reaction_type=Reaction.ReactionType.LIKE,
        )
    return redirect(video.get_absolute_url())


@login_required
@require_POST
def video_save(request, pk):
    video = get_object_or_404(Video.objects.visible_to(request.user), pk=pk)
    from django.contrib.contenttypes.models import ContentType
    from education.models import Bookmark
    ct = ContentType.objects.get_for_model(video)
    bookmark = Bookmark.objects.filter(
        user=request.user,
        content_type=ct,
        object_id=video.pk,
    ).first()
    if bookmark:
        bookmark.delete()
        messages.success(request, "Video removed from saved items.")
    else:
        Bookmark.objects.create(
            user=request.user,
            content_type=ct,
            object_id=video.pk,
        )
        messages.success(request, "Video saved.")
    return redirect(video.get_absolute_url())


@login_required
@require_POST
def livestream_cohost_invite(request, slug):
    stream = get_object_or_404(LiveStream, slug=slug, host=request.user)
    guest = None
    username = request.POST.get("username", "").strip()
    user_id = request.POST.get("user_id")
    if username:
        from django.contrib.auth import get_user_model
        guest = get_object_or_404(
            get_user_model().objects.exclude(pk=request.user.pk),
            username__iexact=username,
        )
    elif user_id:
        from django.contrib.auth import get_user_model
        guest = get_object_or_404(get_user_model(), pk=user_id)
    if guest is not None and guest.pk != request.user.pk:
        cohost, created = StreamCoHost.objects.get_or_create(
            stream=stream,
            user=guest,
            defaults={"invited_by": request.user},
        )
        if created or cohost.status == "declined":
            if cohost.status == "declined":
                cohost.status = "invited"
                cohost.invited_by = request.user
                cohost.save(update_fields=["status", "invited_by", "updated_at"])
            from notifications.services import send_notification
            send_notification(
                guest,
                "system",
                f"{request.user.username} invited you to co-host '{stream.title}'",
                url=stream.get_absolute_url() if hasattr(stream, "get_absolute_url") else "",
                content_object=stream,
            )
            messages.success(request, "Co-host invitation sent.")
        else:
            messages.info(request, "That user already has a pending or accepted invite.")
    return redirect("videos:livestream_detail", slug=slug)


@login_required
@require_POST
def livestream_cohost_respond(request, slug):
    stream = get_object_or_404(LiveStream.objects.visible_to(request.user), slug=slug)
    cohost = get_object_or_404(
        StreamCoHost, stream=stream, user=request.user, status="invited"
    )
    response = request.POST.get("response")
    if response == "accept":
        cohost.status = "accepted"
        messages.success(request, f"You are now co-hosting '{stream.title}'.")
    elif response == "decline":
        cohost.status = "declined"
        messages.info(request, "Co-host invitation declined.")
    else:
        messages.error(request, "Invalid response.")
        return redirect("videos:livestream_detail", slug=slug)
    cohost.save(update_fields=["status", "updated_at"])
    if cohost.invited_by_id:
        from notifications.services import send_notification
        send_notification(
            cohost.invited_by,
            "system",
            f"{request.user.username} {cohost.get_status_display().lower()} your co-host invite for '{stream.title}'",
            content_object=stream,
        )
    return redirect("videos:livestream_detail", slug=slug)


@login_required
@require_POST
def livestream_chat_pin(request, slug, message_id):
    stream = get_object_or_404(LiveStream, slug=slug)
    if not is_staff_or_owner(request.user, stream, "host"):
        messages.error(request, "Permission denied.")
        return redirect("videos:livestream_detail", slug=slug)
    message = get_object_or_404(StreamChatMessage, pk=message_id, stream=stream)
    message.is_pinned = not message.is_pinned
    message.save(update_fields=["is_pinned", "updated_at"])
    messages.success(request, "Chat message updated.")
    return redirect("videos:livestream_detail", slug=slug)


@login_required
@require_POST
def livestream_poll_create(request, slug):
    stream = get_object_or_404(LiveStream, slug=slug)
    if not _can_manage_stream(request.user, stream):
        messages.error(request, "Only the host or a co-host can create polls.")
        return redirect("videos:livestream_detail", slug=slug)
    form = StreamPollCreateForm(request.POST)
    if form.is_valid():
        create_stream_poll(
            stream,
            form.cleaned_data["question"],
            form.cleaned_data["options"],
            closes_at=form.cleaned_data.get("closes_at"),
        )
        messages.success(request, "Poll created.")
    else:
        for error in form.non_field_errors():
            messages.error(request, error)
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, f"{field}: {error}")
    return redirect("videos:livestream_detail", slug=slug)


@login_required
@require_POST
def livestream_poll_close(request, slug, poll_id):
    stream = get_object_or_404(LiveStream, slug=slug)
    if not _can_manage_stream(request.user, stream):
        messages.error(request, "Only the host or a co-host can close polls.")
        return redirect("videos:livestream_detail", slug=slug)
    poll = get_object_or_404(StreamPoll, pk=poll_id, stream=stream)
    close_stream_poll(poll)
    messages.success(request, "Poll closed.")
    return redirect("videos:livestream_detail", slug=slug)


@csrf_exempt
@require_POST
def livestream_provider_webhook(request, provider):
    """Inbound webhook for managed livestream providers (LiveKit/Mux)."""
    import json as _json

    from .providers import get_stream_provider

    stream_provider = get_stream_provider(provider)
    if not stream_provider.verify_webhook(request):
        return JsonResponse({"ok": False}, status=403)
    try:
        payload = _json.loads(request.body or b"{}")
    except _json.JSONDecodeError:
        return JsonResponse({"ok": False}, status=400)

    stream_id = _extract_provider_stream_id(provider, payload)
    stream = None
    if stream_id:
        stream = LiveStream.objects.filter(provider_stream_id=stream_id).first()
    if stream is None:
        # Fall back to any stream using this provider when the payload lacks
        # an explicit id (e.g. single-stream deployments).
        stream = LiveStream.objects.filter(provider=provider).first()
    if stream is None:
        return JsonResponse({"ok": False, "error": "unknown stream"}, status=404)
    changed = stream_provider.handle_webhook(stream, payload)
    return JsonResponse({"ok": True, "handled": bool(changed)})


def _extract_provider_stream_id(provider, payload):
    data = payload.get("data") or {}
    if provider == "livekit":
        return (payload.get("room") or {}).get("name", "")
    if provider == "mux":
        return data.get("id") or data.get("livestream_id") or ""
    return ""


@login_required
def livestream_activity(request, slug):
    """Lightweight JSON snapshot for live chat/polls/viewer count."""
    stream = get_object_or_404(
        LiveStream.objects.visible_to(request.user), slug=slug
    )
    polls = []
    for entry in _polls_with_results(stream, request.user):
        poll = entry["poll"]
        polls.append(
            {
                "id": poll.pk,
                "question": poll.question,
                "is_active": poll.is_active,
                "total": entry["total"],
                "user_vote": (
                    entry["user_vote"].option_id if entry["user_vote"] else None
                ),
                "options": [
                    {
                        "id": opt["option"].pk,
                        "text": opt["option"].text,
                        "count": opt["count"],
                        "percent": opt["percent"],
                    }
                    for opt in entry["options"]
                ],
            }
        )
    return JsonResponse(
        {
            "status": stream.status,
            "viewer_count": stream.viewer_count,
            "chat": _stream_chat_json(stream),
            "polls": polls,
        }
    )


@login_required
@require_GET
def user_search(request):
    """Username autocomplete for co-host invites (excludes the requester)."""
    from django.contrib.auth import get_user_model

    q = request.GET.get("q", "").strip()
    users = get_user_model().objects.exclude(pk=request.user.pk).order_by("username")
    if q:
        users = users.filter(username__icontains=q)
    return JsonResponse(
        {
            "results": [
                {"id": u.pk, "username": u.username}
                for u in users[:10]
            ]
        }
    )


@login_required
@require_POST
def livestream_vote(request, slug, poll_id):
    stream = get_object_or_404(LiveStream.objects.visible_to(request.user), slug=slug)
    poll = get_object_or_404(StreamPoll, pk=poll_id, stream=stream, is_active=True)
    option_id = request.POST.get("option_id")
    option = get_object_or_404(StreamPollOption, pk=option_id, poll=poll)
    vote_stream_poll(poll, request.user, option)
    if "application/json" in request.headers.get("Accept", ""):
        entry = next(
            (p for p in _polls_with_results(stream, request.user) if p["poll"].pk == poll.pk),
            None,
        )
        return JsonResponse(
            {
                "ok": True,
                "total": entry["total"] if entry else 0,
                "user_vote": option.pk,
                "options": (
                    [
                        {"id": o["option"].pk, "count": o["count"], "percent": o["percent"]}
                        for o in entry["options"]
                    ]
                    if entry
                    else []
                ),
            }
        )
    messages.success(request, "Vote recorded.")
    return _stream_redirect(request, slug)


class ReelListView(ListView):
    model = Reel
    template_name = "videos/reel_list.html"
    context_object_name = "reel_list"
    paginate_by = 20

    def get_queryset(self):
        qs = (
            Reel.objects.published()
            .visible_to(self.request.user)
            .select_related("uploader", "video_asset", "sport")
            .prefetch_related("hashtags")
        )
        return apply_search(qs, self.request, ["caption", "sport__name"])


class ReelDetailView(DetailView):
    model = Reel
    template_name = "videos/reel_detail.html"
    context_object_name = "reel"

    def get_queryset(self):
        return Reel.objects.visible_to(self.request.user).select_related(
            "uploader", "video_asset", "sport"
        ).prefetch_related("hashtags")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        reel = self.object
        if reel.published_at is None:
            reel.mark_published()
        Reel.objects.filter(pk=reel.pk).update(view_count=F("view_count") + 1)
        reel.refresh_from_db(fields=["view_count"])
        from django.contrib.contenttypes.models import ContentType
        from posts.models import Comment, Reaction
        ct = ContentType.objects.get_for_model(reel)
        context["like_count"] = Reaction.objects.filter(
            content_type=ct, object_id=reel.pk,
            reaction_type=Reaction.ReactionType.LIKE,
        ).count()
        if self.request.user.is_authenticated:
            context["is_liked"] = Reaction.objects.filter(
                user=self.request.user, content_type=ct, object_id=reel.pk,
                reaction_type=Reaction.ReactionType.LIKE,
            ).exists()
        context["reel_comments"] = Comment.objects.filter(
            content_type=ct, object_id=reel.pk, parent__isnull=True,
        ).select_related("author").prefetch_related("replies__author").order_by("-created_at")
        return context


@login_required
def reel_create(request):
    if request.method == "POST":
        form = ReelForm(request.POST, request.FILES)
        if form.is_valid():
            video_file = request.FILES.get("video_file")
            reel = Reel.objects.create(
                uploader=request.user,
                caption=form.cleaned_data["caption"],
                sport=form.cleaned_data.get("sport"),
                visibility=form.cleaned_data.get("visibility", "public"),
            )
            reel.hashtags.set(form.cleaned_data.get("hashtags", []))
            if video_file:
                reel.video_asset = create_media_asset(
                    owner=request.user, file=video_file, kind="video"
                )
                reel.save(update_fields=["video_asset", "updated_at"])
            reel.mark_published()
            messages.success(request, "Reel published.")
            return redirect(reel.get_absolute_url())
    else:
        form = ReelForm()
    return render(request, "videos/reel_form.html", {"form": form})


@login_required
@require_POST
def reel_delete(request, pk):
    reel = get_object_or_404(Reel, pk=pk)
    if reel.uploader_id != request.user.pk and not request.user.is_staff:
        raise PermissionDenied("You do not own this reel.")
    reel.delete()
    messages.success(request, "Reel deleted.")
    return redirect("videos:reel_list")


@login_required
def reel_update(request, pk):
    reel = get_object_or_404(Reel, pk=pk)
    if reel.uploader_id != request.user.pk and not request.user.is_staff:
        raise PermissionDenied("You do not own this reel.")
    if request.method == "POST":
        form = ReelForm(request.POST, request.FILES, instance=reel)
        if form.is_valid():
            reel = form.save(commit=False)
            video_file = request.FILES.get("video_file")
            if video_file:
                reel.video_asset = create_media_asset(
                    owner=request.user, file=video_file, kind="video"
                )
            reel.save()
            reel.hashtags.set(form.cleaned_data.get("hashtags", []))
            messages.success(request, "Reel updated.")
            return redirect(reel.get_absolute_url())
    else:
        form = ReelForm(instance=reel)
    return render(request, "videos/reel_form.html", {"form": form, "reel": reel})


@login_required
@require_POST
def reel_like(request, pk):
    reel = get_object_or_404(Reel.objects.visible_to(request.user), pk=pk)
    from django.contrib.contenttypes.models import ContentType
    from posts.models import Reaction
    ct = ContentType.objects.get_for_model(reel)
    reaction = Reaction.objects.filter(
        user=request.user, content_type=ct, object_id=reel.pk,
        reaction_type=Reaction.ReactionType.LIKE,
    ).first()
    if reaction:
        reaction.delete()
    else:
        Reaction.objects.create(
            user=request.user, content_type=ct, object_id=reel.pk,
            reaction_type=Reaction.ReactionType.LIKE,
        )
    return redirect(reel.get_absolute_url())


@login_required
@require_POST
def reel_comment(request, pk):
    reel = get_object_or_404(Reel.objects.visible_to(request.user), pk=pk)
    body = request.POST.get("body", "").strip()
    if body:
        from posts.forms import CommentForm
        from posts.services import add_comment, create_mentions
        form = CommentForm({"body": body})
        if form.is_valid():
            comment = add_comment(request.user, reel, form.cleaned_data["body"])
            create_mentions(request.user, comment)
            messages.success(request, "Comment added.")
    return redirect(reel.get_absolute_url())


class LiveStreamWatchView(DetailView):
    model = LiveStream
    template_name = "videos/livestream_watch.html"
    context_object_name = "livestream"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return LiveStream.objects.visible_to(self.request.user).select_related(
            "host", "sport", "venue", "linked_event"
        ).prefetch_related("tags", "co_hosts")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        stream = self.object
        from django.contrib.contenttypes.models import ContentType
        from posts.models import Comment, Reaction
        ct = ContentType.objects.get_for_model(stream)
        context["like_count"] = Reaction.objects.filter(
            content_type=ct, object_id=stream.pk,
            reaction_type=Reaction.ReactionType.LIKE,
        ).count()
        if self.request.user.is_authenticated:
            context["is_liked"] = Reaction.objects.filter(
                user=self.request.user, content_type=ct, object_id=stream.pk,
                reaction_type=Reaction.ReactionType.LIKE,
            ).exists()
        context["stream_comments"] = Comment.objects.filter(
            content_type=ct, object_id=stream.pk, parent__isnull=True,
        ).select_related("author").prefetch_related("replies__author").order_by("-created_at")[:50]
        context["polls"] = _polls_with_results(stream, self.request.user)
        context["chat_messages"] = _stream_chat_json(stream)
        context["can_manage"] = _can_manage_stream(self.request.user, stream)
        context["my_cohost"] = (
            stream.co_hosts.filter(user=self.request.user).first()
            if self.request.user.is_authenticated
            else None
        )
        try:
            from marketing.models import Sponsorship
            context["sponsors"] = Sponsorship.objects.filter(
                sponsored_object_type="livestream",
                sponsored_object_id=stream.pk,
                status=Sponsorship.Status.ACTIVE,
            ).select_related("sponsor")
        except Exception:
            context["sponsors"] = []
        return context


@login_required
@require_POST
def livestream_like(request, slug):
    stream = get_object_or_404(LiveStream.objects.visible_to(request.user), slug=slug)
    from django.contrib.contenttypes.models import ContentType
    from posts.models import Reaction
    ct = ContentType.objects.get_for_model(stream)
    reaction = Reaction.objects.filter(
        user=request.user, content_type=ct, object_id=stream.pk,
        reaction_type=Reaction.ReactionType.LIKE,
    ).first()
    if reaction:
        reaction.delete()
    else:
        Reaction.objects.create(
            user=request.user, content_type=ct, object_id=stream.pk,
            reaction_type=Reaction.ReactionType.LIKE,
        )
    return redirect("videos:livestream_watch", slug=slug)


@login_required
@require_POST
def livestream_comment(request, slug):
    stream = get_object_or_404(LiveStream.objects.visible_to(request.user), slug=slug)
    body = request.POST.get("body", "").strip()
    if body:
        from posts.forms import CommentForm
        from posts.services import add_comment, create_mentions
        form = CommentForm({"body": body})
        if form.is_valid():
            comment = add_comment(request.user, stream, form.cleaned_data["body"])
            create_mentions(request.user, comment)
            messages.success(request, "Comment added.")
    return redirect("videos:livestream_watch", slug=slug)


@login_required
@require_POST
def livestream_donate(request, slug):
    stream = get_object_or_404(LiveStream.objects.visible_to(request.user), slug=slug)
    try:
        amount = Decimal(str(request.POST.get("amount", "0")))
    except (TypeError, ValueError, InvalidOperation):
        amount = Decimal("0")
    if amount <= 0:
        messages.error(request, "Enter a valid donation amount.")
        return redirect("videos:livestream_watch", slug=slug)
    from payments.models import Payment
    from payments.services import create_payment, get_payment_provider
    provider_name = getattr(settings, "PAYMENT_PROVIDER", "stub")
    payment = create_payment(
        payer=request.user,
        payee=stream.host,
        amount=amount,
        purpose=Payment.Purpose.DONATION,
        description=f"Donation to {stream.title}",
        provider_name=provider_name,
    )
    payment.livestream = stream
    payment.save(update_fields=["livestream", "updated_at"])
    provider = get_payment_provider(provider_name)
    checkout = provider.checkout_context(payment, request)
    if checkout:
        return render(
            request,
            "payments/payment_checkout.html",
            {"payment": payment, "checkout": checkout},
        )
    messages.success(request, "Donation initiated.")
    return redirect("payments:payment_detail", public_id=payment.public_id)


video_list = VideoListView.as_view()
video_detail = VideoDetailView.as_view()
video_create = VideoCreateView.as_view()
video_update = VideoUpdateView.as_view()
video_delete = VideoDeleteView.as_view()
playlist_list = VideoPlaylistListView.as_view()
livestream_list = LiveStreamListView.as_view()
livestream_detail = LiveStreamDetailView.as_view()
livestream_watch = LiveStreamWatchView.as_view()
reel_list = ReelListView.as_view()
reel_detail = ReelDetailView.as_view()
