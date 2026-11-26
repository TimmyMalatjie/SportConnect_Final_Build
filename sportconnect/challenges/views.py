from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.managers import publicly_visible
from core.permissions import is_staff_or_owner
from core.view_mixins import status_tab_context

from .exceptions import ChallengeStateError, ParticipationStateError
from .forms import (
    ChallengeEntryForm,
    ChallengeFilterForm,
    ChallengeForm,
    ChallengeFundraiserForm,
    ChallengeTeamForm,
    FundraiserDonationForm,
)
from .models import (
    Challenge,
    ChallengeEntry,
    ChallengeFundraiser,
    ChallengeParticipation,
    ChallengeTeam,
)
from .services import (
    activate_challenge,
    cancel_challenge,
    challenge_standings,
    complete_challenge,
    complete_participation,
    delete_entry,
    create_fundraiser_donation,
    disqualify_participation,
    join_challenge,
    log_entry,
    reinstate_participation,
    sync_entries_from_wearables,
    update_entry,
    withdraw_from_challenge,
)

_PUBLIC_STATES = [
    Challenge.Status.UPCOMING,
    Challenge.Status.ACTIVE,
    Challenge.Status.COMPLETED,
    Challenge.Status.CANCELLED,
]


def _can_manage(challenge, user):
    return is_staff_or_owner(user, challenge, "owner")


class _ChallengeManagerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return _can_manage(self.get_object(), self.request.user)


def _get_challenge_or_404(request, slug):
    return get_object_or_404(
        publicly_visible(
            Challenge.objects.visible_to(request.user).select_related(
                "owner", "organization"
            ),
            request.user,
            "owner",
            _PUBLIC_STATES,
        ),
        slug=slug,
    )


class ChallengeListView(ListView):
    model = Challenge
    paginate_by = 20
    filter_form = None

    def get_queryset(self):
        if self.request.GET.get("scope") == "owned":
            base = Challenge.objects.filter(owner=self.request.user).select_related(
                "owner", "organization"
            )
        else:
            base = publicly_visible(
                Challenge.objects.visible_to(self.request.user).select_related(
                    "owner", "organization"
                ),
                self.request.user,
                "owner",
                _PUBLIC_STATES,
            )
        queryset = (
            base
            .annotate(
                participant_count=Count(
                    "participations",
                    filter=Q(
                        participations__status=ChallengeParticipation.Status.JOINED
                    ),
                    distinct=True,
                )
            )
        )
        self.filter_form = ChallengeFilterForm(self.request.GET or None)
        if self.filter_form.is_valid():
            data = self.filter_form.cleaned_data
            if data.get("q"):
                queryset = queryset.filter(
                    Q(title__icontains=data["q"])
                    | Q(description__icontains=data["q"])
                )
            for field in ("challenge_type", "status"):
                if data.get(field):
                    queryset = queryset.filter(**{field: data[field]})
        return queryset.order_by("-created_at", "pk")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class ChallengeDetailView(DetailView):
    model = Challenge

    def get_queryset(self):
        return publicly_visible(
            Challenge.objects.visible_to(self.request.user),
            self.request.user,
            "owner",
            _PUBLIC_STATES,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["entry_form"] = ChallengeEntryForm(user)
        context["participation"] = None
        context["can_manage"] = _can_manage(self.object, user)
        context["participant_count"] = self.object.participations.filter(
            status=ChallengeParticipation.Status.JOINED
        ).count()
        context["standings"] = challenge_standings(self.object).select_related("user")[:10]
        context["teams"] = self.object.teams.select_related("team")[:20]
        context["fundraisers"] = self.object.fundraisers.all()[:10]
        if user.is_authenticated:
            context["participation"] = ChallengeParticipation.objects.filter(
                challenge=self.object, user=user
            ).first()
        if (
            context["participation"]
            and context["participation"].status == ChallengeParticipation.Status.JOINED
        ):
            context["entries"] = context["participation"].entries.all()[:10]
        else:
            context["entries"] = ChallengeEntry.objects.none()
        return context


class ChallengeCreateView(LoginRequiredMixin, CreateView):
    model = Challenge
    form_class = ChallengeForm

    def form_valid(self, form):
        form.instance.owner = self.request.user
        with transaction.atomic():
            response = super().form_valid(form)
        messages.success(self.request, "Challenge created.")
        return response


class ChallengeUpdateView(_ChallengeManagerRequiredMixin, UpdateView):
    model = Challenge
    form_class = ChallengeForm
    context_object_name = "challenge"

    def get_queryset(self):
        return Challenge.objects.select_related("owner", "organization")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Challenge updated.")
        return response


class ChallengeDeleteView(_ChallengeManagerRequiredMixin, DeleteView):
    model = Challenge
    context_object_name = "challenge"
    success_url = reverse_lazy("challenges:challenge_list")

    def get_queryset(self):
        return Challenge.objects.all()

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Challenge deleted.")
        return response


@login_required
@require_POST
def challenge_join(request, slug):
    challenge = get_object_or_404(
        Challenge.objects.visible_to(request.user), slug=slug
    )
    if challenge.status not in {
        Challenge.Status.UPCOMING,
        Challenge.Status.ACTIVE,
    }:
        messages.error(request, "This challenge is not accepting participants.")
    else:
        join_challenge(request.user, challenge)
        messages.success(request, f"You joined {challenge.title}.")
    return redirect(challenge.get_absolute_url())


@login_required
@require_POST
def challenge_withdraw(request, slug):
    challenge = get_object_or_404(
        Challenge.objects.visible_to(request.user), slug=slug
    )
    participation = ChallengeParticipation.objects.filter(
        challenge=challenge, user=request.user
    ).first()
    if request.method == "POST" and participation:
        try:
            withdraw_from_challenge(participation)
            messages.success(request, "You withdrew from the challenge.")
        except ParticipationStateError as exc:
            messages.error(request, str(exc))
    return redirect(challenge.get_absolute_url())


@login_required
@require_POST
def challenge_share_result(request, slug):
    challenge = get_object_or_404(
        Challenge.objects.visible_to(request.user), slug=slug
    )
    participation = ChallengeParticipation.objects.filter(
        challenge=challenge, user=request.user
    ).first()
    if not participation or participation.progress_value is None:
        messages.error(request, "No result to share yet.")
        return redirect(challenge.get_absolute_url())
    from posts.models import Post
    progress = participation.progress_value
    unit = participation.progress_unit or challenge.goal_unit
    body = (
        f"Challenge result: {challenge.title}\n\n"
        f"I logged {progress} {unit}"
        + (f" (goal: {challenge.goal_value} {challenge.goal_unit})" if challenge.goal_value else "")
        + f"\nStatus: {participation.get_status_display()}"
    )
    post = Post.objects.create(
        author=request.user, body=body,
        post_type=Post.PostType.EVENT_RECAP if participation.status == "completed" else Post.PostType.TRAINING_UPDATE,
    )
    post.mark_published()
    messages.success(request, "Result shared to your feed.")
    return redirect(post.get_absolute_url())


@login_required
@require_POST
def challenge_entry(request, slug):
    challenge = get_object_or_404(
        Challenge.objects.visible_to(request.user), slug=slug
    )
    participation = ChallengeParticipation.objects.filter(
        challenge=challenge,
        user=request.user,
        status=ChallengeParticipation.Status.JOINED,
    ).first()
    if (
        participation
        and challenge.status == Challenge.Status.ACTIVE
    ):
        form = ChallengeEntryForm(request.user, request.POST)
        if form.is_valid():
            try:
                log_entry(
                    participation,
                    form.cleaned_data["value"],
                    form.cleaned_data["unit"],
                    logged_on=form.cleaned_data.get("logged_on"),
                    note=form.cleaned_data.get("note", ""),
                    attachment=form.cleaned_data.get("attachment"),
                )
            except (ValueError, ParticipationStateError) as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, "Entry logged.")
        else:
            messages.error(request, "Entry not saved. Check the value, unit, and date.")
    elif not participation:
        messages.error(request, "Join the challenge before logging an entry.")
    else:
        messages.error(request, "Progress can only be logged while the challenge is active.")
    return redirect(challenge.get_absolute_url())


challenge_list = ChallengeListView.as_view()
challenge_detail = ChallengeDetailView.as_view()
challenge_create = ChallengeCreateView.as_view()
challenge_update = ChallengeUpdateView.as_view()
challenge_delete = ChallengeDeleteView.as_view()


# ── Lifecycle actions ────────────────────────────────────────────────────────


@login_required
@require_POST
def challenge_activate(request, slug):
    challenge = _get_challenge_or_404(request, slug)
    if not _can_manage(challenge, request.user):
        raise PermissionDenied("Only the challenge owner can do this")
    try:
        activate_challenge(challenge)
        messages.success(request, f"{challenge.title} is now active.")
    except ChallengeStateError as exc:
        messages.error(request, str(exc))
    return redirect(challenge.get_absolute_url())


@login_required
@require_POST
def challenge_complete(request, slug):
    challenge = _get_challenge_or_404(request, slug)
    if not _can_manage(challenge, request.user):
        raise PermissionDenied("Only the challenge owner can do this")
    try:
        complete_challenge(challenge)
        messages.success(request, f"{challenge.title} marked completed.")
    except ChallengeStateError as exc:
        messages.error(request, str(exc))
    return redirect(challenge.get_absolute_url())


@login_required
@require_POST
def challenge_cancel(request, slug):
    challenge = _get_challenge_or_404(request, slug)
    if not _can_manage(challenge, request.user):
        raise PermissionDenied("Only the challenge owner can do this")
    try:
        cancel_challenge(challenge)
        messages.success(request, f"{challenge.title} cancelled.")
    except ChallengeStateError as exc:
        messages.error(request, str(exc))
    return redirect(challenge.get_absolute_url())


# ── Participant directory ────────────────────────────────────────────────────


@login_required
def challengeparticipation_list(request, slug):
    challenge = _get_challenge_or_404(request, slug)
    participations = (
        challenge.participations.select_related("user")
        .order_by("-progress_value", "joined_on", "user__username")
    )
    status = request.GET.get("status", "")
    base_qs = challenge.participations.all()
    if status in ChallengeParticipation.Status.values:
        participations = participations.filter(status=status)
    return render(
        request,
        "challenges/challengeparticipation_list.html",
        {
            "challenge": challenge,
            "participation_list": participations,
            "status": status,
            "status_choices": ChallengeParticipation.Status.choices,
            **status_tab_context(
                base_qs, status, ChallengeParticipation.Status.choices
            ),
            "can_manage": _can_manage(challenge, request.user),
        },
    )


@login_required
@require_POST
def challengeparticipation_update(request, slug, pk):
    challenge = get_object_or_404(Challenge, slug=slug)
    if not _can_manage(challenge, request.user):
        raise PermissionDenied("Only the challenge owner can manage participants")
    participation = get_object_or_404(
        ChallengeParticipation, pk=pk, challenge=challenge
    )
    action = request.POST.get("action")
    service = {
        "disqualify": disqualify_participation,
        "complete": complete_participation,
        "reinstate": reinstate_participation,
    }.get(action)
    if service is None:
        messages.error(request, "Unknown action.")
        return redirect("challenges:challengeparticipation_list", slug=slug)
    try:
        service(participation)
    except ParticipationStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"{participation.user} updated.")
    return redirect("challenges:challengeparticipation_list", slug=slug)


# ── Entries ──────────────────────────────────────────────────────────────────


def _get_entry_or_404(request, slug, pk):
    challenge = _get_challenge_or_404(request, slug)
    entry = get_object_or_404(
        ChallengeEntry.objects.select_related(
            "participation__user", "participation__challenge"
        ),
        pk=pk,
        participation__challenge=challenge,
    )
    return challenge, entry


@login_required
def challengeentry_update(request, slug, pk):
    challenge, entry = _get_entry_or_404(request, slug, pk)
    participation = entry.participation
    if participation.user_id != request.user.pk and not request.user.is_staff:
        raise PermissionDenied("You can only edit your own entries")
    if request.method == "POST":
        form = ChallengeEntryForm(request.user, request.POST, instance=entry)
        if form.is_valid():
            try:
                update_entry(
                    entry,
                    form.cleaned_data["value"],
                    form.cleaned_data["unit"],
                    logged_on=form.cleaned_data.get("logged_on"),
                    note=form.cleaned_data.get("note", ""),
                )
            except (ValueError, ParticipationStateError) as exc:
                messages.error(request, str(exc))
                return redirect(challenge.get_absolute_url())
            entry.attachment = form.cleaned_data.get("attachment")
            entry.save(update_fields=["attachment", "updated_at"])
            messages.success(request, "Entry updated.")
            return redirect(challenge.get_absolute_url())
    else:
        form = ChallengeEntryForm(request.user, instance=entry)
    return render(
        request,
        "challenges/challengeentry_form.html",
        {"challenge": challenge, "form": form, "entry": entry},
    )


@login_required
@require_POST
def challengeentry_delete(request, slug, pk):
    challenge, entry = _get_entry_or_404(request, slug, pk)
    participation = entry.participation
    if participation.user_id != request.user.pk and not request.user.is_staff:
        raise PermissionDenied("You can only delete your own entries")
    try:
        delete_entry(entry)
        messages.success(request, "Entry deleted.")
    except ParticipationStateError as exc:
        messages.error(request, str(exc))
    return redirect(challenge.get_absolute_url())


# ── Teams ────────────────────────────────────────────────────────────────────


@login_required
def challengeteam_create(request, slug):
    challenge = _get_challenge_or_404(request, slug)
    if not _can_manage(challenge, request.user):
        raise PermissionDenied("Only the challenge owner can add teams")
    if request.method == "POST":
        form = ChallengeTeamForm(request.POST)
        if form.is_valid():
            team = form.save(commit=False)
            team.challenge = challenge
            team.joined_on = timezone.localdate()
            team.save()
            messages.success(request, f"{team.team} added to the challenge.")
            return redirect(challenge.get_absolute_url())
    else:
        form = ChallengeTeamForm()
    return render(
        request,
        "challenges/challengeteam_form.html",
        {"challenge": challenge, "form": form},
    )


class ChallengeTeamDeleteView(_ChallengeManagerRequiredMixin, DeleteView):
    model = ChallengeTeam
    template_name = "challenges/challengeteam_confirm_delete.html"
    context_object_name = "challenge_team"

    def get_queryset(self):
        return ChallengeTeam.objects.filter(
            challenge__slug=self.kwargs["slug"]
        ).select_related("challenge", "team")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["challenge"] = self.object.challenge
        return context

    def get_success_url(self):
        return reverse_lazy(
            "challenges:challenge_detail",
            kwargs={"slug": self.kwargs["slug"]},
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Team removed from the challenge.")
        return response


challengeteam_delete = ChallengeTeamDeleteView.as_view()


# ── Fundraisers ──────────────────────────────────────────────────────────────


@login_required
def challengefundraiser_create(request, slug):
    challenge = _get_challenge_or_404(request, slug)
    if not _can_manage(challenge, request.user):
        raise PermissionDenied("Only the challenge owner can create fundraisers")
    if request.method == "POST":
        form = ChallengeFundraiserForm(request.POST)
        if form.is_valid():
            fundraiser = form.save(commit=False)
            fundraiser.challenge = challenge
            fundraiser.save()
            messages.success(request, "Fundraiser created.")
            return redirect(challenge.get_absolute_url())
    else:
        form = ChallengeFundraiserForm()
    return render(
        request,
        "challenges/challengefundraiser_form.html",
        {"challenge": challenge, "form": form},
    )


@login_required
def challengefundraiser_update(request, slug, pk):
    challenge = _get_challenge_or_404(request, slug)
    if not _can_manage(challenge, request.user):
        raise PermissionDenied("Only the challenge owner can edit fundraisers")
    fundraiser = get_object_or_404(
        ChallengeFundraiser, pk=pk, challenge=challenge
    )
    if request.method == "POST":
        form = ChallengeFundraiserForm(request.POST, instance=fundraiser)
        if form.is_valid():
            form.save()
            messages.success(request, "Fundraiser updated.")
            return redirect(challenge.get_absolute_url())
    else:
        form = ChallengeFundraiserForm(instance=fundraiser)
    return render(
        request,
        "challenges/challengefundraiser_form.html",
        {"challenge": challenge, "form": form, "fundraiser": fundraiser},
    )


class ChallengeFundraiserDeleteView(_ChallengeManagerRequiredMixin, DeleteView):
    model = ChallengeFundraiser
    template_name = "challenges/challengefundraiser_confirm_delete.html"
    context_object_name = "fundraiser"

    def get_queryset(self):
        return ChallengeFundraiser.objects.filter(
            challenge__slug=self.kwargs["slug"]
        ).select_related("challenge")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["challenge"] = self.object.challenge
        return context

    def get_success_url(self):
        return reverse_lazy(
            "challenges:challenge_detail",
            kwargs={"slug": self.kwargs["slug"]},
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Fundraiser deleted.")
        return response


# ── Chat, wearable sync and donations ────────────────────────────────────────


@login_required
def challenge_chat(request, slug):
    challenge = _get_challenge_or_404(request, slug)
    from .services import get_or_create_challenge_conversation

    conversation = get_or_create_challenge_conversation(challenge)
    return redirect(conversation.get_absolute_url())


@login_required
@require_POST
def challenge_sync_wearables(request, slug):
    challenge = _get_challenge_or_404(request, slug)
    participation = ChallengeParticipation.objects.filter(
        challenge=challenge,
        user=request.user,
        status=ChallengeParticipation.Status.JOINED,
    ).first()
    if not participation:
        messages.error(request, "Join the challenge before syncing.")
        return redirect(challenge.get_absolute_url())
    created = sync_entries_from_wearables(request.user, challenge, participation)
    if created:
        messages.success(request, f"Imported {created} activit{'y' if created == 1 else 'ies'} from your wearables.")
    else:
        messages.info(request, "No new wearable activities found for this challenge.")
    return redirect(challenge.get_absolute_url())


@login_required
def challengefundraiser_donate(request, slug, pk):
    challenge = _get_challenge_or_404(request, slug)
    fundraiser = get_object_or_404(ChallengeFundraiser, pk=pk, challenge=challenge)
    if request.method == "POST":
        form = FundraiserDonationForm(request.POST)
        if form.is_valid():
            from django.conf import settings
            from payments.services import get_payment_provider

            payment = create_fundraiser_donation(
                fundraiser,
                request.user,
                form.cleaned_data["amount"],
                provider_name=getattr(settings, "PAYMENT_PROVIDER", "stub"),
            )
            provider = get_payment_provider(payment.provider or "stub")
            checkout = provider.checkout_context(payment, request)
            if checkout:
                return render(
                    request,
                    "payments/payment_checkout.html",
                    {"payment": payment, "checkout": checkout},
                )
            messages.success(request, "Donation initiated.")
            return redirect("payments:payment_detail", public_id=payment.public_id)
    else:
        form = FundraiserDonationForm()
    return render(
        request,
        "challenges/challengefundraiser_donate.html",
        {"challenge": challenge, "fundraiser": fundraiser, "form": form},
    )


challengefundraiser_delete = ChallengeFundraiserDeleteView.as_view()
