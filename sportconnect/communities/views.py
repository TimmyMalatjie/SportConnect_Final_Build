from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.permissions import is_staff_or_owner
from core.view_mixins import status_tab_context

from .forms import (
    CommunityAnnouncementForm,
    CommunityFilterForm,
    CommunityForm,
    CommunityResourceForm,
    CommunityTrainingPlanForm,
    DiscussionReplyForm,
    DiscussionThreadForm,
)
from .models import (
    Community,
    CommunityAnnouncement,
    CommunityMembership,
    CommunityResource,
    CommunityTrainingPlan,
    DiscussionReply,
    DiscussionThread,
)
from .permissions import (
    can_manage_community,
    can_manage_reply,
    can_manage_thread,
    can_post_in_community,
)
from .selectors import (
    get_hub_weather_snapshot,
    list_hub_athlete_spotlights,
    list_hub_routes,
    list_hub_route_safety_ratings,
    list_hub_venue_reviews,
    list_local_events,
)
from .services import (
    approve_membership,
    ban_member,
    join_community,
    leave_community,
    pin_announcement,
    post_announcement,
    remove_member,
    set_member_role,
)


def _can_moderate(community, user):
    """Owner, staff, or an active admin/moderator member."""
    if is_staff_or_owner(user, community, "owner"):
        return True
    if not user.is_authenticated:
        return False
    return community.memberships.filter(
        user=user,
        status=CommunityMembership.Status.ACTIVE,
        role__in=(
            CommunityMembership.Role.ADMIN,
            CommunityMembership.Role.MODERATOR,
        ),
    ).exists()


def _get_community_or_404(request, slug):
    return get_object_or_404(
        Community.objects.visible_to(request.user).select_related("sport"), slug=slug
    )


class CommunityListView(ListView):
    model = Community
    paginate_by = 20
    filter_form = None

    def get_queryset(self):
        if self.request.GET.get("scope") == "owned":
            base = Community.objects.filter(owner=self.request.user)
        else:
            base = Community.objects.visible_to(self.request.user)
        queryset = (
            base
            .select_related("sport", "owner")
            .annotate(
                active_member_count=Count(
                    "memberships",
                    filter=Q(memberships__status=CommunityMembership.Status.ACTIVE),
                    distinct=True,
                )
            )
        )
        self.filter_form = CommunityFilterForm(self.request.GET or None)
        if self.filter_form.is_valid():
            data = self.filter_form.cleaned_data
            if data.get("q"):
                queryset = queryset.filter(
                    Q(name__icontains=data["q"])
                    | Q(description__icontains=data["q"])
                )
            for field in ("community_type", "join_policy"):
                if data.get(field):
                    queryset = queryset.filter(**{field: data[field]})
            if data.get("sport"):
                queryset = queryset.filter(sport=data["sport"])
            if data.get("interest"):
                queryset = queryset.filter(interests=data["interest"])
            for field in ("province", "city", "suburb", "venue"):
                if data.get(field):
                    queryset = queryset.filter(**{field: data[field]})
        return queryset.order_by("name", "pk")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class CommunityDetailView(DetailView):
    model = Community

    def get_queryset(self):
        return Community.objects.visible_to(self.request.user).select_related(
            "sport", "owner", "cover_image", "province", "city", "suburb", "venue"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        community = self.object
        user = self.request.user
        context["announcements"] = community.announcements.select_related(
            "author"
        )[:10]
        context["resources"] = community.resources.select_related("media")[:20]
        context["discussion_threads"] = (
            community.discussion_threads.visible_to(user)
            .select_related("author")
            .annotate(reply_count=Count("replies", distinct=True))[:15]
        )
        context["training_plan_shares"] = (
            community.training_plans.select_related(
                "training_plan", "shared_by"
            )[:20]
        )
        context["members"] = (
            community.memberships.filter(
                status=CommunityMembership.Status.ACTIVE
            )
            .select_related("user")
            .order_by("user__username")[:12]
        )
        context["pending_count"] = community.memberships.filter(
            status=CommunityMembership.Status.PENDING
        ).count()
        context["local_events"] = list_local_events(community, user=user)
        context["athlete_spotlights"] = list_hub_athlete_spotlights(community)
        context["venue_reviews"] = list_hub_venue_reviews(community)
        context["hub_routes"] = list_hub_routes(community)
        context["route_safety_ratings"] = list_hub_route_safety_ratings(community)
        weather_snapshot = get_hub_weather_snapshot(community)
        context["weather_snapshot"] = weather_snapshot
        if weather_snapshot:
            condition = weather_snapshot.condition.lower()
            context["weather_alert"] = bool(
                weather_snapshot.alerts
            ) or any(
                word in condition
                for word in ("rain", "storm", "thunder", "hail", "snow", "wind")
            )
        context["membership"] = None
        context["is_following"] = False
        context["follower_count"] = 0
        context["can_post"] = can_post_in_community(user, community)
        context["can_moderate"] = _can_moderate(community, user)
        if context["can_moderate"]:
            for ann in context["announcements"]:
                ann.menu_actions = [
                    {
                        "label": "Unpin" if ann.is_pinned else "Pin",
                        "url": reverse(
                            "communities:communityannouncement_pin",
                            args=[community.slug, ann.pk],
                        ),
                        "method": "POST",
                    },
                    {
                        "label": "Edit",
                        "url": reverse(
                            "communities:communityannouncement_update",
                            args=[community.slug, ann.pk],
                        ),
                    },
                    {
                        "label": "Delete",
                        "url": reverse(
                            "communities:communityannouncement_delete",
                            args=[community.slug, ann.pk],
                        ),
                        "method": "POST",
                        "danger": True,
                        "confirm": "Delete this announcement?",
                    },
                ]
        if user.is_authenticated:
            context["membership"] = community.memberships.filter(
                user=user, status=CommunityMembership.Status.ACTIVE
            ).first()
            from connections.models import Follow
            from django.contrib.contenttypes.models import ContentType

            ct = ContentType.objects.get_for_model(Community)
            context["is_following"] = Follow.objects.filter(
                user=user, content_type=ct, object_id=community.pk
            ).exists()
            context["follower_count"] = Follow.objects.filter(
                content_type=ct, object_id=community.pk
            ).count()
        return context


class _OwnerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return is_staff_or_owner(self.request.user, self.get_object(), "owner")


def _community_moderator_required(request, community):
    if not _can_moderate(community, request.user):
        raise PermissionDenied("You must be a community moderator")


class _CommunityModeratorRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        community = get_object_or_404(Community, slug=self.kwargs["slug"])
        return _can_moderate(community, self.request.user)


class _ThreadManagerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        _, thread = _get_thread_or_404(
            self.request, self.kwargs["slug"], self.kwargs["pk"]
        )
        return can_manage_thread(self.request.user, thread)


def _apply_venue_geo(instance):
    if instance.venue_id and not instance.latitude:
        venue = instance.venue
        instance.latitude = venue.latitude
        instance.longitude = venue.longitude
        if not instance.place_name:
            instance.place_name = venue.place_name or venue.name
    return instance


class CommunityCreateView(LoginRequiredMixin, CreateView):
    model = Community
    form_class = CommunityForm

    def form_valid(self, form):
        form.instance.owner = self.request.user
        _apply_venue_geo(form.instance)
        return super().form_valid(form)


class CommunityUpdateView(_OwnerRequiredMixin, UpdateView):
    model = Community
    form_class = CommunityForm

    def form_valid(self, form):
        _apply_venue_geo(form.instance)
        return super().form_valid(form)


class CommunityDeleteView(_OwnerRequiredMixin, DeleteView):
    model = Community
    success_url = reverse_lazy("communities:community_list")


@login_required
def community_join(request, slug):
    community = _get_community_or_404(request, slug)
    if request.method == "POST":
        join_community(request.user, community)
        messages.success(request, f"Join request sent for {community.name}.")
    return redirect(community.get_absolute_url())


@login_required
def community_leave(request, slug):
    community = _get_community_or_404(request, slug)
    if request.method == "POST":
        leave_community(request.user, community)
        messages.success(request, f"You left {community.name}.")
    return redirect(community.get_absolute_url())


@login_required
def community_chat(request, slug):
    from messaging.services import get_or_create_community_conversation

    community = _get_community_or_404(request, slug)
    try:
        conversation = get_or_create_community_conversation(
            community, request.user
        )
    except PermissionError:
        messages.error(request, "Only community members can join the chat.")
        return redirect(community.get_absolute_url())
    return redirect(conversation.get_absolute_url())


@login_required
def community_follow(request, slug):
    community = _get_community_or_404(request, slug)
    from connections.services import follow_target

    follow_target(request.user, community)
    messages.success(request, f"You are now following {community.name}.")
    return redirect(community.get_absolute_url())


@login_required
def community_unfollow(request, slug):
    community = _get_community_or_404(request, slug)
    from connections.services import unfollow_target

    unfollow_target(request.user, community)
    messages.success(request, f"You unfollowed {community.name}.")
    return redirect(community.get_absolute_url())


community_list = CommunityListView.as_view()
community_detail = CommunityDetailView.as_view()
community_create = CommunityCreateView.as_view()
community_update = CommunityUpdateView.as_view()
community_delete = CommunityDeleteView.as_view()


# ── Member directory ─────────────────────────────────────────────────────────


@login_required
def communitymembership_list(request, slug):
    community = _get_community_or_404(request, slug)
    memberships = community.memberships.select_related("user").order_by(
        "status", "user__username"
    )
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    role = request.GET.get("role", "")
    base_qs = community.memberships.all()
    if q:
        memberships = memberships.filter(user__username__icontains=q)
    if status in CommunityMembership.Status.values:
        memberships = memberships.filter(status=status)
    if role in CommunityMembership.Role.values:
        memberships = memberships.filter(role=role)
    return render(
        request,
        "communities/communitymembership_list.html",
        {
            "community": community,
            "membership_list": memberships,
            "q": q,
            "status": status,
            "role": role,
            "status_choices": CommunityMembership.Status.choices,
            "role_choices": CommunityMembership.Role.choices,
            **status_tab_context(
                base_qs, status, CommunityMembership.Status.choices
            ),
            "can_moderate": _can_moderate(community, request.user),
        },
    )


@login_required
@require_POST
def communitymembership_update(request, slug, pk):
    community = get_object_or_404(Community, slug=slug)
    _community_moderator_required(request, community)
    membership = get_object_or_404(
        CommunityMembership, pk=pk, community=community
    )
    action = request.POST.get("action")
    if action == "approve":
        approve_membership(membership)
        messages.success(request, f"Approved {membership.user}.")
    elif action == "activate":
        membership.status = CommunityMembership.Status.ACTIVE
        if not membership.joined_on:
            membership.joined_on = timezone.localdate()
        membership.save(update_fields=["status", "joined_on", "updated_at"])
        community.member_count = community.memberships.filter(
            status=CommunityMembership.Status.ACTIVE
        ).count()
        community.save(update_fields=["member_count", "updated_at"])
        messages.success(request, f"Activated {membership.user}.")
    elif action == "ban":
        ban_member(membership, banned_by=request.user)
        community.member_count = community.memberships.filter(
            status=CommunityMembership.Status.ACTIVE
        ).count()
        community.save(update_fields=["member_count", "updated_at"])
        messages.success(request, f"Banned {membership.user}.")
    elif action == "remove":
        remove_member(membership, removed_by=request.user)
        community.member_count = community.memberships.filter(
            status=CommunityMembership.Status.ACTIVE
        ).count()
        community.save(update_fields=["member_count", "updated_at"])
        messages.success(request, f"Removed {membership.user}.")
    else:
        messages.error(request, "Unknown action.")
    return redirect("communities:communitymembership_list", slug=slug)


@login_required
@require_POST
def communitymembership_role(request, slug, pk):
    community = get_object_or_404(Community, slug=slug)
    _community_moderator_required(request, community)
    membership = get_object_or_404(
        CommunityMembership, pk=pk, community=community
    )
    if membership.user_id == community.owner_id or membership.user_id == request.user.pk:
        messages.error(request, "You cannot change this member's role.")
        return redirect("communities:communitymembership_list", slug=slug)
    role = request.POST.get("role", "")
    if role not in CommunityMembership.Role.values:
        messages.error(request, "Invalid role.")
        return redirect("communities:communitymembership_list", slug=slug)
    if role == CommunityMembership.Role.ADMIN and not (
        community.owner_id == request.user.pk
        or community.memberships.filter(
            user=request.user,
            status=CommunityMembership.Status.ACTIVE,
            role=CommunityMembership.Role.ADMIN,
        ).exists()
    ):
        messages.error(request, "Only owners and admins can grant the admin role.")
        return redirect("communities:communitymembership_list", slug=slug)
    set_member_role(membership, role, changed_by=request.user)
    messages.success(request, f"{membership.user} is now {membership.get_role_display()}.")
    return redirect("communities:communitymembership_list", slug=slug)


@login_required
def community_manage(request, slug):
    community = get_object_or_404(Community.objects.select_related("owner", "sport"), slug=slug)
    if not _can_moderate(community, request.user):
        messages.error(request, "Permission denied.")
        return redirect(community.get_absolute_url())
    pending_memberships = community.memberships.filter(
        status=CommunityMembership.Status.PENDING
    ).select_related("user").order_by("created_at")[:20]
    recent_threads = (
        community.discussion_threads.select_related("author")
        .annotate(reply_count=Count("replies", distinct=True))
        .order_by("-created_at")[:10]
    )
    context = {
        "community": community,
        "pending_memberships": pending_memberships,
        "pending_count": community.memberships.filter(
            status=CommunityMembership.Status.PENDING
        ).count(),
        "active_member_count": community.memberships.filter(
            status=CommunityMembership.Status.ACTIVE
        ).count(),
        "banned_count": community.memberships.filter(
            status=CommunityMembership.Status.BANNED
        ).count(),
        "recent_threads": recent_threads,
        "announcements": community.announcements.select_related("author")[:5],
        "resources": community.resources.select_related("media")[:10],
        "moderators": community.memberships.filter(
            status=CommunityMembership.Status.ACTIVE,
            role__in=(CommunityMembership.Role.ADMIN, CommunityMembership.Role.MODERATOR),
        ).select_related("user")[:20],
    }
    return render(request, "communities/community_manage.html", context)


# ── Announcements ────────────────────────────────────────────────────────────


@login_required
def communityannouncement_create(request, slug):
    community = _get_community_or_404(request, slug)
    _community_moderator_required(request, community)
    if request.method == "POST":
        form = CommunityAnnouncementForm(request.POST)
        if form.is_valid():
            post_announcement(
                community,
                request.user,
                title=form.cleaned_data["title"],
                body=form.cleaned_data["body"],
                pin=form.cleaned_data.get("is_pinned", False),
            )
            messages.success(request, "Announcement posted.")
            return redirect(community.get_absolute_url())
    else:
        form = CommunityAnnouncementForm()
    return render(
        request,
        "communities/communityannouncement_form.html",
        {"community": community, "form": form},
    )


@login_required
def communityannouncement_update(request, slug, pk):
    community = _get_community_or_404(request, slug)
    _community_moderator_required(request, community)
    announcement = get_object_or_404(
        CommunityAnnouncement, pk=pk, community=community
    )
    if request.method == "POST":
        form = CommunityAnnouncementForm(request.POST, instance=announcement)
        if form.is_valid():
            form.save()
            messages.success(request, "Announcement updated.")
            return redirect(community.get_absolute_url())
    else:
        form = CommunityAnnouncementForm(instance=announcement)
    return render(
        request,
        "communities/communityannouncement_form.html",
        {"community": community, "form": form, "announcement": announcement},
    )


class CommunityAnnouncementDeleteView(_CommunityModeratorRequiredMixin, DeleteView):
    model = CommunityAnnouncement
    template_name = "communities/communityannouncement_confirm_delete.html"
    context_object_name = "announcement"

    def get_queryset(self):
        return CommunityAnnouncement.objects.filter(
            community__slug=self.kwargs["slug"]
        ).select_related("community", "author")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["community"] = self.object.community
        return context

    def get_success_url(self):
        return reverse_lazy(
            "communities:community_detail",
            kwargs={"slug": self.kwargs["slug"]},
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Announcement deleted.")
        return response


communityannouncement_delete = CommunityAnnouncementDeleteView.as_view()


@login_required
@require_POST
def communityannouncement_pin(request, slug, pk):
    community = _get_community_or_404(request, slug)
    _community_moderator_required(request, community)
    announcement = get_object_or_404(
        CommunityAnnouncement, pk=pk, community=community
    )
    pin_announcement(announcement, pin=not announcement.is_pinned)
    messages.success(
        request,
        "Announcement pinned." if announcement.is_pinned else "Announcement unpinned.",
    )
    return redirect(community.get_absolute_url())


# ── Resources ────────────────────────────────────────────────────────────────


@login_required
def communityresource_create(request, slug):
    community = _get_community_or_404(request, slug)
    _community_moderator_required(request, community)
    if request.method == "POST":
        form = CommunityResourceForm(request.POST)
        if form.is_valid():
            resource = form.save(commit=False)
            resource.community = community
            resource.save()
            messages.success(request, "Resource added.")
            return redirect(community.get_absolute_url())
    else:
        form = CommunityResourceForm()
    return render(
        request,
        "communities/communityresource_form.html",
        {"community": community, "form": form},
    )


@login_required
def communityresource_update(request, slug, pk):
    community = _get_community_or_404(request, slug)
    _community_moderator_required(request, community)
    resource = get_object_or_404(
        CommunityResource, pk=pk, community=community
    )
    if request.method == "POST":
        form = CommunityResourceForm(request.POST, instance=resource)
        if form.is_valid():
            form.save()
            messages.success(request, "Resource updated.")
            return redirect(community.get_absolute_url())
    else:
        form = CommunityResourceForm(instance=resource)
    return render(
        request,
        "communities/communityresource_form.html",
        {"community": community, "form": form, "resource": resource},
    )


class CommunityResourceDeleteView(_CommunityModeratorRequiredMixin, DeleteView):
    model = CommunityResource
    template_name = "communities/communityresource_confirm_delete.html"
    context_object_name = "resource"

    def get_queryset(self):
        return CommunityResource.objects.filter(
            community__slug=self.kwargs["slug"]
        ).select_related("community")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["community"] = self.object.community
        return context

    def get_success_url(self):
        return reverse_lazy(
            "communities:community_detail",
            kwargs={"slug": self.kwargs["slug"]},
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Resource deleted.")
        return response


communityresource_delete = CommunityResourceDeleteView.as_view()


# ── Discussion threads and replies ───────────────────────────────────────────


def _get_thread_or_404(request, slug, pk):
    community = _get_community_or_404(request, slug)
    thread = get_object_or_404(
        DiscussionThread.objects.visible_to(request.user)
        .select_related("community", "author"),
        pk=pk,
        community=community,
    )
    return community, thread


@login_required
def discussionthread_create(request, slug):
    community = _get_community_or_404(request, slug)
    if not can_post_in_community(request.user, community):
        raise PermissionDenied("You must be a community member to post")
    if request.method == "POST":
        form = DiscussionThreadForm(request.POST)
        if form.is_valid():
            thread = form.save(commit=False)
            thread.community = community
            thread.author = request.user
            thread.save()
            messages.success(request, "Thread created.")
            return redirect(
                "communities:discussionthread_detail",
                slug=slug,
                pk=thread.pk,
            )
    else:
        form = DiscussionThreadForm()
    return render(
        request,
        "communities/discussionthread_form.html",
        {"community": community, "form": form},
    )


@login_required
def discussionthread_detail(request, slug, pk):
    community, thread = _get_thread_or_404(request, slug, pk)
    replies = thread.replies.select_related("author")
    reply_form = None
    if can_post_in_community(request.user, community) and not thread.is_locked:
        if request.method == "POST":
            reply_form = DiscussionReplyForm(request.POST)
            if reply_form.is_valid():
                reply = reply_form.save(commit=False)
                reply.thread = thread
                reply.author = request.user
                reply.save()
                return redirect(
                    "communities:discussionthread_detail", slug=slug, pk=pk
                )
        else:
            reply_form = DiscussionReplyForm()
    return render(
        request,
        "communities/discussionthread_detail.html",
        {
            "community": community,
            "thread": thread,
            "replies": replies,
            "reply_form": reply_form,
            "can_manage_thread": can_manage_thread(request.user, thread),
            "can_moderate": _can_moderate(community, request.user),
            "can_post": can_post_in_community(request.user, community),
        },
    )


@login_required
def discussionthread_update(request, slug, pk):
    community, thread = _get_thread_or_404(request, slug, pk)
    if not can_manage_thread(request.user, thread):
        raise PermissionDenied("You cannot edit this thread")
    if request.method == "POST":
        form = DiscussionThreadForm(request.POST, instance=thread)
        if form.is_valid():
            form.save()
            messages.success(request, "Thread updated.")
            return redirect(
                "communities:discussionthread_detail", slug=slug, pk=pk
            )
    else:
        form = DiscussionThreadForm(instance=thread)
    return render(
        request,
        "communities/discussionthread_form.html",
        {"community": community, "form": form, "thread": thread},
    )


class DiscussionThreadDeleteView(_ThreadManagerRequiredMixin, DeleteView):
    model = DiscussionThread
    template_name = "communities/discussionthread_confirm_delete.html"
    context_object_name = "thread"

    def get_queryset(self):
        return DiscussionThread.objects.filter(
            community__slug=self.kwargs["slug"]
        ).select_related("community", "author")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["community"] = self.object.community
        return context

    def get_success_url(self):
        return reverse_lazy(
            "communities:community_detail",
            kwargs={"slug": self.kwargs["slug"]},
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Thread deleted.")
        return response


discussionthread_delete = DiscussionThreadDeleteView.as_view()


@login_required
@require_POST
def discussionthread_pin(request, slug, pk):
    community, thread = _get_thread_or_404(request, slug, pk)
    _community_moderator_required(request, community)
    thread.is_pinned = not thread.is_pinned
    thread.save(update_fields=["is_pinned", "updated_at"])
    messages.success(
        request,
        "Thread pinned." if thread.is_pinned else "Thread unpinned.",
    )
    return redirect("communities:discussionthread_detail", slug=slug, pk=pk)


@login_required
@require_POST
def discussionthread_lock(request, slug, pk):
    community, thread = _get_thread_or_404(request, slug, pk)
    _community_moderator_required(request, community)
    thread.is_locked = not thread.is_locked
    thread.save(update_fields=["is_locked", "updated_at"])
    messages.success(
        request,
        "Thread locked." if thread.is_locked else "Thread unlocked.",
    )
    return redirect("communities:discussionthread_detail", slug=slug, pk=pk)


# ── Replies ──────────────────────────────────────────────────────────────────


@login_required
def discussionreply_update(request, slug, pk):
    community = _get_community_or_404(request, slug)
    reply = get_object_or_404(
        DiscussionReply.objects.select_related("thread__community", "author"),
        pk=pk,
        thread__community=community,
    )
    if not can_manage_reply(request.user, reply):
        raise PermissionDenied("You cannot edit this reply")
    if request.method == "POST":
        form = DiscussionReplyForm(request.POST, instance=reply)
        if form.is_valid():
            reply = form.save(commit=False)
            reply.edited_at = timezone.now()
            reply.save()
            messages.success(request, "Reply updated.")
            return redirect(
                "communities:discussionthread_detail",
                slug=slug,
                pk=reply.thread_id,
            )
    else:
        form = DiscussionReplyForm(instance=reply)
    return render(
        request,
        "communities/discussionreply_form.html",
        {
            "community": community,
            "form": form,
            "reply": reply,
            "thread": reply.thread,
        },
    )


@login_required
@require_POST
def discussionreply_delete(request, slug, pk):
    community = _get_community_or_404(request, slug)
    reply = get_object_or_404(
        DiscussionReply, pk=pk, thread__community=community
    )
    if not can_manage_reply(request.user, reply):
        raise PermissionDenied("You cannot delete this reply")
    thread_pk = reply.thread_id
    reply.delete()
    messages.success(request, "Reply deleted.")
    return redirect(
        "communities:discussionthread_detail", slug=slug, pk=thread_pk
    )


# ── Shared training plans ────────────────────────────────────────────────────


@login_required
def communitytrainingplan_create(request, slug):
    community = _get_community_or_404(request, slug)
    if not can_post_in_community(request.user, community):
        raise PermissionDenied("You must be a community member to share")
    if request.method == "POST":
        form = CommunityTrainingPlanForm(request.user, request.POST)
        if form.is_valid():
            share, created = CommunityTrainingPlan.objects.get_or_create(
                community=community,
                training_plan=form.cleaned_data["training_plan"],
                defaults={
                    "shared_by": request.user,
                    "description": form.cleaned_data.get("description", ""),
                },
            )
            if not created:
                share.description = form.cleaned_data.get("description", "")
                share.save(update_fields=["description", "updated_at"])
            messages.success(request, "Training plan shared.")
            return redirect(community.get_absolute_url())
    else:
        form = CommunityTrainingPlanForm(request.user)
    return render(
        request,
        "communities/communitytrainingplan_form.html",
        {"community": community, "form": form},
    )


@login_required
@require_POST
def communitytrainingplan_delete(request, slug, pk):
    community = _get_community_or_404(request, slug)
    share = get_object_or_404(
        CommunityTrainingPlan, pk=pk, community=community
    )
    if share.shared_by_id != request.user.pk and not _can_moderate(
        community, request.user
    ):
        raise PermissionDenied("You cannot remove this shared plan")
    share.delete()
    messages.success(request, "Training plan removed.")
    return redirect(community.get_absolute_url())
