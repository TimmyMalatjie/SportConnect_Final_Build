from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.managers import publicly_visible
from core.permissions import is_staff_or_owner
from core.view_mixins import ObjectPermissionMixin, OwnerScopedQuerysetMixin, apply_search

from .forms import (
    InterviewScheduleForm,
    JobAlertForm,
    JobApplicationForm,
    JobListingForm,
    ReferenceRequestForm,
)
from .exceptions import JobStateError
from .models import InterviewSchedule, JobAlert, JobApplication, JobListing, ReferenceRequest
from .services import (
    advance_application_status,
    submit_application,
    withdraw_application,
)

_PUBLIC_STATES = [
    JobListing.Status.ACTIVE,
    JobListing.Status.FILLED,
]


def _can_manage_listing(listing, user):
    return is_staff_or_owner(user, listing, "poster")


class _JobListingManagerRequiredMixin(LoginRequiredMixin, ObjectPermissionMixin):
    def check_object_permission(self, obj):
        return _can_manage_listing(obj, self.request.user)


class JobListingListView(ListView):
    model = JobListing
    paginate_by = 20

    def get_queryset(self):
        queryset = publicly_visible(
            JobListing.objects.visible_to(self.request.user),
            self.request.user,
            "poster",
            _PUBLIC_STATES,
        )
        search_term = self.request.GET.get("q", "").strip()
        if search_term:
            queryset = queryset.filter(
                Q(title__icontains=search_term)
                | Q(description__icontains=search_term)
                | Q(employer__name__icontains=search_term)
            )
        listing_type = self.request.GET.get("listing_type", "")
        if listing_type in JobListing.ListingType.values:
            queryset = queryset.filter(listing_type=listing_type)
        location = self.request.GET.get("location", "").strip()
        if location:
            queryset = queryset.filter(
                Q(location_text__icontains=location)
                | Q(city__name__icontains=location)
            )
        work_arrangement = self.request.GET.get("work_arrangement", "")
        if work_arrangement in JobListing.WorkArrangement.values:
            queryset = queryset.filter(work_arrangement=work_arrangement)
        experience_level = self.request.GET.get("experience_level", "")
        if experience_level in JobListing.ExperienceLevel.values:
            queryset = queryset.filter(experience_level=experience_level)
        salary_min = self.request.GET.get("salary_min")
        salary_max = self.request.GET.get("salary_max")
        if salary_min:
            queryset = queryset.filter(salary_max_amount__gte=salary_min)
        if salary_max:
            queryset = queryset.filter(salary_min_amount__lte=salary_max)
        company_size = self.request.GET.get("company_size", "").strip()
        if company_size:
            queryset = queryset.filter(company_size__icontains=company_size)
        employer_type = self.request.GET.get("employer_type", "").strip()
        if employer_type:
            queryset = queryset.filter(employer_type__icontains=employer_type)
        gig_category = self.request.GET.get("gig_category", "")
        gig_categories = [
            value for value, label in JobListing._meta.get_field("gig_category").choices
        ]
        if gig_category in gig_categories:
            queryset = queryset.filter(gig_category=gig_category)
        posted = self.request.GET.get("posted", "")
        if posted == "today":
            queryset = queryset.filter(created_at__date=timezone.localdate())
        elif posted == "week":
            queryset = queryset.filter(created_at__gte=timezone.now() - timezone.timedelta(days=7))
        return queryset


class JobListingDetailView(DetailView):
    model = JobListing

    def get_queryset(self):
        return publicly_visible(
            JobListing.objects.visible_to(self.request.user),
            self.request.user,
            "poster",
            _PUBLIC_STATES,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["application_form"] = JobApplicationForm()
        context["has_applied"] = False
        context["applications"] = []
        context["can_manage"] = _can_manage_listing(self.object, user)
        context["application_statuses"] = JobApplication.Status.choices
        context["today"] = timezone.localdate()
        if user.is_authenticated:
            context["has_applied"] = JobApplication.objects.filter(
                listing=self.object, applicant=user
            ).exists()
        if context["can_manage"]:
            context["applications"] = self.object.applications.select_related(
                "applicant", "resume_asset"
            ).prefetch_related("interviews", "reference_requests")
        return context


class JobListingCreateView(LoginRequiredMixin, CreateView):
    model = JobListing
    form_class = JobListingForm

    def get_initial(self):
        initial = super().get_initial()
        initial["status"] = JobListing.Status.ACTIVE
        return initial

    def form_valid(self, form):
        form.instance.poster = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Job listing created.")
        from .tasks import notify_job_alerts_for_listing

        notify_job_alerts_for_listing(self.object)
        return response


class JobListingUpdateView(_JobListingManagerRequiredMixin, UpdateView):
    model = JobListing
    form_class = JobListingForm
    context_object_name = "joblisting"

    def get_queryset(self):
        return JobListing.objects.select_related("poster", "employer", "city")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Job listing updated.")
        return response


class JobListingDeleteView(_JobListingManagerRequiredMixin, DeleteView):
    model = JobListing
    context_object_name = "joblisting"
    success_url = reverse_lazy("jobs:joblisting_list")

    def get_queryset(self):
        return JobListing.objects.all()

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Job listing deleted.")
        return response


class JobApplicationListView(LoginRequiredMixin, ListView):
    model = JobApplication
    paginate_by = 20
    context_object_name = "jobapplication_list"

    def get_queryset(self):
        qs = JobApplication.objects.filter(
            applicant=self.request.user
        ).select_related("listing", "resume_asset")
        status = self.request.GET.get("status", "")
        if status in dict(JobApplication.Status.choices):
            qs = qs.filter(status=status)
        return apply_search(qs, self.request, ["listing__title", "cover_letter"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        base_qs = JobApplication.objects.filter(applicant=self.request.user)
        counts = {
            row["status"]: row["n"]
            for row in base_qs.values("status").annotate(n=Count("pk"))
        }
        context["param"] = "status"
        context["current"] = (
            self.request.GET.get("status", "")
            if self.request.GET.get("status", "") in dict(JobApplication.Status.choices)
            else ""
        )
        context["items"] = [
            {"value": value, "label": label, "count": counts.get(value, 0)}
            for value, label in JobApplication.Status.choices
        ]
        context["upcoming_interviews"] = InterviewSchedule.objects.filter(
            application__applicant=self.request.user,
            status="scheduled",
            starts_at__gte=timezone.now(),
        ).select_related("application", "application__listing").order_by("starts_at")
        context["deadline_reminders"] = JobApplication.objects.filter(
            applicant=self.request.user,
            listing__closes_on__gte=timezone.localdate(),
        ).select_related("listing").exclude(status__in=["withdrawn", "rejected", "hired"]).order_by("listing__closes_on")
        return context


@login_required
@require_POST
def joblisting_apply(request, slug):
    listing = get_object_or_404(
        JobListing.objects.visible_to(request.user), slug=slug
    )
    if listing.status != JobListing.Status.ACTIVE:
        messages.error(request, "This job listing is no longer accepting applications.")
        return redirect(listing.get_absolute_url())
    if listing.closes_on and listing.closes_on < timezone.localdate():
        messages.error(request, "The application deadline has passed.")
        return redirect(listing.get_absolute_url())
    form = JobApplicationForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, "Please correct the application details and try again.")
    elif JobApplication.objects.filter(listing=listing, applicant=request.user).exists():
        messages.error(request, "You have already applied for this listing.")
    else:
        submit_application(
            request.user,
            listing,
            cover_letter=form.cleaned_data["cover_letter"],
            resume_file=form.cleaned_data.get("resume_file"),
        )
        messages.success(request, "Application submitted.")
    return redirect(listing.get_absolute_url())


@login_required
@require_POST
def application_status(request, pk):
    applications = JobApplication.objects.select_related("listing")
    if not request.user.is_staff:
        applications = applications.filter(listing__poster=request.user)
    application = get_object_or_404(applications, pk=pk)
    new_status = request.POST.get("status")
    if new_status in JobApplication.Status.values:
        try:
            advance_application_status(
                application, new_status, actor=request.user, note=request.POST.get("note", "")
            )
        except JobStateError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, "Status updated.")
    else:
        messages.error(request, "Select a valid application status.")
    return redirect(application.listing.get_absolute_url())


@login_required
@require_POST
def application_withdraw(request, pk):
    application = get_object_or_404(
        JobApplication.objects.select_related("listing"),
        pk=pk,
        applicant=request.user,
    )
    try:
        withdraw_application(application, actor=request.user)
    except JobStateError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Application withdrawn.")
    return redirect("jobs:jobapplication_list")


class JobAlertListView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = JobAlert
    owner_field = "user"
    template_name = "jobs/jobalert_list.html"
    context_object_name = "jobalert_list"

    def get_queryset(self):
        qs = super().get_queryset().select_related("city")
        queryset = apply_search(qs, self.request, ["keywords", "city__name"])
        self._base_qs = queryset
        active = self.request.GET.get("active", "")
        if active in ("1", "0"):
            queryset = queryset.filter(is_active=(active == "1"))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        active = self.request.GET.get("active", "")
        context.update(
            {
                "param": "active",
                "current": active if active in ("1", "0") else "",
                "items": [
                    {"value": "1", "label": "Active", "count": self._base_qs.filter(is_active=True).count()},
                    {"value": "0", "label": "Paused", "count": self._base_qs.filter(is_active=False).count()},
                ],
            }
        )
        return context


class JobAlertCreateView(LoginRequiredMixin, CreateView):
    model = JobAlert
    form_class = JobAlertForm
    template_name = "jobs/jobalert_form.html"

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        from django.urls import reverse

        return reverse("jobs:jobalert_list")


class JobAlertUpdateView(LoginRequiredMixin, OwnerScopedQuerysetMixin, UpdateView):
    model = JobAlert
    owner_field = "user"
    form_class = JobAlertForm
    template_name = "jobs/jobalert_form.html"

    def get_success_url(self):
        from django.urls import reverse

        return reverse("jobs:jobalert_list")


class JobAlertDeleteView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DeleteView):
    model = JobAlert
    owner_field = "user"
    template_name = "jobs/jobalert_confirm_delete.html"

    def get_success_url(self):
        from django.urls import reverse

        return reverse("jobs:jobalert_list")


@login_required
def interview_create(request, application_id):
    application = get_object_or_404(
        JobApplication.objects.select_related("listing"),
        pk=application_id,
        listing__poster=request.user,
    )
    if request.method == "POST":
        form = InterviewScheduleForm(request.POST)
        if form.is_valid():
            interview = form.save(commit=False)
            interview.application = application
            if interview.interviewer_id is None:
                interview.interviewer = request.user
            interview.save()
            messages.success(request, "Interview scheduled.")
            return redirect(application.listing.get_absolute_url())
    else:
        form = InterviewScheduleForm(initial={"interviewer": request.user})
    return render(request, "jobs/interview_form.html", {"form": form, "application": application})


@login_required
def reference_create(request, application_id):
    application = get_object_or_404(
        JobApplication.objects.select_related("listing"),
        pk=application_id,
        listing__poster=request.user,
    )
    if request.method == "POST":
        form = ReferenceRequestForm(request.POST)
        if form.is_valid():
            reference = form.save(commit=False)
            reference.application = application
            reference.save()
            messages.success(request, "Reference request created.")
            return redirect(application.listing.get_absolute_url())
    else:
        form = ReferenceRequestForm()
    return render(request, "jobs/reference_form.html", {"form": form, "application": application})


@login_required
def interview_update(request, pk):
    interview = get_object_or_404(
        InterviewSchedule.objects.select_related("application__listing"),
        pk=pk,
        application__listing__poster=request.user,
    )
    if request.method == "POST":
        form = InterviewScheduleForm(request.POST, instance=interview)
        if form.is_valid():
            form.save()
            messages.success(request, "Interview updated.")
            return redirect(interview.application.listing.get_absolute_url())
    else:
        form = InterviewScheduleForm(instance=interview)
    return render(
        request,
        "jobs/interview_form.html",
        {"form": form, "application": interview.application, "interview": interview},
    )


@login_required
def reference_update(request, pk):
    reference = get_object_or_404(
        ReferenceRequest.objects.select_related("application__listing"),
        pk=pk,
        application__listing__poster=request.user,
    )
    if request.method == "POST":
        form = ReferenceRequestForm(request.POST, instance=reference)
        if form.is_valid():
            form.save()
            messages.success(request, "Reference request updated.")
            return redirect(reference.application.listing.get_absolute_url())
    else:
        form = ReferenceRequestForm(instance=reference)
    return render(
        request,
        "jobs/reference_form.html",
        {"form": form, "application": reference.application, "reference": reference},
    )


joblisting_list = JobListingListView.as_view()
joblisting_detail = JobListingDetailView.as_view()
joblisting_create = JobListingCreateView.as_view()
joblisting_update = JobListingUpdateView.as_view()
joblisting_delete = JobListingDeleteView.as_view()
jobapplication_list = JobApplicationListView.as_view()
jobalert_list = JobAlertListView.as_view()
jobalert_create = JobAlertCreateView.as_view()
jobalert_update = JobAlertUpdateView.as_view()
joblisting_apply = joblisting_apply
application_status = application_status
application_withdraw = application_withdraw
interview_create = interview_create
interview_update = interview_update
reference_create = reference_create
reference_update = reference_update
jobalert_delete = JobAlertDeleteView.as_view()
