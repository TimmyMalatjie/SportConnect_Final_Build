from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.managers import publicly_visible
from core.permissions import is_staff_or_owner
from core.view_mixins import (
    ObjectPermissionMixin,
    ObjectSuccessUrlMixin,
    apply_search,
    status_tab_context,
)

from .exceptions import RecruitmentStateError
from .forms import (
    EvaluationFormForm,
    RecruitmentApplicationForm,
    RecruitmentPostForm,
    TrialInvitationForm,
    TrialSessionForm,
)
from .models import (
    EvaluationForm,
    EvaluationResult,
    RecruitmentApplication,
    RecruitmentPost,
    TrialInvitation,
    TrialSession,
)
from .services import review_application, submit_application, withdraw_application
from teams.models import Team

_PUBLIC_STATES = [
    RecruitmentPost.Status.ACTIVE,
    RecruitmentPost.Status.FILLED,
]

_APPLICATION_STEPS = [
    RecruitmentApplication.Status.SUBMITTED,
    RecruitmentApplication.Status.IN_REVIEW,
    RecruitmentApplication.Status.TRIAL_INVITED,
    RecruitmentApplication.Status.ACCEPTED,
]
_STEP_INDEX = {status: i for i, status in enumerate(_APPLICATION_STEPS)}
_TERMINAL_LABELS = {
    RecruitmentApplication.Status.REJECTED: "Rejected",
    RecruitmentApplication.Status.WITHDRAWN: "Withdrawn",
}


def application_steps(application):
    """Ordered progress steps for an application status tracker."""
    labels = dict(RecruitmentApplication.Status.choices)
    steps = []
    if application.status in _TERMINAL_LABELS:
        fail_at = 1 if application.status == RecruitmentApplication.Status.REJECTED else 0
        for i, key in enumerate(_APPLICATION_STEPS):
            if i < fail_at:
                state = "done"
            elif i == fail_at:
                state = "failed"
            else:
                state = "pending"
            steps.append({"key": key, "label": labels[key], "state": state})
        return steps
    current = _STEP_INDEX.get(application.status, 0)
    for i, key in enumerate(_APPLICATION_STEPS):
        state = "done" if i < current else ("current" if i == current else "pending")
        steps.append({"key": key, "label": labels[key], "state": state})
    return steps


def _can_manage(post, user):
    return is_staff_or_owner(user, post, "posted_by") or (
        user.is_authenticated
        and post.team_id is not None
        and post.team.manager_id == user.pk
    )


class _RecruitmentPostManagerRequiredMixin(LoginRequiredMixin, ObjectPermissionMixin):
    """Gate post update/delete on manager rights (staff, poster or team manager)."""

    def check_object_permission(self, obj):
        return _can_manage(obj, self.request.user)


class RecruitmentPostListView(ListView):
    model = RecruitmentPost
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["post_kind_choices"] = RecruitmentPost.PostKind.choices
        return context

    def get_queryset(self):
        queryset = (
            publicly_visible(
                RecruitmentPost.objects.visible_to(self.request.user).select_related(
                    "team", "posted_by", "trial_venue"
                ),
                self.request.user,
                "posted_by",
                _PUBLIC_STATES,
            )
            .annotate(application_count=Count("applications", distinct=True))
            .order_by("-created_at", "pk")
        )
        post_kind = self.request.GET.get("post_kind", "")
        if post_kind in RecruitmentPost.PostKind.values:
            queryset = queryset.filter(post_kind=post_kind)
        location = self.request.GET.get("location", "").strip()
        if location:
            queryset = queryset.filter(
                Q(trial_venue__suburb__city__name__icontains=location)
                | Q(trial_venue__suburb__name__icontains=location)
                | Q(trial_venue__name__icontains=location)
            )
        return apply_search(
            queryset,
            self.request,
            ["title", "description", "team__name", "positions"],
        )


class RecruitmentPostDetailView(DetailView):
    model = RecruitmentPost

    def get_queryset(self):
        return publicly_visible(
            RecruitmentPost.objects.visible_to(self.request.user).select_related(
                "team", "posted_by", "trial_venue"
            ),
            self.request.user,
            "posted_by",
            _PUBLIC_STATES,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["application_form"] = RecruitmentApplicationForm()
        context["has_applied"] = False
        context["application"] = None
        context["applications"] = []
        context["can_manage"] = _can_manage(self.object, user)
        if user.is_authenticated:
            context["application"] = RecruitmentApplication.objects.filter(
                post=self.object, applicant=user
            ).first()
            context["has_applied"] = context["application"] is not None
            if context["application"] is not None:
                context["application_steps"] = application_steps(
                    context["application"]
                )
        if context["can_manage"]:
            context["applications"] = (
                self.object.applications.select_related("applicant")
                .prefetch_related("evaluation_results__evaluator", "evaluation_results__form")
            )
            context["evaluation_forms"] = self.object.evaluation_forms.prefetch_related(
                "criteria"
            ).all()
            context["trial_sessions"] = self.object.trial_sessions.prefetch_related(
                "invitations__application__applicant"
            ).all()
        if user.is_authenticated and context["application"] is not None:
            context["my_invitations"] = context["application"].invitations.select_related(
                "trial_session"
            ).all()
        context["application_statuses"] = RecruitmentApplication.Status.choices
        if user.is_authenticated:
            try:
                profile = user.profile
                score = 20
                athlete_profile = getattr(profile, "athlete_profile", None)
                if athlete_profile and self.object.team.sport_id:
                    if athlete_profile.sport_id == self.object.team.sport_id:
                        score += 25
                if self.object.trial_venue_id and profile.location:
                    location_text = " ".join(
                        [
                            self.object.trial_venue.name,
                            self.object.trial_venue.place_name,
                            str(self.object.trial_venue.suburb),
                        ]
                    )
                    if any(part.lower() in location_text.lower() for part in profile.location.lower().split(",")):
                        score += 15
                profile_skills = {
                    value.name.lower()
                    for value in profile.specializations.all()
                }
                required = {str(skill).lower() for skill in self.object.required_skills}
                if required:
                    score += int(25 * len(profile_skills & required) / len(required))
                if self.object.availability and profile.availability:
                    if any(word in self.object.availability.lower() for word in profile.availability.lower().split()):
                        score += 10
                if self.object.goal_alignment and profile.goal_alignment_summary:
                    if any(word in profile.goal_alignment_summary.lower() for word in self.object.goal_alignment.lower().split()):
                        score += 5
                context["match_score"] = min(score, 100)
            except Exception:
                context["match_score"] = 0
        return context


class RecruitmentPostCreateView(LoginRequiredMixin, CreateView):
    model = RecruitmentPost
    form_class = RecruitmentPostForm

    def get_initial(self):
        initial = super().get_initial()
        initial["status"] = RecruitmentPost.Status.ACTIVE
        return initial

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        teams = (
            Team.objects.all()
            if self.request.user.is_staff
            else Team.objects.filter(manager=self.request.user)
        )
        form.fields["team"].queryset = teams.order_by("name")
        return form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["has_managed_teams"] = context["form"].fields["team"].queryset.exists()
        return context

    def form_valid(self, form):
        form.instance.posted_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Recruitment post created.")
        return response


class RecruitmentPostUpdateView(_RecruitmentPostManagerRequiredMixin, UpdateView):
    model = RecruitmentPost
    form_class = RecruitmentPostForm
    context_object_name = "recruitmentpost"

    def get_queryset(self):
        return RecruitmentPost.objects.select_related(
            "team", "posted_by", "trial_venue"
        )

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        teams = (
            Team.objects.all()
            if self.request.user.is_staff
            else Team.objects.filter(manager=self.request.user)
        )
        if _can_manage(self.object, self.request.user):
            teams = teams | Team.objects.filter(pk=self.object.team_id)
        form.fields["team"].queryset = teams.order_by("name").distinct()
        return form

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Recruitment post updated.")
        return response


class RecruitmentPostDeleteView(_RecruitmentPostManagerRequiredMixin, DeleteView):
    model = RecruitmentPost
    context_object_name = "recruitmentpost"
    success_url = reverse_lazy("recruitment:recruitmentpost_list")

    def get_queryset(self):
        return RecruitmentPost.objects.all()

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Recruitment post deleted.")
        return response


class RecruitmentApplicationListView(LoginRequiredMixin, ListView):
    model = RecruitmentApplication
    paginate_by = 20
    context_object_name = "recruitmentapplication_list"

    def get_queryset(self):
        team_id = self.request.GET.get("team", "").strip()
        if team_id.isdigit():
            team = Team.objects.filter(pk=int(team_id)).first()
            if team is not None and (
                is_staff_or_owner(self.request.user, team, "manager")
                or self.request.user.is_staff
            ):
                queryset = RecruitmentApplication.objects.filter(
                    post__team=team
                ).select_related("post", "post__team", "applicant").prefetch_related(
                    "invitations__trial_session", "evaluation_results"
                )
                self._base_qs = queryset
                status = self.request.GET.get("status", "")
                if status in RecruitmentApplication.Status.values:
                    queryset = queryset.filter(status=status)
                return apply_search(
                    queryset,
                    self.request,
                    ["post__title", "position", "message", "applicant__username"],
                )
        queryset = RecruitmentApplication.objects.filter(
            applicant=self.request.user
        ).select_related("post", "post__team").prefetch_related(
            "invitations__trial_session", "evaluation_results"
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in RecruitmentApplication.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(
            queryset,
            self.request,
            ["post__title", "position", "message"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                RecruitmentApplication.Status.choices,
            )
        )
        for application in context["recruitmentapplication_list"]:
            application.steps = application_steps(application)
        return context


@login_required
@require_POST
def recruitmentpost_apply(request, slug):
    post = get_object_or_404(
        RecruitmentPost.objects.visible_to(request.user), slug=slug
    )
    if post.status != RecruitmentPost.Status.ACTIVE:
        messages.error(request, "This recruitment post is no longer accepting applications.")
    elif (
        post.deadline_on
        and post.deadline_on < timezone.localdate()
    ):
        messages.error(request, "The application deadline has passed.")
    else:
        form = RecruitmentApplicationForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Please correct the application details and try again.")
        elif RecruitmentApplication.objects.filter(
            post=post, applicant=request.user
        ).exists():
            messages.error(request, "You have already applied for this post.")
        else:
            submit_application(
                request.user,
                post,
                message=form.cleaned_data["message"],
                position=form.cleaned_data["position"],
            )
            messages.success(request, "Application submitted.")
    return redirect(post.get_absolute_url())


@login_required
@require_POST
def recruitmentapplication_review(request, pk):
    applications = RecruitmentApplication.objects.select_related("post", "post__team")
    if not request.user.is_staff:
        applications = applications.filter(
            Q(post__posted_by=request.user) | Q(post__team__manager=request.user)
        )
    application = get_object_or_404(applications, pk=pk)
    new_status = request.POST.get("status")
    if new_status in RecruitmentApplication.Status.values:
        try:
            review_application(application, new_status, request.user)
        except RecruitmentStateError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, "Application updated.")
    else:
        messages.error(request, "Select a valid application status.")
    return redirect(application.post.get_absolute_url())


@login_required
@require_POST
def recruitmentapplication_withdraw(request, pk):
    application = get_object_or_404(
        RecruitmentApplication.objects.select_related("post"),
        pk=pk,
        applicant=request.user,
    )
    try:
        withdraw_application(application, actor=request.user)
    except RecruitmentStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Application withdrawn.")
    return redirect("recruitment:recruitmentapplication_list")


@login_required
def talent_scout(request):
    from profiles.models import Profile
    sport_id = request.GET.get("sport", "")
    location = request.GET.get("location", "").strip()
    verified_only = request.GET.get("verified") == "1"
    profiles = Profile.objects.select_related(
        "user", "athlete_profile", "athlete_profile__sport"
    ).filter(athlete_profile__isnull=False)
    if sport_id:
        profiles = profiles.filter(athlete_profile__sport_id=sport_id)
    if location:
        profiles = profiles.filter(location__icontains=location)
    if verified_only:
        from verification.models import VerificationRequest
        verified_user_ids = VerificationRequest.objects.filter(
            kind=VerificationRequest.Kind.COMPETITION_RESULT,
            status=VerificationRequest.Status.APPROVED,
        ).values_list("user_id", flat=True)
        profiles = profiles.filter(user_id__in=verified_user_ids)
    profiles = list(profiles.order_by("-updated_at")[:50])
    profile_matches = []
    for profile in profiles:
        score = 30
        if location and profile.location:
            if location.lower() in profile.location.lower():
                score += 20
        if sport_id:
            try:
                if profile.athlete_profile.sport_id == int(sport_id):
                    score += 25
            except Exception:
                pass
        if profile.specializations.exists():
            score += min(profile.specializations.count() * 5, 15)
        if getattr(profile, "availability", ""):
            score += 10
        profile_matches.append({"profile": profile, "score": min(score, 100)})

    from profiles.location_privacy import mark_profile_location_visibility

    mark_profile_location_visibility(profiles, request.user)
    if location:
        profiles = [profile for profile in profiles if profile.show_location]
        profile_matches = [
            match for match in profile_matches if match["profile"].show_location
        ]
    from taxonomy.models import Sport
    return render(
        request,
        "recruitment/talent_scout.html",
        {
            "profile_list": profiles,
            "profile_matches": sorted(profile_matches, key=lambda item: item["score"], reverse=True),
            "sports": Sport.objects.order_by("name"),
            "sport_id": sport_id,
            "location": location,
            "verified_only": verified_only,
        },
    )


def _application_for_manager_or_404(request, pk):
    applications = RecruitmentApplication.objects.select_related(
        "post", "post__team", "applicant"
    )
    application = get_object_or_404(applications, pk=pk)
    post = application.post
    if not request.user.is_staff and request.user != post.posted_by and request.user != post.team.manager:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied("You cannot evaluate this application.")
    return application


def _record_evaluation(request, application):
    """Create an EvaluationResult from POSTed scores/outcome/notes."""
    from decimal import Decimal, InvalidOperation

    post = application.post
    form = None
    form_id = request.POST.get("form", "").strip()
    if form_id:
        form = get_object_or_404(EvaluationForm, pk=form_id, post=post)

    scores = {}
    if form is not None:
        criteria = list(form.criteria.all())
        for criterion in criteria:
            raw = request.POST.get(f"score_{criterion.pk}", "").strip()
            if not raw:
                continue
            try:
                scores[criterion.name] = float(Decimal(raw))
            except (InvalidOperation, ValueError):
                messages.error(request, f"Score for '{criterion.name}' must be a number.")
                return None

    overall_score = request.POST.get("overall_score", "").strip()
    if not overall_score and scores and form is not None:
        weighted = sum(
            scores[c.name] * float(c.weight)
            for c in form.criteria.all()
            if c.name in scores
        )
        total_weight = sum(
            float(c.weight) for c in form.criteria.all() if c.name in scores
        )
        if total_weight:
            overall_score = str(round(weighted / total_weight, 2))
    try:
        overall_score = Decimal(overall_score) if overall_score else None
    except InvalidOperation:
        messages.error(request, "Overall score must be a number.")
        return None

    outcome = request.POST.get("outcome")
    notes = request.POST.get("notes", "").strip()
    EvaluationResult.objects.create(
        application=application,
        evaluator=request.user,
        form=form,
        scores=scores,
        overall_score=overall_score,
        outcome=outcome if outcome in EvaluationResult.Outcome.values else EvaluationResult.Outcome.TRIAL,
        notes=notes,
    )
    return EvaluationResult


@login_required
@require_POST
def evaluation_create(request, pk):
    application = _application_for_manager_or_404(request, pk)
    if _record_evaluation(request, application) is not None:
        messages.success(request, "Assessment recorded.")
    return redirect(application.post.get_absolute_url())


@login_required
def evaluation_scorecard(request, pk):
    """Dedicated mobile-friendly per-criterion scoring page for one application."""
    application = _application_for_manager_or_404(request, pk)
    post = application.post
    evaluation_forms = post.evaluation_forms.prefetch_related("criteria").all()
    if request.method == "POST":
        if _record_evaluation(request, application) is not None:
            messages.success(request, "Assessment recorded.")
            return redirect("recruitment:recruitmentapplication_detail", pk=application.pk)
        return redirect(request.path)
    return render(
        request,
        "recruitment/evaluation_scorecard.html",
        {
            "application": application,
            "post": post,
            "evaluation_forms": evaluation_forms,
            "evaluation_results": application.evaluation_results.select_related(
                "evaluator", "form"
            ).all(),
            "outcome_choices": EvaluationResult.Outcome.choices,
        },
    )


class RecruitmentApplicationDetailView(
    LoginRequiredMixin, ObjectPermissionMixin, DetailView
):
    model = RecruitmentApplication
    context_object_name = "application"
    template_name = "recruitment/recruitmentapplication_detail.html"

    def get_queryset(self):
        return RecruitmentApplication.objects.select_related(
            "post", "post__team", "applicant"
        ).prefetch_related(
            "invitations__trial_session",
            "evaluation_results__evaluator",
            "evaluation_results__form",
        )

    def check_object_permission(self, obj):
        return obj.applicant_id == self.request.user.pk or _can_manage(
            obj.post, self.request.user
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        application = self.object
        context["post"] = application.post
        context["steps"] = application_steps(application)
        context["is_applicant"] = application.applicant_id == self.request.user.pk
        context["can_manage"] = _can_manage(application.post, self.request.user)
        context["can_withdraw"] = context["is_applicant"] and application.status in (
            RecruitmentApplication.Status.SUBMITTED,
            RecruitmentApplication.Status.IN_REVIEW,
            RecruitmentApplication.Status.TRIAL_INVITED,
            RecruitmentApplication.Status.ACCEPTED,
        )
        context["evaluation_results"] = application.evaluation_results.all()
        context["invitations"] = application.invitations.select_related("trial_session").all()
        context["outcome_labels"] = dict(EvaluationResult.Outcome.choices)
        return context


# ── Trial sessions ───────────────────────────────────────────────────────────


def _post_for_slug(slug):
    return get_object_or_404(RecruitmentPost, slug=slug)


class _PostSlugManagerRequiredMixin:
    """Resolve ``self._post`` from the URL ``slug`` and require manager rights."""

    def dispatch(self, request, *args, **kwargs):
        self._post = _post_for_slug(self.kwargs["slug"])
        if not _can_manage(self._post, request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class _PostChildManagerRequiredMixin(
    LoginRequiredMixin, ObjectPermissionMixin, ObjectSuccessUrlMixin
):
    """Gate post-child detail views (trial sessions, evaluation forms) on
    manager rights over the child's ``post``; success redirects to the post."""

    success_url_path = "post.get_absolute_url"

    def check_object_permission(self, obj):
        return _can_manage(obj.post, self.request.user)


class TrialSessionCreateView(LoginRequiredMixin, _PostSlugManagerRequiredMixin, CreateView):
    model = TrialSession
    form_class = TrialSessionForm
    template_name = "recruitment/trialsession_form.html"

    def form_valid(self, form):
        form.instance.post = self._post
        return super().form_valid(form)

    def get_success_url(self):
        return self._post.get_absolute_url()


class TrialSessionUpdateView(_PostChildManagerRequiredMixin, UpdateView):
    model = TrialSession
    form_class = TrialSessionForm
    template_name = "recruitment/trialsession_form.html"
    context_object_name = "trial_session"

    def get_queryset(self):
        return TrialSession.objects.select_related("post")


class TrialSessionDeleteView(_PostChildManagerRequiredMixin, DeleteView):
    model = TrialSession
    template_name = "recruitment/trialsession_confirm_delete.html"
    context_object_name = "trial_session"

    def get_queryset(self):
        return TrialSession.objects.select_related("post")


# ── Trial invitations ────────────────────────────────────────────────────────


class TrialInvitationCreateView(LoginRequiredMixin, _PostSlugManagerRequiredMixin, CreateView):
    model = TrialInvitation
    form_class = TrialInvitationForm
    template_name = "recruitment/trialinvitation_form.html"
    context_object_name = "invitation"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["post"] = self._post
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["post"] = self._post
        return context

    def form_valid(self, form):
        form.instance.invited_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Trial invitation sent.")
        return response

    def get_success_url(self):
        return self._post.get_absolute_url()


_INVITATION_TRANSITIONS = {
    "invited": {"accepted", "declined"},
    "accepted": {"attended", "no_show"},
    "attended": set(),
    "no_show": set(),
    "declined": set(),
}


@login_required
@require_POST
def trialinvitation_respond(request, pk):
    """Applicant accepts or declines an invitation."""
    invitation = get_object_or_404(
        TrialInvitation.objects.select_related(
            "application__applicant", "application__post", "trial_session"
        ),
        pk=pk,
    )
    if invitation.application.applicant_id != request.user.pk:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    new_status = request.POST.get("status", "")
    allowed = _INVITATION_TRANSITIONS.get(invitation.status, set())
    if new_status not in allowed:
        messages.error(request, "That response is not allowed for this invitation.")
        return redirect(invitation.application.post.get_absolute_url())
    invitation.status = new_status
    invitation.save(update_fields=["status", "updated_at"])
    messages.success(
        request,
        "Invitation accepted." if new_status == "accepted" else "Invitation declined.",
    )
    return redirect(invitation.application.post.get_absolute_url())


@login_required
@require_POST
def trialinvitation_update(request, pk):
    """Post manager marks an invitation attended or a no-show."""
    invitation = get_object_or_404(
        TrialInvitation.objects.select_related(
            "application__post", "trial_session"
        ),
        pk=pk,
    )
    post = invitation.application.post
    if not _can_manage(post, request.user):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    new_status = request.POST.get("status", "")
    allowed = _INVITATION_TRANSITIONS.get(invitation.status, set())
    # Managers may also record attendance directly from invited/accepted.
    manager_allowed = allowed | ({"attended", "no_show"} if invitation.status in ("invited", "accepted") else set())
    if new_status not in manager_allowed:
        messages.error(request, "That status change is not allowed.")
        return redirect(post.get_absolute_url())
    invitation.status = new_status
    invitation.save(update_fields=["status", "updated_at"])
    messages.success(request, "Invitation updated.")
    return redirect(post.get_absolute_url())


# ── Evaluation forms ─────────────────────────────────────────────────────────


class EvaluationFormCreateView(LoginRequiredMixin, _PostSlugManagerRequiredMixin, CreateView):
    model = EvaluationForm
    form_class = EvaluationFormForm
    template_name = "recruitment/evaluationform_form.html"
    context_object_name = "evaluation_form_obj"

    def form_valid(self, form):
        form.instance.post = self._post
        response = super().form_valid(form)
        messages.success(self.request, "Evaluation form created.")
        return response

    def get_success_url(self):
        return self._post.get_absolute_url()


class EvaluationFormUpdateView(_PostChildManagerRequiredMixin, UpdateView):
    model = EvaluationForm
    form_class = EvaluationFormForm
    template_name = "recruitment/evaluationform_form.html"
    context_object_name = "evaluation_form_obj"

    def get_queryset(self):
        return EvaluationForm.objects.select_related("post")


class EvaluationFormDeleteView(_PostChildManagerRequiredMixin, DeleteView):
    model = EvaluationForm
    template_name = "recruitment/evaluationform_confirm_delete.html"
    context_object_name = "evaluation_form_obj"

    def get_queryset(self):
        return EvaluationForm.objects.select_related("post")


recruitmentpost_list = RecruitmentPostListView.as_view()
recruitmentpost_detail = RecruitmentPostDetailView.as_view()
recruitmentpost_create = RecruitmentPostCreateView.as_view()
recruitmentpost_update = RecruitmentPostUpdateView.as_view()
recruitmentpost_delete = RecruitmentPostDeleteView.as_view()
recruitmentapplication_list = RecruitmentApplicationListView.as_view()
recruitmentapplication_detail = RecruitmentApplicationDetailView.as_view()
recruitmentpost_apply = recruitmentpost_apply
recruitmentapplication_review = recruitmentapplication_review
trialsession_create = TrialSessionCreateView.as_view()
trialsession_update = TrialSessionUpdateView.as_view()
trialsession_delete = TrialSessionDeleteView.as_view()
trialinvitation_create = TrialInvitationCreateView.as_view()
trialinvitation_respond = trialinvitation_respond
trialinvitation_update = trialinvitation_update
evaluationform_create = EvaluationFormCreateView.as_view()
evaluationform_update = EvaluationFormUpdateView.as_view()
evaluationform_delete = EvaluationFormDeleteView.as_view()
