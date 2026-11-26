import csv
import io
import zipfile

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.view_mixins import apply_search, status_tab_context

from profiles.models import Profile

from .forms import (
    BodyMeasurementForm,
    CompetitionEntryCreateForm,
    CompetitionEntryForm,
    GoalCreateForm,
    GoalMilestoneCreateForm,
    GoalUpdateForm,
    PerformanceMetricForm,
    PersonalRecordForm,
    TrainingLoadSnapshotForm,
)
from .models import (
    BodyMeasurement,
    CompetitionChecklistItem,
    CompetitionEntry,
    CompetitionReflection,
    Goal,
    GoalMilestone,
    PerformanceMetric,
    PersonalRecord,
    TrainingLoadSnapshot,
)
from .permissions import GoalOwnerRequiredMixin


class _ProfileOwnedMixin(LoginRequiredMixin):
    """Restrict queryset to records belonging to the request user's profile."""

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return self.model.objects.filter(profile=profile)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["item_label"] = self.model._meta.verbose_name
        return context


@login_required
def integrated_dashboard(request):
    profile = get_object_or_404(Profile, user=request.user)
    now = timezone.now()
    recent_load = profile.training_load_snapshots.order_by("-recorded_on")[:12]
    recent_metrics = profile.performance_metrics.select_related("metric_type").order_by(
        "-recorded_on"
    )[:20]
    records = profile.personal_records.select_related("metric_type").order_by(
        "-achieved_on"
    )
    goals = profile.goals.prefetch_related("milestones").order_by("ends_on", "-created_at")
    upcoming_competitions = profile.competition_entries.select_related("event").filter(
        event__starts_at__gte=now
    ).exclude(status=CompetitionEntry.Status.CANCELLED).order_by("event__starts_at")[:10]
    past_competitions = profile.competition_entries.select_related("event").filter(
        event__starts_at__lt=now
    ).order_by("-event__starts_at")[:10]
    from training.models import WorkoutSession
    recent_workouts = WorkoutSession.objects.filter(profile=profile).select_related(
        "planned_session"
    ).prefetch_related("entries", "entries__exercise").order_by("-started_at")[:10]

    load_values = [
        float(s.value) for s in reversed(list(recent_load))
    ]

    from datetime import timedelta

    from django.db.models import Count
    from django.db.models.functions import TruncWeek

    week_start = (now - timedelta(weeks=7)).date()
    week_start = week_start - timedelta(days=week_start.weekday())
    weekly_counts = {
        row["week"].date(): row["total"]
        for row in WorkoutSession.objects.filter(
            profile=profile, started_at__gte=now - timedelta(weeks=8)
        )
        .annotate(week=TruncWeek("started_at"))
        .values("week")
        .annotate(total=Count("pk"))
    }
    weekly_sessions = []
    for i in range(8):
        day = week_start + timedelta(weeks=i)
        weekly_sessions.append(
            {"week": day.isoformat(), "sessions": weekly_counts.get(day, 0)}
        )

    goal_progress = []
    for goal in goals:
        milestones = list(goal.milestones.all())
        if milestones:
            done = sum(bool(m.completed_on) for m in milestones)
            progress = round(done * 100 / len(milestones))
        else:
            progress = 100 if goal.status == Goal.Status.COMPLETED else 0
        goal_progress.append({"title": goal.title, "progress": progress})

    return render(
        request,
        "athletes/dashboard.html",
        {
            "profile": profile,
            "recent_load": recent_load,
            "recent_metrics": recent_metrics,
            "records": records,
            "goals": goals,
            "upcoming_competitions": upcoming_competitions,
            "past_competitions": past_competitions,
            "recent_workouts": recent_workouts,
            "load_sparkline": load_values,
            "load_latest": load_values[-1] if load_values else None,
            "weekly_sessions": weekly_sessions,
            "goal_progress": goal_progress,
        },
    )


class GoalListView(LoginRequiredMixin, ListView):
    model = Goal
    paginate_by = 20
    context_object_name = "goal_list"

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        queryset = apply_search(
            Goal.objects.filter(profile=profile).prefetch_related("milestones"),
            self.request,
            ["title", "description"],
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in Goal.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Goal.Status.choices,
            )
        )
        return context


class GoalCreateView(LoginRequiredMixin, CreateView):
    model = Goal
    form_class = GoalCreateForm
    template_name = "athletes/goal_form.html"
    success_url = reverse_lazy("athletes:goal_list")

    def form_valid(self, form):
        form.instance.profile = get_object_or_404(Profile, user=self.request.user)
        response = super().form_valid(form)
        messages.success(self.request, "Goal created.")
        return response


class GoalUpdateView(LoginRequiredMixin, GoalOwnerRequiredMixin, UpdateView):
    model = Goal
    form_class = GoalUpdateForm
    template_name = "athletes/goal_form.html"
    context_object_name = "goal"
    success_url = reverse_lazy("athletes:goal_list")

    def get_queryset(self):
        return Goal.objects.select_related("profile", "profile__user")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Goal updated.")
        return response


class GoalDeleteView(LoginRequiredMixin, GoalOwnerRequiredMixin, DeleteView):
    model = Goal
    template_name = "athletes/goal_confirm_delete.html"
    context_object_name = "goal"
    success_url = reverse_lazy("athletes:goal_list")

    def get_queryset(self):
        return Goal.objects.select_related("profile", "profile__user")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Goal deleted.")
        return response


class PersonalRecordListView(LoginRequiredMixin, ListView):
    model = PersonalRecord
    paginate_by = 20
    context_object_name = "personalrecord_list"

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return apply_search(
            PersonalRecord.objects.filter(profile=profile).select_related(
                "metric_type"
            ),
            self.request,
            ["metric_type__name", "metric_type__category", "timing_chip_id"],
        )


class PersonalRecordCreateView(_ProfileOwnedMixin, CreateView):
    model = PersonalRecord
    form_class = PersonalRecordForm
    template_name = "athletes/item_form.html"
    list_url_name = "athletes:personalrecord_list"
    success_url = reverse_lazy("athletes:personalrecord_list")

    def form_valid(self, form):
        form.instance.profile = get_object_or_404(Profile, user=self.request.user)
        form.instance.unit = form.instance.metric_type.unit
        messages.success(self.request, "Personal record added.")
        return super().form_valid(form)


class PersonalRecordUpdateView(_ProfileOwnedMixin, UpdateView):
    model = PersonalRecord
    form_class = PersonalRecordForm
    template_name = "athletes/item_form.html"
    list_url_name = "athletes:personalrecord_list"
    success_url = reverse_lazy("athletes:personalrecord_list")

    def form_valid(self, form):
        form.instance.unit = form.instance.metric_type.unit
        messages.success(self.request, "Personal record updated.")
        return super().form_valid(form)


class PersonalRecordDeleteView(_ProfileOwnedMixin, DeleteView):
    model = PersonalRecord
    template_name = "athletes/item_confirm_delete.html"
    list_url_name = "athletes:personalrecord_list"
    success_url = reverse_lazy("athletes:personalrecord_list")


class PerformanceMetricListView(_ProfileOwnedMixin, ListView):
    model = PerformanceMetric
    paginate_by = 30
    context_object_name = "performancemetric_list"

    def get_queryset(self):
        return apply_search(
            super().get_queryset().select_related("metric_type"),
            self.request,
            ["metric_type__name", "metric_type__category", "source"],
        )


class PerformanceMetricCreateView(_ProfileOwnedMixin, CreateView):
    model = PerformanceMetric
    form_class = PerformanceMetricForm
    template_name = "athletes/item_form.html"
    list_url_name = "athletes:performancemetric_list"
    success_url = reverse_lazy("athletes:performancemetric_list")

    def form_valid(self, form):
        form.instance.profile = get_object_or_404(Profile, user=self.request.user)
        form.instance.unit = form.instance.metric_type.unit
        messages.success(self.request, "Metric recorded.")
        return super().form_valid(form)


class PerformanceMetricUpdateView(_ProfileOwnedMixin, UpdateView):
    model = PerformanceMetric
    form_class = PerformanceMetricForm
    template_name = "athletes/item_form.html"
    list_url_name = "athletes:performancemetric_list"
    success_url = reverse_lazy("athletes:performancemetric_list")

    def form_valid(self, form):
        form.instance.unit = form.instance.metric_type.unit
        messages.success(self.request, "Metric updated.")
        return super().form_valid(form)


class PerformanceMetricDeleteView(_ProfileOwnedMixin, DeleteView):
    model = PerformanceMetric
    template_name = "athletes/item_confirm_delete.html"
    list_url_name = "athletes:performancemetric_list"
    success_url = reverse_lazy("athletes:performancemetric_list")


class TrainingLoadSnapshotListView(_ProfileOwnedMixin, ListView):
    model = TrainingLoadSnapshot
    paginate_by = 30
    context_object_name = "trainingloadsnapshot_list"

    def get_queryset(self):
        return apply_search(
            super().get_queryset(), self.request, ["source", "unit"]
        )


class TrainingLoadSnapshotCreateView(_ProfileOwnedMixin, CreateView):
    model = TrainingLoadSnapshot
    form_class = TrainingLoadSnapshotForm
    template_name = "athletes/item_form.html"
    list_url_name = "athletes:trainingloadsnapshot_list"
    success_url = reverse_lazy("athletes:trainingloadsnapshot_list")

    def form_valid(self, form):
        form.instance.profile = get_object_or_404(Profile, user=self.request.user)
        messages.success(self.request, "Training load recorded.")
        return super().form_valid(form)


class TrainingLoadSnapshotUpdateView(_ProfileOwnedMixin, UpdateView):
    model = TrainingLoadSnapshot
    form_class = TrainingLoadSnapshotForm
    template_name = "athletes/item_form.html"
    list_url_name = "athletes:trainingloadsnapshot_list"
    success_url = reverse_lazy("athletes:trainingloadsnapshot_list")

    def form_valid(self, form):
        messages.success(self.request, "Training load updated.")
        return super().form_valid(form)


class TrainingLoadSnapshotDeleteView(_ProfileOwnedMixin, DeleteView):
    model = TrainingLoadSnapshot
    template_name = "athletes/item_confirm_delete.html"
    list_url_name = "athletes:trainingloadsnapshot_list"
    success_url = reverse_lazy("athletes:trainingloadsnapshot_list")


class CompetitionEntryListView(_ProfileOwnedMixin, ListView):
    model = CompetitionEntry
    paginate_by = 20
    context_object_name = "competitionentry_list"

    def get_queryset(self):
        queryset = apply_search(
            super().get_queryset().select_related("event"),
            self.request,
            ["event__title", "result_notes", "bib_number"],
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in CompetitionEntry.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                CompetitionEntry.Status.choices,
            )
        )
        return context


class CompetitionEntryCreateView(_ProfileOwnedMixin, CreateView):
    model = CompetitionEntry
    form_class = CompetitionEntryCreateForm
    template_name = "athletes/competitionentry_form.html"
    list_url_name = "athletes:competitionentry_list"
    success_url = reverse_lazy("athletes:competitionentry_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["event"].queryset = form.fields["event"].queryset.order_by("-starts_at")
        return form

    def form_valid(self, form):
        form.instance.profile = get_object_or_404(Profile, user=self.request.user)
        messages.success(self.request, "Competition entry added.")
        return super().form_valid(form)


class CompetitionEntryUpdateView(_ProfileOwnedMixin, UpdateView):
    model = CompetitionEntry
    form_class = CompetitionEntryForm
    template_name = "athletes/competitionentry_form.html"
    list_url_name = "athletes:competitionentry_list"
    success_url = reverse_lazy("athletes:competitionentry_list")

    def form_valid(self, form):
        messages.success(self.request, "Competition entry updated.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["checklist_items"] = self.object.checklist_items.all()
        context["reflection"] = getattr(self.object, "reflection", None)
        return context


class CompetitionEntryDeleteView(_ProfileOwnedMixin, DeleteView):
    model = CompetitionEntry
    template_name = "athletes/item_confirm_delete.html"
    list_url_name = "athletes:competitionentry_list"
    success_url = reverse_lazy("athletes:competitionentry_list")


@login_required
@require_POST
def competitionchecklist_toggle(request, pk):
    profile = get_object_or_404(Profile, user=request.user)
    item = get_object_or_404(
        CompetitionChecklistItem,
        pk=pk,
        entry__profile=profile,
    )
    item.is_completed = not item.is_completed
    item.save(update_fields=["is_completed", "updated_at"])
    return redirect("athletes:competitionentry_update", pk=item.entry.pk)


@login_required
@require_POST
def competitionchecklist_create(request, entry_pk):
    profile = get_object_or_404(Profile, user=request.user)
    entry = get_object_or_404(CompetitionEntry, pk=entry_pk, profile=profile)
    title = request.POST.get("title", "").strip()
    if title:
        position = entry.checklist_items.count()
        CompetitionChecklistItem.objects.create(
            entry=entry,
            title=title,
            position=position,
        )
        messages.success(request, "Preparation checklist item added.")
    else:
        messages.error(request, "Enter a checklist item.")
    return redirect("athletes:competitionentry_update", pk=entry.pk)


@login_required
@require_POST
def competitionreflection_save(request, entry_pk):
    profile = get_object_or_404(Profile, user=request.user)
    entry = get_object_or_404(CompetitionEntry, pk=entry_pk, profile=profile)
    body = request.POST.get("body", "").strip()
    rating = request.POST.get("rating")
    rating_value = int(rating) if rating and rating.isdigit() else None
    if body:
        reflection, _ = CompetitionReflection.objects.update_or_create(
            entry=entry,
            defaults={"body": body, "rating": rating_value},
        )
        messages.success(request, "Competition reflection saved.")
    else:
        messages.error(request, "Add a reflection before saving.")
    return redirect("athletes:competitionentry_update", pk=entry.pk)


@login_required
def progress_charts(request):
    from django.http import JsonResponse
    from django.utils.dateparse import parse_date

    profile = get_object_or_404(Profile, user=request.user)
    if request.GET.get("format") == "json":
        start = parse_date(request.GET.get("start") or "")
        end = parse_date(request.GET.get("end") or "")

        def _in_range(qs, field):
            if start:
                qs = qs.filter(**{f"{field}__gte": start})
            if end:
                qs = qs.filter(**{f"{field}__lte": end})
            return qs

        weight = list(
            _in_range(profile.body_measurements.filter(kind="weight"), "measured_on")
            .order_by("measured_on")
            .values("measured_on", "value", "unit")[:200]
        )
        body_fat = list(
            _in_range(profile.body_measurements.filter(kind="body_fat"), "measured_on")
            .order_by("measured_on")
            .values("measured_on", "value", "unit")[:200]
        )
        metrics = {}
        for m in _in_range(profile.performance_metrics.select_related("metric_type"), "recorded_on").order_by("recorded_on")[:500]:
            name = m.metric_type.name
            metrics.setdefault(name, {"unit": m.unit, "points": []})["points"].append(
                {"date": m.recorded_on.isoformat(), "value": float(m.value)}
            )
        personal_records = list(
            profile.personal_records.select_related("metric_type")
            .order_by("-achieved_on")
            .values(
                "metric_type__name",
                "achieved_on",
                "value",
                "unit",
            )[:200]
        )
        training_load = list(
            _in_range(profile.training_load_snapshots, "recorded_on")
            .order_by("recorded_on")
            .values("recorded_on", "value", "unit", "source")[:500]
        )
        from collections import defaultdict
        seasons = defaultdict(lambda: {"competitions": 0, "completions": 0})
        for entry in profile.competition_entries.select_related("event"):
            year = entry.event.starts_at.year
            seasons[str(year)]["competitions"] += 1
            if entry.status == CompetitionEntry.Status.COMPLETED:
                seasons[str(year)]["completions"] += 1

        granularity = request.GET.get("granularity", "")
        if granularity in ("week", "month"):
            from analytics.aggregation import resample_grouped, resample_points

            def _regroup(points, date_key):
                rows = []
                for unit, series in resample_grouped(
                    points, freq=granularity, date_key=date_key
                ).items():
                    for point in series:
                        rows.append(
                            {
                                date_key: point["date"],
                                "value": point["value"],
                                "unit": unit,
                            }
                        )
                return sorted(rows, key=lambda r: r[date_key])

            weight = _regroup(weight, "measured_on")
            body_fat = _regroup(body_fat, "measured_on")
            for series in metrics.values():
                series["points"] = resample_points(
                    series["points"], freq=granularity
                )
            training_load = _regroup(training_load, "recorded_on")
            for row in training_load:
                row["source"] = "weekly" if granularity == "week" else "monthly"

        return JsonResponse({
            "weight": weight, "body_fat": body_fat, "metrics": metrics,
            "personal_records": personal_records,
            "training_load": training_load,
            "seasons": dict(seasons),
        })
    return render(request, "athletes/progress.html")


def _export_sections(profile):
    """Yield (filename, header, rows) for each exportable training dataset."""
    yield (
        "performance_metrics.csv",
        ["date", "metric", "value", "unit", "source"],
        [
            [
                m.recorded_on.isoformat(),
                m.metric_type.name,
                m.value,
                m.unit,
                m.source,
            ]
            for m in profile.performance_metrics.select_related("metric_type").order_by("recorded_on")
        ],
    )
    yield (
        "personal_records.csv",
        ["date", "metric", "value", "unit", "verified", "official_result_url"],
        [
            [
                r.achieved_on.isoformat(),
                r.metric_type.name,
                r.value,
                r.unit,
                r.is_verified,
                r.official_result_url,
            ]
            for r in profile.personal_records.select_related("metric_type").order_by("achieved_on")
        ],
    )
    yield (
        "body_measurements.csv",
        ["date", "kind", "value", "unit"],
        [
            [m.measured_on.isoformat(), m.get_kind_display(), m.value, m.unit]
            for m in profile.body_measurements.order_by("measured_on")
        ],
    )
    yield (
        "training_load.csv",
        ["date", "value", "unit", "source"],
        [
            [s.recorded_on.isoformat(), s.value, s.unit, s.source]
            for s in profile.training_load_snapshots.order_by("recorded_on")
        ],
    )
    yield (
        "competition_entries.csv",
        ["event", "event_date", "status", "bib_number", "placement", "result_notes"],
        [
            [
                e.event.title,
                e.event.starts_at.date().isoformat() if e.event.starts_at else "",
                e.get_status_display(),
                e.bib_number,
                e.placement if e.placement is not None else "",
                e.result_notes,
            ]
            for e in profile.competition_entries.select_related("event").order_by("event__starts_at")
        ],
    )


def _csv_text(header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()


@login_required
def progress_export(request):
    """Export the signed-in athlete's training data as CSV (or ZIP for all)."""
    profile = get_object_or_404(Profile, user=request.user)
    dataset = request.GET.get("dataset", "all")
    sections = {name: (header, rows) for name, header, rows in _export_sections(profile)}

    if dataset == "all":
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for filename, (header, rows) in sections.items():
                archive.writestr(filename, _csv_text(header, rows))
        response = HttpResponse(buffer.getvalue(), content_type="application/zip")
        response["Content-Disposition"] = (
            'attachment; filename="sportconnect-training-data.zip"'
        )
        return response

    dataset_files = {
        "metrics": "performance_metrics.csv",
        "records": "personal_records.csv",
        "measurements": "body_measurements.csv",
        "training_load": "training_load.csv",
        "competitions": "competition_entries.csv",
    }
    filename = dataset_files.get(dataset)
    if filename is None:
        filename, (header, rows) = next(iter(sections.items()))
    else:
        header, rows = sections[filename]

    export_format = request.GET.get("format", "csv")
    if export_format in ("xlsx", "json"):
        from core.exports import export_response

        stem = filename.rsplit(".", 1)[0]
        return export_response(
            f"{stem}.{export_format}", header, rows, fmt=export_format
        )

    response = HttpResponse(
        _csv_text(header, rows), content_type="text/csv; charset=utf-8"
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@login_required
@require_POST
def goalmilestone_create(request, goal_pk):
    profile = get_object_or_404(Profile, user=request.user)
    goal = get_object_or_404(Goal, pk=goal_pk, profile=profile)
    form = GoalMilestoneCreateForm(request.POST)
    if form.is_valid():
        milestone = form.save(commit=False)
        milestone.goal = goal
        milestone.save()
        messages.success(request, "Milestone added.")
    else:
        messages.error(request, "Could not add milestone. Check the fields and try again.")
    return redirect("athletes:goal_list")


@login_required
@require_POST
def goalmilestone_delete(request, pk):
    profile = get_object_or_404(Profile, user=request.user)
    milestone = get_object_or_404(GoalMilestone, pk=pk, goal__profile=profile)
    milestone.delete()
    messages.success(request, "Milestone deleted.")
    return redirect("athletes:goal_list")


@login_required
@require_POST
def goalmilestone_toggle(request, pk):
    profile = get_object_or_404(Profile, user=request.user)
    milestone = get_object_or_404(GoalMilestone, pk=pk, goal__profile=profile)
    if milestone.completed_on:
        milestone.completed_on = None
        milestone.save(update_fields=["completed_on", "updated_at"])
    else:
        milestone.mark_completed()
    return redirect("athletes:goal_list")


class BodyMeasurementListView(LoginRequiredMixin, ListView):
    model = BodyMeasurement
    paginate_by = 20

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return BodyMeasurement.objects.filter(profile=profile).order_by("-measured_on")


class BodyMeasurementDetailView(LoginRequiredMixin, DetailView):
    model = BodyMeasurement

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return BodyMeasurement.objects.filter(profile=profile)


class BodyMeasurementCreateView(LoginRequiredMixin, CreateView):
    model = BodyMeasurement
    form_class = BodyMeasurementForm
    success_url = reverse_lazy("athletes:bodymeasurement_list")

    def form_valid(self, form):
        profile = get_object_or_404(Profile, user=self.request.user)
        form.instance.profile = profile
        return super().form_valid(form)


class BodyMeasurementUpdateView(LoginRequiredMixin, UpdateView):
    model = BodyMeasurement
    form_class = BodyMeasurementForm
    success_url = reverse_lazy("athletes:bodymeasurement_list")

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return BodyMeasurement.objects.filter(profile=profile)


class BodyMeasurementDeleteView(LoginRequiredMixin, DeleteView):
    model = BodyMeasurement
    success_url = reverse_lazy("athletes:bodymeasurement_list")

    def get_queryset(self):
        profile = get_object_or_404(Profile, user=self.request.user)
        return BodyMeasurement.objects.filter(profile=profile)


goal_list = GoalListView.as_view()
goal_create = GoalCreateView.as_view()
goal_update = GoalUpdateView.as_view()
goal_delete = GoalDeleteView.as_view()
personalrecord_list = PersonalRecordListView.as_view()
personalrecord_create = PersonalRecordCreateView.as_view()
personalrecord_update = PersonalRecordUpdateView.as_view()
personalrecord_delete = PersonalRecordDeleteView.as_view()
performancemetric_list = PerformanceMetricListView.as_view()
performancemetric_create = PerformanceMetricCreateView.as_view()
performancemetric_update = PerformanceMetricUpdateView.as_view()
performancemetric_delete = PerformanceMetricDeleteView.as_view()
trainingloadsnapshot_list = TrainingLoadSnapshotListView.as_view()
trainingloadsnapshot_create = TrainingLoadSnapshotCreateView.as_view()
trainingloadsnapshot_update = TrainingLoadSnapshotUpdateView.as_view()
trainingloadsnapshot_delete = TrainingLoadSnapshotDeleteView.as_view()
competitionentry_list = CompetitionEntryListView.as_view()
competitionentry_create = CompetitionEntryCreateView.as_view()
competitionentry_update = CompetitionEntryUpdateView.as_view()
competitionentry_delete = CompetitionEntryDeleteView.as_view()
competitionchecklist_create = competitionchecklist_create
competitionchecklist_toggle = competitionchecklist_toggle
competitionreflection_save = competitionreflection_save
goalmilestone_create = goalmilestone_create
goalmilestone_delete = goalmilestone_delete
goalmilestone_toggle = goalmilestone_toggle
bodymeasurement_list = BodyMeasurementListView.as_view()
bodymeasurement_detail = BodyMeasurementDetailView.as_view()
bodymeasurement_create = BodyMeasurementCreateView.as_view()
bodymeasurement_update = BodyMeasurementUpdateView.as_view()
bodymeasurement_delete = BodyMeasurementDeleteView.as_view()
