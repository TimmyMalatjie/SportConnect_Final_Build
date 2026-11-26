from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.view_mixins import apply_search, status_tab_context

from profiles.models import Profile

from .filters import WorkoutSessionFilterSet
from .forms import (
    ExerciseForm,
    PlannedSessionExerciseForm,
    PlannedSessionForm,
    TrainingPhaseForm,
    TrainingPlanForm,
    WorkoutEntryCreateForm,
    WorkoutPartnerForm,
    WorkoutSessionCreateForm,
)
from .models import (
    Exercise,
    PlannedSession,
    PlannedSessionExercise,
    TrainingPhase,
    TrainingPlan,
    WorkoutEntry,
    WorkoutPartner,
    WorkoutSession,
)


class ExerciseListView(LoginRequiredMixin, ListView):
    model = Exercise
    paginate_by = 30

    def get_queryset(self):
        queryset = Exercise.objects.select_related("sport", "video")
        search = self.request.GET.get("q", "").strip()
        if search:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(muscle_group__icontains=search)
                | Q(description__icontains=search)
            )
        return queryset


class ExerciseDetailView(LoginRequiredMixin, DetailView):
    model = Exercise


class ExerciseCreateView(LoginRequiredMixin, CreateView):
    model = Exercise
    form_class = ExerciseForm
    template_name = "training/exercise_form.html"
    success_url = "/training/exercises/"

    def form_valid(self, form):
        upload = form.cleaned_data.get("video_upload")
        if upload:
            from media.models import MediaAsset
            form.instance.video = MediaAsset.objects.create(
                owner=self.request.user,
                file=upload,
                alt_text=f"Demonstration video for {form.instance.name}",
                mime_type=getattr(upload, "content_type", "") or "",
            )
        return super().form_valid(form)


class StaffRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class ExerciseUpdateView(StaffRequiredMixin, UpdateView):
    model = Exercise
    form_class = ExerciseForm
    template_name = "training/exercise_form.html"
    success_url = reverse_lazy("training:exercise_list")


class ExerciseDeleteView(StaffRequiredMixin, DeleteView):
    model = Exercise
    template_name = "training/exercise_confirm_delete.html"
    success_url = reverse_lazy("training:exercise_list")


class WorkoutSessionListView(LoginRequiredMixin, ListView):
    model = WorkoutSession
    paginate_by = 20
    context_object_name = "workoutsession_list"

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        queryset = WorkoutSession.objects.filter(profile=profile).select_related(
            "planned_session"
        ).prefetch_related("entries", "partners")
        self.filterset = WorkoutSessionFilterSet(
            self.request.GET or None, queryset=queryset
        )
        return apply_search(
            self.filterset.qs, self.request, ["title", "notes"]
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filterset"] = self.filterset
        return context


class TrainingPlanListView(LoginRequiredMixin, ListView):
    model = TrainingPlan
    paginate_by = 20
    context_object_name = "trainingplan_list"

    def get_queryset(self):
        if self.request.GET.get("scope") == "coached":
            queryset = TrainingPlan.objects.filter(
                coach=self.request.user
            ).select_related("sport")
        else:
            profile = get_object_or_404(Profile, user=self.request.user)
            queryset = TrainingPlan.objects.filter(profile=profile).select_related(
                "sport"
            )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in TrainingPlan.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(
            queryset,
            self.request,
            ["title", "description", "sport__name"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                TrainingPlan.Status.choices,
            )
        )
        return context


class TrainingPlanDetailView(LoginRequiredMixin, DetailView):
    model = TrainingPlan
    context_object_name = "trainingplan"

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return TrainingPlan.objects.filter(profile=profile).select_related("sport", "coach")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["phases"] = self.object.phases.prefetch_related("planned_sessions").all()
        context["planned_sessions"] = (
            self.object.planned_sessions.select_related("phase")
            .prefetch_related("exercises__exercise")
            .all()
        )
        context["coach_notes"] = self.object.coaching_assignments.select_related(
            "relationship"
        )
        return context


class TrainingPlanCreateView(LoginRequiredMixin, CreateView):
    model = TrainingPlan
    form_class = TrainingPlanForm
    context_object_name = "trainingplan"
    success_url = reverse_lazy("training:trainingplan_list")

    def form_valid(self, form):
        profile = get_object_or_404(Profile, user=self.request.user)
        form.instance.profile = profile
        return super().form_valid(form)


class TrainingPlanUpdateView(LoginRequiredMixin, UpdateView):
    model = TrainingPlan
    form_class = TrainingPlanForm
    context_object_name = "trainingplan"
    success_url = reverse_lazy("training:trainingplan_list")

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return TrainingPlan.objects.filter(profile=profile)


class TrainingPlanDeleteView(LoginRequiredMixin, DeleteView):
    model = TrainingPlan
    context_object_name = "trainingplan"
    success_url = reverse_lazy("training:trainingplan_list")

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return TrainingPlan.objects.filter(profile=profile)


@login_required
def workoutsession_create(request):
    profile = get_object_or_404(Profile, user=request.user)
    if request.method == "POST":
        form = WorkoutSessionCreateForm(request.POST)
        if form.is_valid():
            session = form.save(commit=False)
            session.profile = profile
            session.save()
            messages.success(request, "Workout session logged.")
            return redirect("training:workoutsession_detail", pk=session.pk)
    else:
        form = WorkoutSessionCreateForm()
    return render(request, "training/workoutsession_form.html", {"form": form})


class WorkoutSessionDeleteView(LoginRequiredMixin, DeleteView):
    model = WorkoutSession
    template_name = "training/workoutsession_confirm_delete.html"
    context_object_name = "session"
    success_url = reverse_lazy("training:workoutsession_list")

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return WorkoutSession.objects.filter(profile=profile)


class WorkoutSessionDetailView(LoginRequiredMixin, DetailView):
    model = WorkoutSession
    context_object_name = "session"

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return WorkoutSession.objects.filter(profile=profile).prefetch_related(
            "entries__exercise", "partners__user"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["entry_form"] = WorkoutEntryCreateForm()
        context["partner_form"] = WorkoutPartnerForm()
        from .selectors import group_workout_entries_by_exercise
        context["entries_by_exercise"] = group_workout_entries_by_exercise(self.object)
        return context


@login_required
def workoutentry_create(request, pk):
    profile = get_object_or_404(Profile, user=request.user)
    session = get_object_or_404(WorkoutSession, pk=pk, profile=profile)
    if request.method == "POST":
        form = WorkoutEntryCreateForm(request.POST)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.session = session
            entry.save()
            messages.success(request, "Exercise set added.")
        else:
            for error in form.non_field_errors():
                messages.error(request, error)
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{form.fields[field].label}: {error}")
    return redirect("training:workoutsession_detail", pk=session.pk)


@login_required
def workoutpartner_create(request, pk):
    profile = get_object_or_404(Profile, user=request.user)
    session = get_object_or_404(WorkoutSession, pk=pk, profile=profile)
    if request.method == "POST":
        form = WorkoutPartnerForm(request.POST)
        if form.is_valid():
            partner = form.save(commit=False)
            partner.session = session
            partner.save()
            messages.success(request, "Training partner added.")
        else:
            for error in form.non_field_errors():
                messages.error(request, error)
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{form.fields[field].label}: {error}")
    return redirect("training:workoutsession_detail", pk=session.pk)


@login_required
def workoutsession_export(request):
    """Export the signed-in athlete's workout sessions as CSV/XLSX."""
    from core.exports import export_response

    profile = get_object_or_404(Profile, user=request.user)
    sessions = WorkoutSessionFilterSet(
        request.GET or None,
        queryset=WorkoutSession.objects.filter(profile=profile)
        .select_related("planned_session")
        .prefetch_related("entries"),
    ).qs.order_by("-started_at")
    header = ["title", "started_at", "ended_at", "status", "exercise_sets", "notes"]
    rows = [
        [
            s.title or "Workout",
            s.started_at.isoformat(),
            s.ended_at.isoformat() if s.ended_at else "",
            "Finished" if s.is_finished else "In progress",
            len(s.entries.all()),
            s.notes,
        ]
        for s in sessions
    ]
    fmt = request.GET.get("format", "csv")
    if fmt not in ("csv", "xlsx"):
        fmt = "csv"
    return export_response(f"workout-sessions.{fmt}", header, rows, fmt=fmt)


def _owned_plan(request, pk):
    profile = get_object_or_404(Profile, user=request.user)
    return get_object_or_404(TrainingPlan, pk=pk, profile=profile)


def _owned_phase(request, plan_pk, phase_id):
    return get_object_or_404(
        TrainingPhase,
        pk=phase_id,
        plan_id=plan_pk,
        plan__profile__user=request.user,
    )


def _owned_planned_session(request, plan_pk, session_id):
    return get_object_or_404(
        PlannedSession,
        pk=session_id,
        plan_id=plan_pk,
        plan__profile__user=request.user,
    )


def _owned_session_exercise(request, plan_pk, session_id, item_id):
    return get_object_or_404(
        PlannedSessionExercise,
        pk=item_id,
        session_id=session_id,
        session__plan_id=plan_pk,
        session__plan__profile__user=request.user,
    )


@login_required
def trainingphase_create(request, pk):
    plan = _owned_plan(request, pk)
    if request.method == "POST":
        form = TrainingPhaseForm(request.POST)
        if form.is_valid():
            phase = form.save(commit=False)
            phase.plan = plan
            phase.save()
            messages.success(request, "Training phase added.")
            return redirect("training:trainingplan_detail", pk=plan.pk)
    else:
        form = TrainingPhaseForm()
    return render(
        request,
        "training/plan_structure_form.html",
        {"form": form, "plan": plan, "title": "Add training phase"},
    )


@login_required
def trainingphase_update(request, plan_pk, phase_id):
    phase = _owned_phase(request, plan_pk, phase_id)
    plan = phase.plan
    if request.method == "POST":
        form = TrainingPhaseForm(request.POST, instance=phase)
        if form.is_valid():
            form.save()
            messages.success(request, "Training phase updated.")
            return redirect("training:trainingplan_detail", pk=plan.pk)
    else:
        form = TrainingPhaseForm(instance=phase)
    return render(
        request,
        "training/plan_structure_form.html",
        {"form": form, "plan": plan, "title": "Edit training phase"},
    )


@login_required
@require_POST
def trainingphase_delete(request, plan_pk, phase_id):
    phase = _owned_phase(request, plan_pk, phase_id)
    plan_pk = phase.plan_id
    phase.delete()
    messages.success(request, "Training phase deleted.")
    return redirect("training:trainingplan_detail", pk=plan_pk)


@login_required
def plannedsession_create(request, pk):
    plan = _owned_plan(request, pk)
    if request.method == "POST":
        form = PlannedSessionForm(request.POST, plan=plan)
        if form.is_valid():
            session = form.save(commit=False)
            session.plan = plan
            session.save()
            messages.success(request, "Planned session added.")
            return redirect("training:trainingplan_detail", pk=plan.pk)
    else:
        form = PlannedSessionForm(plan=plan)
    return render(
        request,
        "training/plan_structure_form.html",
        {"form": form, "plan": plan, "title": "Add planned session"},
    )


@login_required
def plannedsession_update(request, plan_pk, session_id):
    session = _owned_planned_session(request, plan_pk, session_id)
    plan = session.plan
    if request.method == "POST":
        form = PlannedSessionForm(request.POST, instance=session, plan=plan)
        if form.is_valid():
            form.save()
            messages.success(request, "Planned session updated.")
            return redirect("training:trainingplan_detail", pk=plan.pk)
    else:
        form = PlannedSessionForm(instance=session, plan=plan)
    return render(
        request,
        "training/plan_structure_form.html",
        {"form": form, "plan": plan, "title": "Edit planned session"},
    )


@login_required
@require_POST
def plannedsession_delete(request, plan_pk, session_id):
    session = _owned_planned_session(request, plan_pk, session_id)
    plan_pk = session.plan_id
    session.delete()
    messages.success(request, "Planned session deleted.")
    return redirect("training:trainingplan_detail", pk=plan_pk)


@login_required
def plannedsessionexercise_create(request, plan_pk, session_id):
    session = _owned_planned_session(request, plan_pk, session_id)
    plan = session.plan
    if request.method == "POST":
        form = PlannedSessionExerciseForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.session = session
            item.save()
            messages.success(request, "Exercise added to session.")
            return redirect("training:trainingplan_detail", pk=plan.pk)
    else:
        form = PlannedSessionExerciseForm()
    return render(
        request,
        "training/plan_structure_form.html",
        {
            "form": form,
            "plan": plan,
            "title": f"Add exercise to {session.title}",
        },
    )


@login_required
def plannedsessionexercise_update(request, plan_pk, session_id, item_id):
    item = _owned_session_exercise(request, plan_pk, session_id, item_id)
    plan = item.session.plan
    if request.method == "POST":
        form = PlannedSessionExerciseForm(request.POST, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, "Planned exercise updated.")
            return redirect("training:trainingplan_detail", pk=plan.pk)
    else:
        form = PlannedSessionExerciseForm(instance=item)
    return render(
        request,
        "training/plan_structure_form.html",
        {
            "form": form,
            "plan": plan,
            "title": f"Edit exercise in {item.session.title}",
        },
    )


@login_required
@require_POST
def plannedsessionexercise_delete(request, plan_pk, session_id, item_id):
    item = _owned_session_exercise(request, plan_pk, session_id, item_id)
    plan_pk = item.session.plan_id
    item.delete()
    messages.success(request, "Exercise removed from session.")
    return redirect("training:trainingplan_detail", pk=plan_pk)


workoutsession_list = WorkoutSessionListView.as_view()
workoutsession_detail = WorkoutSessionDetailView.as_view()
workoutsession_delete = WorkoutSessionDeleteView.as_view()
trainingplan_list = TrainingPlanListView.as_view()
trainingplan_detail = TrainingPlanDetailView.as_view()
trainingplan_create = TrainingPlanCreateView.as_view()
trainingplan_update = TrainingPlanUpdateView.as_view()
trainingplan_delete = TrainingPlanDeleteView.as_view()
exercise_list = ExerciseListView.as_view()
exercise_detail = ExerciseDetailView.as_view()
exercise_create = ExerciseCreateView.as_view()
exercise_update = ExerciseUpdateView.as_view()
exercise_delete = ExerciseDeleteView.as_view()
