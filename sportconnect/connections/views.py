from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Prefetch, Q
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.permissions import is_staff_or_owner
from core.view_mixins import status_tab_context

from . import services
from .forms import ConnectionFilterForm, MutedKeywordForm, TrainingCircleForm
from .selectors import counterparty_name_q, list_connections_for_user
from .models import (
    CollaborationRequest,
    Connection,
    ConnectionRequest,
    MentorshipPairing,
    MutedKeyword,
    TrainingCircle,
    TrainingCircleMember,
    TrainingPartnerRequest,
)

User = get_user_model()


class _CircleOwnerMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return is_staff_or_owner(self.request.user, self.get_object(), "owner")


class TrainingCircleListView(LoginRequiredMixin, ListView):
    model = TrainingCircle
    paginate_by = 20

    def get_queryset(self):
        queryset = (
            TrainingCircle.objects.visible_to(self.request.user)
            .select_related("owner", "sport")
            .prefetch_related(
                Prefetch(
                    "members",
                    queryset=TrainingCircleMember.objects.filter(
                        status=TrainingCircleMember.Status.ACTIVE
                    ).select_related("user__profile"),
                    to_attr="active_member_rows",
                )
            )
        )
        q = self.request.GET.get("q", "").strip()
        if q:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(name__icontains=q)
                | Q(description__icontains=q)
                | Q(focus_area__icontains=q)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        my_ids = set(
            TrainingCircleMember.objects.filter(
                user=self.request.user,
                status=TrainingCircleMember.Status.ACTIVE,
            ).values_list("circle_id", flat=True)
        )
        context["my_circle_ids"] = my_ids
        context["my_pending_circle_ids"] = set(
            TrainingCircleMember.objects.filter(
                user=self.request.user,
                status=TrainingCircleMember.Status.PENDING,
            ).values_list("circle_id", flat=True)
        )
        return context


class TrainingCircleDetailView(LoginRequiredMixin, DetailView):
    model = TrainingCircle

    def get_queryset(self):
        return TrainingCircle.objects.visible_to(self.request.user).select_related("owner")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["members"] = (
            self.object.members.filter(status=TrainingCircleMember.Status.ACTIVE)
            .select_related("user__profile")[:50]
        )
        context["pending_members"] = (
            self.object.members.filter(status=TrainingCircleMember.Status.PENDING)
            .select_related("user")
        ) if self.request.user == self.object.owner or self.request.user.is_staff else []
        context["my_membership"] = self.object.members.filter(
            user=self.request.user
        ).first()
        context["can_manage"] = (
            self.request.user == self.object.owner or self.request.user.is_staff
        )
        return context


class TrainingCircleCreateView(LoginRequiredMixin, CreateView):
    model = TrainingCircle
    form_class = TrainingCircleForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.owner = self.request.user
        with transaction.atomic():
            response = super().form_valid(form)
            TrainingCircleMember.objects.get_or_create(
                circle=self.object,
                user=self.request.user,
                defaults={
                    "status": TrainingCircleMember.Status.ACTIVE,
                    "role": TrainingCircleMember.Role.ADMIN,
                    "joined_on": timezone.localdate(),
                },
            )
            self.object.member_count = 1
            self.object.save(update_fields=["member_count", "updated_at"])
        messages.success(self.request, "Training circle created.")
        return response


class TrainingCircleUpdateView(_CircleOwnerMixin, UpdateView):
    model = TrainingCircle
    form_class = TrainingCircleForm


class TrainingCircleDeleteView(_CircleOwnerMixin, DeleteView):
    model = TrainingCircle
    success_url = reverse_lazy("connections:trainingcircle_list")


trainingcircle_list = TrainingCircleListView.as_view()
trainingcircle_detail = TrainingCircleDetailView.as_view()
trainingcircle_create = TrainingCircleCreateView.as_view()
trainingcircle_update = TrainingCircleUpdateView.as_view()
trainingcircle_delete = TrainingCircleDeleteView.as_view()


@login_required
@require_POST
def trainingcircle_join(request, slug):
    circle = get_object_or_404(
        TrainingCircle.objects.visible_to(request.user), slug=slug
    )
    if circle.owner == request.user:
        messages.error(request, "You already own this circle.")
        return redirect(circle.get_absolute_url())
    if circle.join_policy == TrainingCircle.JoinPolicy.INVITE_ONLY:
        messages.error(request, "This circle is invite-only.")
        return redirect(circle.get_absolute_url())
    member_status = (
        TrainingCircleMember.Status.PENDING
        if circle.join_policy == TrainingCircle.JoinPolicy.REQUEST
        else TrainingCircleMember.Status.ACTIVE
    )
    TrainingCircleMember.objects.update_or_create(
        circle=circle,
        user=request.user,
        defaults={
            "status": member_status,
            "role": TrainingCircleMember.Role.MEMBER,
            "joined_on": timezone.localdate(),
        },
    )
    circle.member_count = circle.members.filter(
        status=TrainingCircleMember.Status.ACTIVE
    ).count()
    circle.save(update_fields=["member_count", "updated_at"])
    if member_status == TrainingCircleMember.Status.PENDING:
        messages.success(request, f"Join request sent for {circle.name}.")
    else:
        messages.success(request, f"You joined {circle.name}.")
    return redirect(circle.get_absolute_url())


@login_required
@require_POST
def trainingcircle_leave(request, slug):
    circle = get_object_or_404(
        TrainingCircle.objects.visible_to(request.user), slug=slug
    )
    TrainingCircleMember.objects.filter(circle=circle, user=request.user).delete()
    circle.member_count = max(circle.member_count - 1, 0)
    circle.save(update_fields=["member_count", "updated_at"])
    messages.success(request, f"You left {circle.name}.")
    return redirect(circle.get_absolute_url())


@login_required
@require_POST
def trainingcircle_member_remove(request, slug, user_id):
    circle = get_object_or_404(TrainingCircle, slug=slug)
    if request.user != circle.owner and not request.user.is_staff:
        messages.error(request, "Only the owner can remove members.")
        return redirect(circle.get_absolute_url())
    member = get_object_or_404(
        TrainingCircleMember, circle=circle, user_id=user_id
    )
    member.status = TrainingCircleMember.Status.REMOVED
    member.save(update_fields=["status", "updated_at"])
    circle.member_count = circle.members.filter(
        status=TrainingCircleMember.Status.ACTIVE
    ).count()
    circle.save(update_fields=["member_count", "updated_at"])
    messages.success(request, "Member removed.")
    return redirect(circle.get_absolute_url())


@login_required
@require_POST
def trainingcircle_member_approve(request, slug, user_id):
    circle = get_object_or_404(TrainingCircle, slug=slug)
    if request.user != circle.owner and not request.user.is_staff:
        messages.error(request, "Only the owner can approve members.")
        return redirect(circle.get_absolute_url())
    member = get_object_or_404(
        TrainingCircleMember,
        circle=circle,
        user_id=user_id,
        status=TrainingCircleMember.Status.PENDING,
    )
    member.status = TrainingCircleMember.Status.ACTIVE
    member.joined_on = timezone.localdate()
    member.save(update_fields=["status", "joined_on", "updated_at"])
    circle.member_count = circle.members.filter(
        status=TrainingCircleMember.Status.ACTIVE
    ).count()
    circle.save(update_fields=["member_count", "updated_at"])
    messages.success(request, "Join request approved.")
    return redirect(circle.get_absolute_url())


class ConnectionListView(LoginRequiredMixin, ListView):
    model = Connection
    template_name = "connections/connection_list.html"
    context_object_name = "connection_list"
    paginate_by = 20

    def get_queryset(self):
        self.filter_form = ConnectionFilterForm(self.request.GET or None)
        data = self.filter_form.cleaned_data if self.filter_form.is_valid() else {}
        return list_connections_for_user(
            self.request.user,
            q=data.get("q"),
            sport=data.get("sport"),
            location=data.get("location"),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


connection_list = ConnectionListView.as_view()


@login_required
def purpose(request):
    purpose_type = request.GET.get("purpose", "")
    sport_id = request.GET.get("sport", "")
    location = request.GET.get("location", "").strip()
    q = request.GET.get("q", "").strip()

    from profiles.models import Profile
    profiles = Profile.objects.select_related(
        "user", "athlete_profile", "athlete_profile__sport", "professional_profile"
    ).exclude(user=request.user)

    if q:
        profiles = profiles.filter(
            Q(user__username__icontains=q)
            | Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(bio__icontains=q)
            | Q(specializations__name__icontains=q)
        ).distinct()
    if sport_id:
        profiles = profiles.filter(athlete_profile__sport_id=sport_id)
    if location:
        profiles = profiles.filter(location__icontains=location)

    training_partners = list(
        profiles.filter(athlete_profile__isnull=False)
        .order_by("user__username")[:12]
    )
    specialists = list(
        profiles.filter(professional_profile__isnull=False)
        .order_by("user__username")[:12]
    )
    mentors = list(
        profiles.filter(
            professional_profile__professional_type__in=[
                "coach", "personal_trainer", "nutritionist"
            ]
        ).order_by("user__username")[:12]
    )
    from profiles.location_privacy import mark_profile_location_visibility

    mark_profile_location_visibility(
        training_partners + specialists + mentors, request.user
    )
    if location:
        training_partners = [
            profile for profile in training_partners if profile.show_location
        ]
        specialists = [
            profile for profile in specialists if profile.show_location
        ]
        mentors = [
            profile for profile in mentors if profile.show_location
        ]

    from recruitment.models import RecruitmentPost
    recruitment_posts = RecruitmentPost.objects.filter(
        status=RecruitmentPost.Status.ACTIVE
    ).select_related("team", "trial_venue").order_by("-created_at")
    if q:
        recruitment_posts = recruitment_posts.filter(
            Q(title__icontains=q) | Q(description__icontains=q)
        )
    recruitment_posts = recruitment_posts[:12]

    from marketing.models import Sponsor, Sponsorship
    sponsors = Sponsor.objects.filter(is_active=True).order_by("name")[:12]
    sponsorships = Sponsorship.objects.filter(
        status=Sponsorship.Status.ACTIVE
    ).select_related("sponsor").order_by("-created_at")[:12]

    from organizations.models import Organization
    organizations = Organization.objects.filter(
        organization_type__in=[
            Organization.OrganizationType.BRAND,
            Organization.OrganizationType.GYM,
            Organization.OrganizationType.CLINIC,
            Organization.OrganizationType.MEDIA_OUTLET,
        ]
    ).select_related("owner", "province").order_by("name")[:12]

    collaboration_requests = CollaborationRequest.objects.filter(
        Q(requester=request.user) | Q(recipient=request.user)
    ).select_related("requester", "recipient").order_by("-created_at")[:20]

    from taxonomy.models import Sport
    sports = Sport.objects.order_by("name")

    return render(
        request,
        "connections/purpose.html",
        {
            "purpose_type": purpose_type,
            "location": location,
            "sport_id": sport_id,
            "q": q,
            "training_partners": training_partners,
            "specialists": specialists,
            "mentors": mentors,
            "recruitment_posts": recruitment_posts,
            "sponsors": sponsors,
            "sponsorships": sponsorships,
            "organizations": organizations,
            "collaboration_requests": collaboration_requests,
            "sports": sports,
        },
    )


class ConnectionRequestListView(LoginRequiredMixin, ListView):
    model = ConnectionRequest
    template_name = "connections/connectionrequest_list.html"
    context_object_name = "connectionrequest_list"
    paginate_by = 20

    def get_queryset(self):
        qs = (
            ConnectionRequest.objects.filter(
                Q(sender=self.request.user) | Q(recipient=self.request.user)
            )
            .select_related("sender", "recipient")
        )
        self._base_qs = qs
        status = self.request.GET.get("status", "")
        if status in ConnectionRequest.Status.values:
            qs = qs.filter(status=status)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(counterparty_name_q(q, "sender", "recipient"))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                ConnectionRequest.Status.choices,
            )
        )
        return context


class TrainingPartnerRequestListView(LoginRequiredMixin, ListView):
    model = TrainingPartnerRequest
    template_name = "connections/trainingpartnerrequest_list.html"
    context_object_name = "trainingpartnerrequest_list"
    paginate_by = 20

    def get_queryset(self):
        qs = TrainingPartnerRequest.objects.filter(
            Q(requester=self.request.user) | Q(recipient=self.request.user)
        ).select_related("requester", "recipient")
        self._base_qs = qs
        status = self.request.GET.get("status", "")
        if status in TrainingPartnerRequest.Status.values:
            qs = qs.filter(status=status)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(counterparty_name_q(q, "requester", "recipient"))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                TrainingPartnerRequest.Status.choices,
            )
        )
        return context


class MentorshipPairingListView(LoginRequiredMixin, ListView):
    model = MentorshipPairing
    template_name = "connections/mentorshippairing_list.html"
    context_object_name = "mentorshippairing_list"
    paginate_by = 20

    def get_queryset(self):
        qs = MentorshipPairing.objects.filter(
            Q(mentor=self.request.user) | Q(mentee=self.request.user)
        ).select_related("mentor", "mentee")
        self._base_qs = qs
        status = self.request.GET.get("status", "")
        if status in MentorshipPairing.Status.values:
            qs = qs.filter(status=status)
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(counterparty_name_q(q, "mentor", "mentee"))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                MentorshipPairing.Status.choices,
            )
        )
        return context


@login_required
@require_POST
def connectionrequest_create(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    request_obj = services.send_connection_request(
        request.user, target, message=request.POST.get("message", "")
    )
    if request_obj is None:
        messages.error(request, "Unable to send a connection request to this user.")
    else:
        messages.success(request, "Connection request sent.")
    return redirect("profiles:profile_detail", slug=target.profile.slug)


@login_required
@require_POST
def connectionrequest_respond(request, pk, action):
    request_obj = get_object_or_404(ConnectionRequest, pk=pk)
    if action == "accept" and request_obj.recipient == request.user:
        services.accept_connection_request(request_obj)
        messages.success(request, "Connection request accepted.")
    elif action == "decline" and request_obj.recipient == request.user:
        services.decline_connection_request(request_obj)
        messages.success(request, "Connection request declined.")
    elif action == "cancel" and request_obj.sender == request.user:
        request_obj.status = ConnectionRequest.Status.CANCELLED
        request_obj.save(update_fields=["status", "updated_at"])
        messages.success(request, "Connection request cancelled.")
    else:
        messages.error(request, "You cannot respond to this request.")
    return redirect("connections:connectionrequest_list")


@login_required
@require_POST
def user_follow(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    if target != request.user:
        services.follow_target(request.user, target)
    next_url = request.POST.get("next") or ""
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect("profiles:profile_detail", slug=target.profile.slug)


@login_required
@require_POST
def user_unfollow(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    services.unfollow_target(request.user, target)
    next_url = request.POST.get("next") or ""
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect("profiles:profile_detail", slug=target.profile.slug)


@login_required
@require_POST
def user_block(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    if target != request.user:
        services.block_user(request.user, target)
        messages.success(request, f"You have blocked {target.username}.")
    return redirect("profiles:profile_detail", slug=target.profile.slug)


@login_required
@require_POST
def user_unblock(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    services.unblock_user(request.user, target)
    return redirect("connections:user_blocked_list")


@login_required
@require_POST
def user_mute(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    if target != request.user:
        services.mute_user(request.user, target)
    return redirect("profiles:profile_detail", slug=target.profile.slug)


@login_required
@require_POST
def user_unmute(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    services.unmute_user(request.user, target)
    return redirect("connections:user_muted_list")


@login_required
def user_blocked_list(request):
    from .models import Block

    blocked = Block.objects.filter(blocker=request.user).select_related("blocked")
    q = request.GET.get("q", "").strip()
    if q:
        blocked = blocked.filter(blocked__username__icontains=q)
    return render(
        request, "connections/user_blocked_list.html", {"blocked_list": blocked}
    )


@login_required
def user_muted_list(request):
    from .models import Mute

    muted = Mute.objects.filter(user=request.user).select_related("muted")
    q = request.GET.get("q", "").strip()
    if q:
        muted = muted.filter(muted__username__icontains=q)
    return render(
        request, "connections/user_muted_list.html", {"muted_list": muted}
    )


@login_required
def mutedkeyword_list(request):
    keywords = MutedKeyword.objects.filter(user=request.user)
    q = request.GET.get("q", "").strip()
    if q:
        keywords = keywords.filter(keyword__icontains=q)
    return render(
        request,
        "connections/mutedkeyword_list.html",
        {"keyword_list": keywords, "form": MutedKeywordForm()},
    )


@login_required
def mutedkeyword_create(request):
    if request.method == "POST":
        form = MutedKeywordForm(request.POST)
        if form.is_valid():
            keyword = form.cleaned_data["keyword"].strip()
            _, created = MutedKeyword.objects.get_or_create(
                user=request.user, keyword=keyword
            )
            if created:
                messages.success(request, f"Muted keyword '{keyword}' added.")
            else:
                messages.info(request, f"'{keyword}' is already muted.")
            return redirect("connections:mutedkeyword_list")
    else:
        form = MutedKeywordForm()
    keywords = MutedKeyword.objects.filter(user=request.user)
    return render(
        request,
        "connections/mutedkeyword_list.html",
        {"keyword_list": keywords, "form": form},
    )


@login_required
@require_POST
def mutedkeyword_delete(request, pk):
    keyword = get_object_or_404(MutedKeyword, pk=pk, user=request.user)
    keyword.delete()
    messages.success(request, f"Muted keyword '{keyword.keyword}' removed.")
    return redirect("connections:mutedkeyword_list")


@login_required
@require_POST
def trainingpartnerrequest_create(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    request_obj, _ = TrainingPartnerRequest.objects.get_or_create(
        requester=request.user,
        recipient=target,
        defaults={"message": request.POST.get("message", "")},
    )
    if request_obj.status != TrainingPartnerRequest.Status.PENDING:
        request_obj.status = TrainingPartnerRequest.Status.PENDING
        request_obj.message = request.POST.get("message", "")
        request_obj.save(update_fields=["status", "message", "updated_at"])
    return redirect("connections:trainingpartnerrequest_list")


@login_required
@require_POST
def trainingpartnerrequest_respond(request, pk, action):
    request_obj = get_object_or_404(TrainingPartnerRequest, pk=pk)
    if request_obj.recipient != request.user:
        messages.error(request, "You cannot respond to this request.")
        return redirect("connections:trainingpartnerrequest_list")
    request_obj.status = (
        TrainingPartnerRequest.Status.ACCEPTED
        if action == "accept"
        else TrainingPartnerRequest.Status.DECLINED
    )
    request_obj.save(update_fields=["status", "updated_at"])
    messages.success(request, f"Training partner request {request_obj.status}.")
    return redirect("connections:trainingpartnerrequest_list")


@login_required
@require_POST
def mentorshippairing_create(request, user_id):
    mentee = get_object_or_404(User, pk=user_id)
    pairing, created = MentorshipPairing.objects.get_or_create(
        mentor=request.user,
        mentee=mentee,
        defaults={
            "focus": request.POST.get("focus", ""),
            "status": MentorshipPairing.Status.ACTIVE,
        },
    )
    if created or pairing.status == MentorshipPairing.Status.ENDED:
        from notifications.services import send_notification
        send_notification(
            mentee, "mentorship",
            f"{request.user.username} wants to mentor you"
            + (f" — focus: {pairing.focus}" if pairing.focus else ""),
            actor=request.user,
        )
    if not created and pairing.status == MentorshipPairing.Status.ENDED:
        pairing.status = MentorshipPairing.Status.ACTIVE
        pairing.focus = request.POST.get("focus", "")
        pairing.save(update_fields=["status", "focus", "updated_at"])
    return redirect("connections:mentorshippairing_list")


@login_required
def trainingcircle_data(request, slug):
    """Shared training data for circle members: latest metrics per member."""
    from athletes.models import PerformanceMetric
    from profiles.models import Profile
    circle = get_object_or_404(TrainingCircle, slug=slug)
    is_member = circle.members.filter(
        user=request.user, status=TrainingCircleMember.Status.ACTIVE
    ).exists()
    if not is_member and circle.visibility != "public":
        from django.http import Http404
        raise Http404
    members = circle.members.filter(
        status=TrainingCircleMember.Status.ACTIVE
    ).select_related("user__profile")
    member_data = []
    for m in members:
        try:
            profile = m.user.profile
        except Profile.DoesNotExist:
            continue
        latest = list(
            profile.performance_metrics.select_related("metric_type")
            .order_by("-recorded_on")[:5]
        )
        member_data.append({"member": m, "metrics": latest})
    return render(
        request,
        "connections/trainingcircle_data.html",
        {"circle": circle, "member_data": member_data, "is_member": is_member},
    )


@login_required
@require_POST
def collaborationrequest_create(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    purpose = request.POST.get("purpose", "")
    if purpose not in CollaborationRequest.Purpose.values:
        messages.error(request, "Choose a valid collaboration purpose.")
    elif target == request.user:
        messages.error(request, "You cannot send a collaboration request to yourself.")
    else:
        collaboration_request, created = CollaborationRequest.objects.get_or_create(
            requester=request.user,
            recipient=target,
            purpose=purpose,
            defaults={
                "message": request.POST.get("message", ""),
                "status": CollaborationRequest.Status.PENDING,
            },
        )
        if not created:
            collaboration_request.message = request.POST.get("message", "")
            collaboration_request.status = CollaborationRequest.Status.PENDING
            collaboration_request.save(update_fields=["message", "status", "updated_at"])
        messages.success(request, "Collaboration request sent.")
    return redirect("connections:purpose")


@login_required
@require_POST
def collaborationrequest_respond(request, pk, action):
    collaboration_request = get_object_or_404(
        CollaborationRequest,
        pk=pk,
        recipient=request.user,
    )
    if action == "accept":
        collaboration_request.status = CollaborationRequest.Status.ACCEPTED
    elif action == "decline":
        collaboration_request.status = CollaborationRequest.Status.DECLINED
    else:
        messages.error(request, "Unknown collaboration response.")
        return redirect("connections:purpose")
    collaboration_request.save(update_fields=["status", "updated_at"])
    messages.success(request, f"Collaboration request {collaboration_request.status}.")
    return redirect("connections:purpose")


@login_required
@require_POST
def mentorshippairing_end(request, pk):
    pairing = get_object_or_404(MentorshipPairing, pk=pk)
    if request.user in (pairing.mentor, pairing.mentee):
        pairing.status = MentorshipPairing.Status.ENDED
        pairing.save(update_fields=["status", "updated_at"])
    return redirect("connections:mentorshippairing_list")
