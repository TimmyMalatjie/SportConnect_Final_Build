from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView

from core.permissions import CapabilityRequiredMixin, capability_required, has_capability
from core.view_mixins import apply_search, status_tab_context
from .forms import AppealForm, ModerationCaseActionForm, ReportForm, SuspensionCreateForm
from .models import Appeal, ModerationCase, Report, Suspension
from .services import (
    apply_action,
    dismiss_case,
    lift_suspension,
    open_case,
    resolve_case,
    reverse_case_enforcement,
    submit_report,
    suspend_user,
)

User = get_user_model()


class StaffRequiredMixin(CapabilityRequiredMixin):
    capability = "moderation.review"


class ReportListView(LoginRequiredMixin, ListView):
    model = Report
    paginate_by = 20
    context_object_name = "report_list"

    def get_queryset(self):
        queryset = (
            Report.objects.filter(reporter=self.request.user)
            .select_related("moderation_case")
        )
        queryset = apply_search(queryset, self.request, ["reason", "details", "reporter__username"])
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in Report.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Report.Status.choices,
            )
        )
        return context


@login_required
def report_create(request):
    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            ct = form.cleaned_data["content_type_str"]  # already a ContentType instance
            model_class = ct.model_class()
            try:
                content_object = model_class.objects.get(pk=form.cleaned_data["object_id"])
            except (model_class.DoesNotExist, Exception):
                messages.error(request, "The reported content could not be found.")
                return redirect(request.POST.get("next") or "moderation:report_list")
            submit_report(
                reporter=request.user,
                content_object=content_object,
                reason=form.cleaned_data["reason"],
                details=form.cleaned_data.get("details", ""),
            )
            messages.success(request, "Your report has been submitted. Thank you for helping keep SportConnect safe.")
            return redirect(request.POST.get("next") or "moderation:report_list")
        return render(request, "moderation/report_form.html", {"form": form})
    form = ReportForm(initial={
        "content_type_str": request.GET.get("content_type", ""),
        "object_id": request.GET.get("object_id", ""),
    })
    return render(request, "moderation/report_form.html", {"form": form})


def guidelines(request):
    """Public community guidelines page."""
    return render(request, "moderation/guidelines.html")


def safety_center(request):
    """Public safety centre hub: reporting, standards, emergency and support info."""
    return render(request, "moderation/safety_center.html")


class ReportQueueView(StaffRequiredMixin, ListView):
    """Staff triage queue: reports not yet attached to a case."""
    model = Report
    template_name = "moderation/report_queue.html"
    context_object_name = "report_list"
    paginate_by = 30

    def get_queryset(self):
        queryset = (
            Report.objects.filter(moderation_case__isnull=True)
            .select_related("reporter", "moderation_case")
            .order_by("created_at")
        )
        queryset = apply_search(queryset, self.request, ["reason", "details", "reporter__username"])
        self._base_qs = queryset
        status = self.request.GET.get("status", Report.Status.OPEN)
        if status in Report.Status.values:
            queryset = queryset.filter(status=status)
        else:
            status = Report.Status.OPEN
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", Report.Status.OPEN),
                Report.Status.choices,
            )
        )
        context["open_case_url"] = "moderation:moderation_case_open"
        return context


class ModerationCaseListView(StaffRequiredMixin, ListView):
    model = ModerationCase
    template_name = "moderation/moderationcase_list.html"
    context_object_name = "case_list"
    paginate_by = 30

    def get_queryset(self):
        queryset = ModerationCase.objects.prefetch_related("reports").order_by("-created_at")
        queryset = apply_search(queryset, self.request, ["summary", "subject_user__username", "assigned_to__username"])
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in ModerationCase.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                ModerationCase.Status.choices,
            )
        )
        return context


class ModerationCaseDetailView(StaffRequiredMixin, DetailView):
    model = ModerationCase
    template_name = "moderation/moderationcase_detail.html"
    context_object_name = "case"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["reports"] = self.object.reports.select_related("reporter", "content_type")
        context["actions"] = self.object.actions.select_related("moderator")
        context["appeals"] = self.object.appeals.select_related("user")
        context["action_form"] = ModerationCaseActionForm()
        return context


@login_required
@capability_required("moderation.review")
@require_POST
def moderation_case_open(request):
    report_ids = request.POST.getlist("report_ids")
    reports = Report.objects.filter(pk__in=report_ids, moderation_case__isnull=True)
    if reports.exists():
        case = open_case(list(reports), summary=request.POST.get("summary", ""), assigned_to=request.user)
        messages.success(request, f"Case #{case.pk} opened.")
        return redirect("moderation:moderationcase_detail", pk=case.pk)
    messages.error(request, "No unassigned reports selected.")
    return redirect("moderation:moderationcase_list")


@login_required
@capability_required("moderation.review")
@require_POST
def moderation_case_action(request, pk):
    case = get_object_or_404(ModerationCase, pk=pk)
    form = ModerationCaseActionForm(request.POST)
    if form.is_valid():
        apply_action(case, request.user, form.cleaned_data["action"], form.cleaned_data["reason"])
        messages.success(request, "Action applied.")
    return redirect("moderation:moderationcase_detail", pk=pk)


@login_required
@capability_required("moderation.review")
@require_POST
def moderation_case_resolve(request, pk):
    case = get_object_or_404(ModerationCase, pk=pk)
    form = ModerationCaseActionForm(request.POST)
    if form.is_valid():
        resolve_case(case, request.user, form.cleaned_data["action"], form.cleaned_data["reason"])
        messages.success(request, "Case resolved.")
    return redirect("moderation:moderationcase_detail", pk=pk)


@login_required
@capability_required("moderation.review")
@require_POST
def moderation_case_dismiss(request, pk):
    case = get_object_or_404(ModerationCase, pk=pk)
    dismiss_case(case)
    messages.success(request, "Case dismissed.")
    return redirect("moderation:moderationcase_detail", pk=pk)


def _can_appeal(user, case):
    if case.subject_user_id == user.pk:
        return True
    if case.subject_user_id is not None:
        return False
    return user.suspensions.filter(is_active=True).exists() and case.status in (
        ModerationCase.Status.ACTIONED,
        ModerationCase.Status.ESCALATED,
    )


@login_required
def appeal_create(request, case_id):
    case = get_object_or_404(ModerationCase, pk=case_id)
    if not _can_appeal(request.user, case):
        messages.error(request, "You are not eligible to appeal this case.")
        return redirect("moderation:appeal_list")
    if case.appeals.filter(user=request.user).exists():
        messages.info(request, "You have already submitted an appeal for this case.")
        return redirect("moderation:appeal_list")
    if request.method == "POST":
        form = AppealForm(request.POST)
        if form.is_valid():
            Appeal.objects.create(user=request.user, moderation_case=case, body=form.cleaned_data["body"])
            messages.success(request, "Appeal submitted.")
            return redirect("moderation:appeal_list")
    else:
        form = AppealForm()
    return render(request, "moderation/appeal_form.html", {"form": form, "case": case})


class AppealListView(LoginRequiredMixin, ListView):
    model = Appeal
    template_name = "moderation/appeal_list.html"
    context_object_name = "appeal_list"

    def get_queryset(self):
        qs = Appeal.objects.select_related("moderation_case", "user")
        if not has_capability(self.request.user, "moderation.review"):
            qs = qs.filter(user=self.request.user)
        qs = apply_search(qs, self.request, ["body", "user__username"])
        self._base_qs = qs
        qs = qs.order_by("-created_at")
        status = self.request.GET.get("status", "")
        if status in Appeal.Status.values:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Appeal.Status.choices,
            )
        )
        return context


@login_required
@capability_required("moderation.review")
@require_POST
def appeal_review(request, pk):
    appeal = get_object_or_404(Appeal, pk=pk)
    status = request.POST.get("status")
    if status in Appeal.Status.values:
        appeal.status = status
        appeal.reviewed_by = request.user
        appeal.reviewed_at = timezone.now()
        appeal.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])
        if status == Appeal.Status.OVERTURNED:
            reverse_case_enforcement(appeal.moderation_case, appeal.reviewed_by)
        from notifications.services import send_notification

        send_notification(
            appeal.user,
            "moderation",
            f"Appeal {appeal.get_status_display().lower()}",
            body=f"Your appeal on case #{appeal.moderation_case_id} was reviewed: {appeal.get_status_display()}.",
            url="/moderation/appeals/",
            content_object=appeal,
        )
        messages.success(request, "Appeal updated.")
    return redirect("moderation:appeal_list")


class SuspensionListView(StaffRequiredMixin, ListView):
    model = Suspension
    template_name = "moderation/suspension_list.html"
    context_object_name = "suspension_list"

    def get_queryset(self):
        queryset = Suspension.objects.select_related("user", "issued_by").order_by("-starts_at")
        active = self.request.GET.get("active", "1")
        if active == "0":
            queryset = queryset.filter(is_active=False)
        else:
            queryset = queryset.filter(is_active=True)
        self._base_qs = Suspension.objects.all()
        return apply_search(
            queryset,
            self.request,
            ["user__username", "reason"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = SuspensionCreateForm()
        active = self.request.GET.get("active", "1")
        context["param"] = "active"
        context["current"] = active if active in ("0", "1") else "1"
        context["items"] = [
            {"value": "1", "label": "Active", "count": self._base_qs.filter(is_active=True).count()},
            {"value": "0", "label": "Lifted / expired", "count": self._base_qs.filter(is_active=False).count()},
        ]
        context["show_all"] = False
        return context


@login_required
@capability_required("moderation.review")
@require_POST
def suspension_create(request):
    form = SuspensionCreateForm(request.POST)
    if form.is_valid():
        user = User.objects.filter(username=form.cleaned_data["username"]).first()
        if user:
            suspend_user(user, form.cleaned_data["reason"], request.user, ends_at=form.cleaned_data.get("ends_at"))
            messages.success(request, "User suspended.")
        else:
            messages.error(request, "User not found.")
    return redirect("moderation:suspension_list")


@login_required
@capability_required("moderation.review")
@require_POST
def suspension_lift(request, pk):
    suspension = get_object_or_404(Suspension, pk=pk)
    lift_suspension(suspension, by=request.user)
    messages.success(request, "Suspension lifted.")
    return redirect("moderation:suspension_list")


report_queue = ReportQueueView.as_view()
report_list = ReportListView.as_view()
moderationcase_list = ModerationCaseListView.as_view()
moderationcase_detail = ModerationCaseDetailView.as_view()
appeal_list = AppealListView.as_view()
suspension_list = SuspensionListView.as_view()
