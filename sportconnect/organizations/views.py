from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.view_mixins import apply_search

from .forms import OrganizationForm
from .models import Organization, OrganizationMembership


def _can_manage(organization, user):
    return user.is_authenticated and (
        user.is_staff or organization.owner_id == user.pk
    )


def _is_org_admin(organization, user):
    """Owner, staff, or an active member with the admin role."""
    if not user.is_authenticated:
        return False
    if _can_manage(organization, user):
        return True
    return organization.memberships.filter(
        user=user,
        status=OrganizationMembership.Status.ACTIVE,
        role=OrganizationMembership.Role.ADMIN,
    ).exists()


class _OrganizationManagerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return _can_manage(self.get_object(), self.request.user)


class OrganizationListView(ListView):
    model = Organization
    paginate_by = 20
    context_object_name = "organization_list"

    def get_queryset(self):
        scope = self.request.GET.get("scope", "")
        if scope == "owned":
            base = Organization.objects.filter(owner=self.request.user)
        elif scope == "member" and self.request.user.is_authenticated:
            base = Organization.objects.filter(
                memberships__user=self.request.user,
                memberships__status=OrganizationMembership.Status.ACTIVE,
            )
        else:
            base = Organization.objects.all()
        qs = (
            base.select_related("owner", "province")
            .annotate(
                active_member_count=Count(
                    "memberships",
                    filter=Q(
                        memberships__status=OrganizationMembership.Status.ACTIVE
                    ),
                    distinct=True,
                )
            )
            .order_by("name", "pk")
        )
        return apply_search(
            qs.distinct(),
            self.request,
            ["name", "description", "organization_type"],
        )


class OrganizationDetailView(DetailView):
    model = Organization

    def get_queryset(self):
        return Organization.objects.select_related("owner", "province")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        org = self.object
        user = self.request.user
        context["members"] = org.memberships.filter(status="active").select_related("user")[:50]
        context["member_count"] = org.memberships.filter(
            status=OrganizationMembership.Status.ACTIVE
        ).count()
        context["teams"] = org.teams.select_related("sport").order_by("name")[:20]
        context["staff"] = org.memberships.filter(
            status=OrganizationMembership.Status.ACTIVE,
            role__in=[OrganizationMembership.Role.ADMIN, OrganizationMembership.Role.COACH],
        ).select_related("user")[:20]
        try:
            from marketing.models import Sponsorship
            context["sponsors"] = Sponsorship.objects.filter(
                sponsored_object_type="organization", sponsored_object_id=org.pk,
                status=Sponsorship.Status.ACTIVE,
            ).select_related("sponsor")[:10]
        except Exception:
            context["sponsors"] = []
        context["membership"] = None
        context["is_admin"] = False
        if user.is_authenticated:
            context["membership"] = org.memberships.filter(user=user).first()
            context["is_admin"] = _is_org_admin(org, user)
            context["can_manage_org"] = _can_manage(org, user)
        else:
            context["can_manage_org"] = False
        return context


class OrganizationCreateView(LoginRequiredMixin, CreateView):
    model = Organization
    form_class = OrganizationForm

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        OrganizationMembership.objects.create(
            organization=self.object,
            user=self.request.user,
            role=OrganizationMembership.Role.ADMIN,
            status=OrganizationMembership.Status.ACTIVE,
        )
        messages.success(self.request, "Organization created.")
        return response


class OrganizationUpdateView(_OrganizationManagerRequiredMixin, UpdateView):
    model = Organization
    form_class = OrganizationForm
    context_object_name = "organization"

    def get_queryset(self):
        return Organization.objects.select_related("owner", "province")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Organization updated.")
        return response


class OrganizationDeleteView(_OrganizationManagerRequiredMixin, DeleteView):
    model = Organization
    context_object_name = "organization"
    success_url = reverse_lazy("organizations:organization_list")

    def get_queryset(self):
        return Organization.objects.all()

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Organization deleted.")
        return response


@login_required
def organization_manage(request, slug):
    org = get_object_or_404(Organization.objects.select_related("owner"), slug=slug)
    if not _is_org_admin(org, request.user):
        messages.error(request, "Permission denied.")
        return redirect("organizations:organization_detail", slug=slug)
    selected = request.GET.get("status", OrganizationMembership.Status.ACTIVE)
    if selected not in OrganizationMembership.Status.values:
        selected = OrganizationMembership.Status.ACTIVE
    memberships = (
        org.memberships.filter(status=selected)
        .select_related("user")
        .order_by("-created_at")[:100]
    )
    context = {
        "organization": org,
        "memberships": memberships,
        "param": "status",
        "current": selected,
        "items": [
            {
                "value": value,
                "label": label,
                "count": org.memberships.filter(status=value).count(),
            }
            for value, label in OrganizationMembership.Status.choices
        ],
        "show_all": False,
        "role_choices": OrganizationMembership.Role.choices,
        "active_member_count": org.memberships.filter(
            status=OrganizationMembership.Status.ACTIVE
        ).count(),
        "pending_count": org.memberships.filter(
            status=OrganizationMembership.Status.PENDING
        ).count(),
        "teams": org.teams.select_related("sport").order_by("name")[:20],
        "events": org.events.order_by("-starts_at")[:10],
        "job_listings": org.job_listings.order_by("-created_at")[:10],
        "challenges": org.challenges.order_by("-created_at")[:10],
    }
    return render(request, "organizations/organization_manage.html", context)


@login_required
@require_POST
def organization_member_status(request, slug, pk):
    org = get_object_or_404(Organization, slug=slug)
    if not _is_org_admin(org, request.user):
        messages.error(request, "Permission denied.")
        return redirect("organizations:organization_manage", slug=slug)
    membership = get_object_or_404(
        OrganizationMembership, pk=pk, organization=org
    )
    if membership.user_id == org.owner_id or membership.user_id == request.user.pk:
        messages.error(request, "You cannot change this member's status.")
        return redirect("organizations:organization_manage", slug=slug)
    status = request.POST.get("status", "")
    if status not in OrganizationMembership.Status.values:
        messages.error(request, "Invalid status.")
        return redirect("organizations:organization_manage", slug=slug)
    membership.status = status
    update_fields = ["status", "updated_at"]
    if status == OrganizationMembership.Status.ACTIVE and not membership.joined_on:
        from django.utils import timezone
        membership.joined_on = timezone.localdate()
        update_fields.append("joined_on")
    membership.save(update_fields=update_fields)
    messages.success(request, f"{membership.user} marked {membership.get_status_display()}.")
    return redirect("organizations:organization_manage", slug=slug)


@login_required
@require_POST
def organization_join(request, slug):
    org = get_object_or_404(Organization, slug=slug)
    if request.method == "POST":
        membership, created = OrganizationMembership.objects.get_or_create(
            organization=org,
            user=request.user,
            defaults={"status": OrganizationMembership.Status.PENDING, "role": OrganizationMembership.Role.MEMBER},
        )
        if not created and membership.status == OrganizationMembership.Status.LEFT:
            membership.status = OrganizationMembership.Status.PENDING
            membership.save(update_fields=["status", "updated_at"])
        messages.success(request, "Join request submitted.")
    return redirect("organizations:organization_detail", slug=slug)


@login_required
@require_POST
def organization_leave(request, slug):
    org = get_object_or_404(Organization, slug=slug)
    if request.method == "POST":
        OrganizationMembership.objects.filter(
            organization=org, user=request.user
        ).update(status=OrganizationMembership.Status.LEFT)
        messages.success(request, "You have left the organization.")
    return redirect("organizations:organization_detail", slug=slug)


@login_required
@require_POST
def organization_member_role(request, slug, pk):
    org = get_object_or_404(Organization, slug=slug)
    if not _is_org_admin(org, request.user):
        messages.error(request, "Permission denied.")
        return redirect("organizations:organization_detail", slug=slug)
    membership = get_object_or_404(
        OrganizationMembership, pk=pk, organization=org
    )
    if membership.user_id == org.owner_id or membership.user_id == request.user.pk:
        messages.error(request, "You cannot change this member's role.")
        return redirect("organizations:organization_detail", slug=slug)
    role = request.POST.get("role", "")
    if role not in OrganizationMembership.Role.values:
        messages.error(request, "Invalid role.")
        return redirect("organizations:organization_detail", slug=slug)
    membership.role = role
    membership.save(update_fields=["role", "updated_at"])
    messages.success(request, f"{membership.user} is now {membership.get_role_display()}.")
    return redirect("organizations:organization_detail", slug=slug)


@login_required
@require_POST
def organization_member_remove(request, slug, pk):
    org = get_object_or_404(Organization, slug=slug)
    if not _is_org_admin(org, request.user):
        messages.error(request, "Permission denied.")
        return redirect("organizations:organization_detail", slug=slug)
    membership = get_object_or_404(
        OrganizationMembership, pk=pk, organization=org
    )
    if membership.user_id == org.owner_id:
        messages.error(request, "The organization owner cannot be removed.")
        return redirect("organizations:organization_detail", slug=slug)
    membership.status = OrganizationMembership.Status.REMOVED
    membership.save(update_fields=["status", "updated_at"])
    messages.success(request, f"{membership.user} removed from the organization.")
    return redirect("organizations:organization_detail", slug=slug)


organization_list = OrganizationListView.as_view()
organization_detail = OrganizationDetailView.as_view()
organization_create = OrganizationCreateView.as_view()
organization_update = OrganizationUpdateView.as_view()
organization_delete = OrganizationDeleteView.as_view()
organization_update = OrganizationUpdateView.as_view()
