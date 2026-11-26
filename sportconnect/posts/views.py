import calendar
from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from analytics.services import classify_traffic_source
from media.services import create_media_asset

from core.view_mixins import apply_search, status_tab_context

from .constants import REACTION_CHOICES
from .forms import CommentForm, EncouragementForm, PostForm, ReactionForm
from .models import Comment, EncouragementMessage, Post, PostMedia
from .permissions import can_delete_comment, can_edit_comment
from .selectors import attach_feed_context
from .services import (
    add_comment,
    archive_post,
    create_mentions,
    delete_comment,
    notify_hashtag_followers,
    react_to,
    publish_post,
    soft_delete_post,
    update_comment,
)
from .seo import analyze_post_seo

def _save_post_hashtags(post, names):
    from taxonomy.models import Hashtag

    hashtags = [Hashtag.objects.get_or_create(name=name)[0] for name in names]
    post.hashtags.set(hashtags)


class CommentListView(ListView):
    model = Comment
    paginate_by = 20

    def get_queryset(self):
        return apply_search(
            Comment.objects.visible_to(self.request.user),
            self.request,
            ["body", "author__username"],
        )


class CommentDetailView(DetailView):
    model = Comment

    def get_queryset(self):
        return Comment.objects.visible_to(self.request.user)


comment_list = CommentListView.as_view()
comment_detail = CommentDetailView.as_view()


def _comment_target_url(comment):
    target = comment.target
    get_url = getattr(target, "get_absolute_url", None)
    if callable(get_url):
        try:
            return get_url()
        except Exception:
            pass
    return reverse("posts:comment_detail", kwargs={"pk": comment.pk})


class PostListView(ListView):
    model = Post
    paginate_by = 20

    def get_queryset(self):
        user = self.request.user
        qs = (
            Post.objects.published()
            .select_related(
                "author",
                "author__profile",
                "author__profile__professional_profile",
                "author__profile__athlete_profile",
                "suburb",
                "sport",
                "workout_session",
            )
            .prefetch_related(
                "hashtags",
                "interests",
                "tagged_users__profile",
                "media_items__media",
                "media_items__pair_with__media",
                "workout_session__entries",
            )
        )
        if user.is_authenticated:
            qs = qs.visible_to(user)
        else:
            qs = qs.filter(visibility=Post.Visibility.PUBLIC)
        post_type = self.request.GET.get("type", "")
        if post_type:
            qs = qs.filter(post_type=post_type)
        if self.request.GET.get("scope") == "mine" and user.is_authenticated:
            self._base_qs = Post.objects.filter(author=user)
            qs = self._base_qs.order_by(
                "-created_at"
            ).select_related("author", "sport", "suburb").prefetch_related(
                "hashtags", "interests", "media_items__media"
            )
            status = self.request.GET.get("status", "")
            if status in Post.Status.values:
                qs = qs.filter(status=status)
            return apply_search(qs, self.request, ["body", "topic"])
        feed = self.request.GET.get("feed", "")
        if feed == "following" and user.is_authenticated:
            from connections.models import Follow
            from django.contrib.contenttypes.models import ContentType
            from django.contrib.auth import get_user_model
            ct = ContentType.objects.get_for_model(get_user_model())
            followed_ids = Follow.objects.filter(
                user=user, content_type=ct
            ).values_list("object_id", flat=True)
            qs = qs.filter(author_id__in=list(followed_ids) + [user.pk])
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["post_types"] = Post.PostType.choices
        context["selected_type"] = self.request.GET.get("type", "")
        context["feed"] = self.request.GET.get("feed", "")
        if getattr(self, "_base_qs", None) is not None:
            context.update(
                status_tab_context(
                    self._base_qs,
                    self.request.GET.get("status", ""),
                    Post.Status.choices,
                )
            )
        context["feed_ctx"] = attach_feed_context(
            context["post_list"], self.request.user
        )
        return context


class PostDetailView(DetailView):
    model = Post

    def get_queryset(self):
        user = self.request.user
        qs = (
            Post.objects.filter(status=Post.Status.PUBLISHED)
            .select_related(
                "author",
                "author__profile",
                "author__profile__professional_profile",
                "author__profile__athlete_profile",
                "suburb",
                "sport",
                "shared_post__author__profile",
                "workout_session",
            )
            .prefetch_related(
                "hashtags",
                "interests",
                "tagged_users__profile",
                "media_items__media",
                "media_items__pair_with__media",
                "workout_session__entries",
            )
        )
        if not user.is_authenticated or not user.is_staff:
            qs = qs.exclude(status=Post.Status.REMOVED)
        if user.is_authenticated:
            qs = qs.visible_to(user)
        else:
            qs = qs.filter(visibility=Post.Visibility.PUBLIC)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.object.music_playlist_id:
            from music.models import MusicPlaylist

            context["music_playlist"] = MusicPlaylist.objects.visible_to(
                self.request.user
            ).filter(pk=self.object.music_playlist_id).first()
        else:
            context["music_playlist"] = None
        context["comment_form"] = CommentForm()
        context["reaction_form"] = ReactionForm()
        context["reaction_choices"] = REACTION_CHOICES
        context["shared_post"] = self.object.shared_post
        context["tagged_users"] = self.object.tagged_users.select_related("profile")[:10]
        comments = (
            Comment.objects.filter(object_id=self.object.pk, parent__isnull=True)
            .select_related("author")
            .prefetch_related("replies__author")
        )
        context["comments"] = comments
        context["media_items"] = self.object.media_items.select_related("media", "pair_with__media")
        context["encouragement_form"] = EncouragementForm(user=self.request.user)
        context["feed_ctx"] = attach_feed_context([self.object], self.request.user)
        if self.object.visibility == Post.Visibility.PUBLIC:
            post_schema = {
                "@context": "https://schema.org",
                "@type": "SocialMediaPosting",
                "headline": self.object.meta_title or self.object.body[:110],
                "articleBody": self.object.body,
                "url": self.request.build_absolute_uri(self.object.get_absolute_url()),
                "author": {
                    "@type": "Person",
                    "name": self.object.author.get_full_name()
                    or self.object.author.username,
                },
                "datePublished": self.object.published_at or self.object.created_at,
                "dateModified": self.object.updated_at,
            }
            description = self.object.meta_description.strip()
            if description:
                post_schema["description"] = description
            image = next(
                (
                    item.media
                    for item in context["media_items"]
                    if item.media.is_image
                ),
                None,
            )
            if image:
                image_url = self.request.build_absolute_uri(image.file.url)
                post_schema["image"] = image_url
                context["social_image_url"] = image_url
            context["structured_data"] = post_schema
        return context

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        from analytics.services import record_impression

        record_impression(
            self.object,
            user=request.user,
            surface="post_detail",
            owner=self.object.author,
            source=classify_traffic_source(
                request.META.get("HTTP_REFERER", ""), request.get_host()
            ),
        )
        return response


class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    template_name = "posts/post_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["seo_analysis"] = analyze_post_seo(
            self.object or Post(), context["form"]
        )
        return context

    def form_valid(self, form):
        status = form.cleaned_data.get("status") or Post.Status.PUBLISHED
        if status != Post.Status.DRAFT:
            from moderation.services import auto_moderate_text
            action, matches = auto_moderate_text(form.cleaned_data["body"], scope="post")
            if action == "block":
                messages.error(self.request, "This post was blocked by community safety rules.")
                return self.form_invalid(form)
        form.instance.author = self.request.user
        form.instance.status = status
        if status == Post.Status.PUBLISHED:
            form.instance.publish_at = None
            form.instance.published_at = timezone.now()
        elif status == Post.Status.SCHEDULED:
            form.instance.published_at = None
        else:
            form.instance.publish_at = None
            form.instance.published_at = None
        with transaction.atomic():
            response = super().form_valid(form)
            if form.cleaned_data.get("tagged_users"):
                self.object.tagged_users.set(form.cleaned_data["tagged_users"])
            _save_post_hashtags(
                self.object, form.cleaned_data.get("hashtags_text", [])
            )
            if self.object.status == Post.Status.PUBLISHED:
                notify_hashtag_followers(self.object)
                create_mentions(self.request.user, self.object, form.cleaned_data.get("tagged_users"))
            files = self.request.FILES.getlist("media_files") or form.cleaned_data.get("media_files") or []
            alt_texts = form.cleaned_data.get("media_alt_texts", [])
            image_index = 0
            for index, upload in enumerate(files):
                is_image = (
                    (getattr(upload, "content_type", "") or "")
                    .lower()
                    .startswith("image/")
                    or upload.name.lower().endswith(
                        (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg")
                    )
                )
                alt_text = upload.name
                if is_image:
                    if image_index < len(alt_texts) and alt_texts[image_index]:
                        alt_text = alt_texts[image_index]
                    image_index += 1
                asset = create_media_asset(self.request.user, upload, alt_text=alt_text)
                PostMedia.objects.create(post=self.object, media=asset, position=index)
        return response

    def get_success_url(self):
        if self.object.status in (Post.Status.DRAFT, Post.Status.SCHEDULED):
            return reverse_lazy("posts:content_studio")
        return self.object.get_absolute_url()

class PostUpdateView(LoginRequiredMixin, UpdateView):
    model = Post
    form_class = PostForm
    template_name = "posts/post_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_queryset(self):
        return Post.objects.filter(author=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["media_items"] = self.object.media_items.select_related("media").order_by("position")
        context["other_media"] = [m for m in context["media_items"] if m.media.is_image]
        context["seo_analysis"] = analyze_post_seo(self.object, context["form"])
        return context

    def form_valid(self, form):
        previous_status = self.object.status
        status = form.cleaned_data.get("status") or previous_status
        if status != Post.Status.DRAFT:
            from moderation.services import auto_moderate_text
            action, matches = auto_moderate_text(form.cleaned_data["body"], scope="post")
            if action == "block":
                messages.error(self.request, "This post was blocked by community safety rules.")
                return self.form_invalid(form)
        form.instance.edited_at = timezone.now()
        form.instance.status = status
        if status == Post.Status.PUBLISHED:
            form.instance.publish_at = None
            form.instance.published_at = form.instance.published_at or timezone.now()
        elif status == Post.Status.SCHEDULED:
            form.instance.published_at = None
        elif status == Post.Status.DRAFT:
            form.instance.publish_at = None
            form.instance.published_at = None
        with transaction.atomic():
            response = super().form_valid(form)
            _save_post_hashtags(
                self.object, form.cleaned_data.get("hashtags_text", [])
            )
            if form.cleaned_data.get("tagged_users") is not None:
                self.object.tagged_users.set(form.cleaned_data["tagged_users"])
            if self.object.status == Post.Status.PUBLISHED:
                if previous_status != Post.Status.PUBLISHED:
                    notify_hashtag_followers(self.object)
                create_mentions(
                    self.request.user,
                    self.object,
                    form.cleaned_data.get("tagged_users"),
                )
            files = self.request.FILES.getlist("media_files") or []
            start = self.object.media_items.count()
            alt_texts = form.cleaned_data.get("media_alt_texts", [])
            image_index = 0
            for index, upload in enumerate(files):
                is_image = (
                    (getattr(upload, "content_type", "") or "")
                    .lower()
                    .startswith("image/")
                    or upload.name.lower().endswith(
                        (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg")
                    )
                )
                alt_text = upload.name
                if is_image:
                    if image_index < len(alt_texts) and alt_texts[image_index]:
                        alt_text = alt_texts[image_index]
                    image_index += 1
                asset = create_media_asset(self.request.user, upload, alt_text=alt_text)
                PostMedia.objects.create(post=self.object, media=asset, position=start + index)
        return response

    def get_success_url(self):
        if self.object.status in (Post.Status.DRAFT, Post.Status.SCHEDULED, Post.Status.ARCHIVED):
            return reverse_lazy("posts:content_studio")
        return self.object.get_absolute_url()

class PostDeleteView(LoginRequiredMixin, DeleteView):
    model = Post
    success_url = reverse_lazy("posts:post_list")

    def get_queryset(self):
        return Post.objects.filter(author=self.request.user)

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        soft_delete_post(self.object)
        return redirect(self.get_success_url())


@login_required
def post_react(request, pk):
    post = get_object_or_404(Post.objects.visible_to(request.user), pk=pk)
    if request.method != "POST":
        return redirect(post.get_absolute_url())
    form = ReactionForm(request.POST)
    if form.is_valid():
        react_to(request.user, post, form.cleaned_data["reaction_type"])
    return redirect(post.get_absolute_url())


@login_required
def post_comment(request, pk):
    post = get_object_or_404(Post.objects.visible_to(request.user), pk=pk)
    if request.method != "POST":
        return redirect(post.get_absolute_url())
    form = CommentForm(request.POST)
    if form.is_valid():
        from moderation.services import auto_moderate_text
        action, matches = auto_moderate_text(form.cleaned_data["body"], scope="comment")
        if action == "block":
            messages.error(request, "This comment was blocked by community safety rules.")
            return redirect(post.get_absolute_url() + "#comments")
        parent = None
        parent_id = request.POST.get("parent")
        if parent_id:
            parent = get_object_or_404(
                Comment.objects.filter(object_id=post.pk), pk=parent_id
            )
        comment = add_comment(request.user, post, form.cleaned_data["body"], parent=parent)
        create_mentions(request.user, comment)
        messages.success(request, "Comment added.")
    return redirect(post.get_absolute_url() + "#comments")


@login_required
def comment_update(request, pk):
    comment = get_object_or_404(
        Comment.objects.visible_to(request.user), pk=pk
    )
    if not can_edit_comment(request.user, comment):
        raise PermissionDenied("You do not have permission to edit this comment.")
    target_url = _comment_target_url(comment)
    if request.method == "POST":
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            update_comment(comment, form.cleaned_data["body"])
            messages.success(request, "Comment updated.")
            return redirect(target_url)
    else:
        form = CommentForm(instance=comment)
    return render(
        request,
        "posts/comment_form.html",
        {"form": form, "comment": comment, "target_url": target_url},
    )


@login_required
@require_POST
def comment_delete(request, pk):
    comment = get_object_or_404(
        Comment.objects.visible_to(request.user), pk=pk
    )
    if not can_delete_comment(request.user, comment):
        raise PermissionDenied("You do not have permission to delete this comment.")
    target = comment.target
    target_url = _comment_target_url(comment)
    delete_comment(comment)
    messages.success(request, "Comment deleted.")
    if isinstance(target, Post):
        return redirect(target_url + "#comments")
    return redirect(target_url)


@login_required
@require_POST
def post_repost(request, pk):
    original = get_object_or_404(Post.objects.published().visible_to(request.user), pk=pk)
    commentary = request.POST.get("commentary", "").strip()
    from core.sanitize import sanitize_html

    body = sanitize_html(commentary) or f"Reposted {original.author.username}'s {original.get_post_type_display().lower()}"
    repost = Post.objects.create(
        author=request.user, body=body, post_type=Post.PostType.TRAINING_UPDATE,
        shared_post=original, visibility=original.visibility,
    )
    repost.mark_published()
    create_mentions(request.user, repost)
    messages.success(request, "Reposted to your feed.")
    return redirect(repost.get_absolute_url())


@login_required
def encouragement_create(request):
    form = EncouragementForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        body = form.cleaned_data["preset"] or form.cleaned_data["body"]
        from core.sanitize import sanitize_html

        body = sanitize_html(body)
        if not body.strip():
            form.add_error("body", "Write a message or pick a preset.")
        else:
            EncouragementMessage.objects.create(
                sender=request.user,
                recipient=form.cleaned_data["recipient"],
                body=body,
            )
            from notifications.services import send_notification
            send_notification(
                form.cleaned_data["recipient"], "encouragement",
                f"{request.user.username} sent you encouragement",
                actor=request.user,
            )
            messages.success(request, "Encouragement sent!")
            return redirect("posts:encouragement_inbox")
    return render(request, "posts/encouragement_form.html", {"form": form})


@login_required
def encouragement_inbox(request):
    received = EncouragementMessage.objects.filter(
        recipient=request.user
    ).select_related("sender")[:30]
    sent = EncouragementMessage.objects.filter(
        sender=request.user
    ).select_related("recipient")[:30]
    return render(
        request,
        "posts/encouragement_inbox.html",
        {"received": received, "sent": sent},
    )


@login_required
@require_POST
def post_media_delete(request, pk):
    item = get_object_or_404(
        PostMedia.objects.select_related("post"), pk=pk, post__author=request.user
    )
    post_pk = item.post_id
    item.delete()
    messages.success(request, "Media removed.")
    return redirect("posts:post_update", pk=post_pk)


@login_required
@require_POST
def post_media_pair(request, pk):
    item = get_object_or_404(
        PostMedia.objects.select_related("post"), pk=pk, post__author=request.user
    )
    pair_id = request.POST.get("pair_with")
    if pair_id:
        pair = get_object_or_404(PostMedia, pk=pair_id, post=item.post)
        item.pair_with = pair
        pair.pair_with = item
        item.save(update_fields=["pair_with"])
        pair.save(update_fields=["pair_with"])
    else:
        old = item.pair_with
        item.pair_with = None
        item.save(update_fields=["pair_with"])
        if old:
            old.pair_with = None
            old.save(update_fields=["pair_with"])
    return redirect("posts:post_update", pk=item.post_id)


post_list = PostListView.as_view()
post_detail = PostDetailView.as_view()
post_create = PostCreateView.as_view()
post_update = PostUpdateView.as_view()
post_delete = PostDeleteView.as_view()


@login_required
@require_POST
def post_autosave(request):
    post_id = request.POST.get("post_id")
    post = None
    if post_id:
        post = get_object_or_404(
            Post.objects.filter(author=request.user, status=Post.Status.DRAFT),
            pk=post_id,
        )
    elif not request.POST.get("body", "").strip():
        return JsonResponse({"error": "Enter post text before saving a draft."}, status=400)

    form = PostForm(request.POST, instance=post, user=request.user)
    if not form.is_valid():
        return JsonResponse(
            {"error": "Draft could not be saved.", "errors": form.errors.get_json_data()},
            status=400,
        )
    post = form.save(commit=False)
    post.author = request.user
    post.status = Post.Status.DRAFT
    post.publish_at = None
    post.published_at = None
    post.save()
    form.save_m2m()
    _save_post_hashtags(post, form.cleaned_data.get("hashtags_text", []))
    if form.cleaned_data.get("tagged_users") is not None:
        post.tagged_users.set(form.cleaned_data["tagged_users"])
    return JsonResponse({"post_id": post.pk, "saved_at": timezone.localtime().isoformat()})


@login_required
def post_manager(request):
    posts = Post.objects.filter(author=request.user).select_related("author")
    return render(
        request,
        "posts/content_studio.html",
        {
            "drafts": posts.filter(status=Post.Status.DRAFT).order_by("-updated_at"),
            "scheduled": posts.filter(status=Post.Status.SCHEDULED).order_by("publish_at"),
            "published": posts.filter(status=Post.Status.PUBLISHED).order_by(
                "-published_at", "-created_at"
            ),
            "archived": posts.filter(status=Post.Status.ARCHIVED).order_by("-updated_at"),
            "featured": posts.filter(
                is_featured=True, status=Post.Status.PUBLISHED
            ).order_by("-updated_at"),
        },
    )


@login_required
def post_calendar(request):
    today = timezone.localdate()
    month_value = request.GET.get("month", "")
    try:
        month_start = date.fromisoformat(f"{month_value}-01") if month_value else today.replace(day=1)
    except ValueError:
        messages.error(request, "Choose a valid calendar month.")
        month_start = today.replace(day=1)
    if month_start.day != 1:
        messages.error(request, "Choose a valid calendar month.")
        month_start = today.replace(day=1)

    next_month = (
        month_start.replace(year=month_start.year + 1, month=1)
        if month_start.month == 12
        else month_start.replace(month=month_start.month + 1)
    )
    previous_month = month_start - timedelta(days=1)
    scheduled = Post.objects.filter(
        author=request.user,
        status=Post.Status.SCHEDULED,
        publish_at__gte=timezone.make_aware(
            datetime.combine(month_start, time.min)
        ),
        publish_at__lt=timezone.make_aware(
            datetime.combine(next_month, time.min)
        ),
    ).order_by("publish_at")
    posts_by_day = {}
    for post in scheduled:
        posts_by_day.setdefault(timezone.localtime(post.publish_at).date(), []).append(post)
    weeks = [
        [
            {"date": day, "in_month": day.month == month_start.month, "posts": posts_by_day.get(day, [])}
            for day in week
        ]
        for week in calendar.Calendar().monthdatescalendar(
            month_start.year, month_start.month
        )
    ]
    return render(
        request,
        "posts/post_calendar.html",
        {
            "weeks": weeks,
            "month_label": month_start.strftime("%B %Y"),
            "previous_month": previous_month.strftime("%Y-%m"),
            "next_month": next_month.strftime("%Y-%m"),
        },
    )


@login_required
@require_POST
def post_archive_toggle(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    if post.status == Post.Status.ARCHIVED:
        post.status = Post.Status.DRAFT
        post.published_at = None
        messages.success(request, "Post restored to drafts.")
        post.save(
            update_fields=["status", "publish_at", "published_at", "updated_at"]
        )
    else:
        archive_post(post)
        messages.success(request, "Post archived.")
    return redirect("posts:content_studio")


@login_required
@require_POST
def post_feature_toggle(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    if post.status != Post.Status.PUBLISHED:
        messages.error(request, "Only published posts can be highlighted.")
        return redirect("posts:content_studio")
    post.is_featured = not post.is_featured
    post.save(update_fields=["is_featured", "updated_at"])
    messages.success(
        request, "Post highlighted on your profile." if post.is_featured else "Post removed from highlights."
    )
    return redirect("posts:content_studio")


