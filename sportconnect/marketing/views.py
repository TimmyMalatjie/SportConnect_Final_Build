import json

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from django.utils import timezone

from core.permissions import is_staff_or_owner

from .forms import (
    AdPlacementForm, AdPlacementSubmitForm, ReferralAttributeForm,
    RevenueShareForm, SponsorForm,
)
from .models import AdPlacement, Referral, RevenueShare, Sponsor, Sponsorship
from .services import attribute_referral, generate_referral_code, record_ad_click, record_ad_impression
from core.view_mixins import (
    OwnerScopedQuerysetMixin,
    apply_search,
    status_tab_context,
)


class SponsorListView(ListView):
    model = Sponsor
    paginate_by = 50
    context_object_name = "sponsor_list"

    def get_queryset(self):
        return apply_search(
            Sponsor.objects.filter(is_active=True),
            self.request,
            ["name"],
        )


class _StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class SponsorCreateView(_StaffRequiredMixin, CreateView):
    model = Sponsor
    form_class = SponsorForm
    template_name = "marketing/sponsor_form.html"
    success_url = "/marketing/sponsors/"


class SponsorUpdateView(_StaffRequiredMixin, UpdateView):
    model = Sponsor
    form_class = SponsorForm
    template_name = "marketing/sponsor_form.html"
    success_url = "/marketing/sponsors/"


class SponsorDeleteView(_StaffRequiredMixin, DeleteView):
    model = Sponsor
    template_name = "marketing/sponsor_confirm_delete.html"
    success_url = "/marketing/sponsors/"


class AdPlacementListView(_StaffRequiredMixin, ListView):
    model = AdPlacement
    paginate_by = 50
    context_object_name = "adplacement_list"
    template_name = "marketing/adplacement_list.html"

    def get_queryset(self):
        queryset = AdPlacement.objects.select_related("sponsor").order_by("-created_at")
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in AdPlacement.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                AdPlacement.Status.choices,
            )
        )
        return context


class AdPlacementCreateView(_StaffRequiredMixin, CreateView):
    model = AdPlacement
    form_class = AdPlacementForm
    template_name = "marketing/adplacement_form.html"
    success_url = "/marketing/ad-placements/"


class AdPlacementUpdateView(_StaffRequiredMixin, UpdateView):
    model = AdPlacement
    form_class = AdPlacementForm
    template_name = "marketing/adplacement_form.html"
    success_url = "/marketing/ad-placements/"


class AdPlacementDeleteView(_StaffRequiredMixin, DeleteView):
    model = AdPlacement
    template_name = "marketing/adplacement_confirm_delete.html"
    success_url = "/marketing/ad-placements/"


class AdPlacementSubmitView(LoginRequiredMixin, CreateView):
    model = AdPlacement
    form_class = AdPlacementSubmitForm
    template_name = "marketing/adplacement_submit.html"
    success_url = "/marketing/ad-placements/mine/"

    def form_valid(self, form):
        form.instance.status = AdPlacement.Status.PENDING
        form.instance.submitted_by = self.request.user
        form.instance.is_active = True
        return super().form_valid(form)


class MyAdPlacementsView(LoginRequiredMixin, ListView):
    model = AdPlacement
    paginate_by = 20
    context_object_name = "adplacement_list"
    template_name = "marketing/adplacement_mine.html"

    def get_queryset(self):
        queryset = AdPlacement.objects.filter(submitted_by=self.request.user)
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in AdPlacement.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(
            queryset, self.request, ["title", "body", "sponsor__name"]
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                AdPlacement.Status.choices,
            )
        )
        return context


class MyAdPlacementUpdateView(LoginRequiredMixin, UpdateView):
    model = AdPlacement
    form_class = AdPlacementSubmitForm
    template_name = "marketing/adplacement_submit.html"
    success_url = "/marketing/ad-placements/mine/"

    def get_queryset(self):
        return AdPlacement.objects.filter(
            submitted_by=self.request.user,
            status__in=[
                AdPlacement.Status.PENDING,
                AdPlacement.Status.REJECTED,
            ],
        )

    def form_valid(self, form):
        form.instance.status = AdPlacement.Status.PENDING
        messages.success(self.request, "Placement updated and resubmitted for review.")
        return super().form_valid(form)


@login_required
@require_POST
def adplacement_withdraw(request, pk):
    placement = get_object_or_404(
        AdPlacement, pk=pk, submitted_by=request.user
    )
    if placement.status == AdPlacement.Status.ENDED:
        messages.error(request, "This placement has already ended.")
    else:
        placement.status = AdPlacement.Status.ENDED
        placement.is_active = False
        placement.save(update_fields=["status", "is_active", "updated_at"])
        messages.success(request, "Placement withdrawn.")
    return redirect("marketing:adplacement_mine")


class RevenueShareListView(_StaffRequiredMixin, ListView):
    model = RevenueShare
    paginate_by = 50
    context_object_name = "revenueshare_list"
    template_name = "marketing/revenue_share_list.html"

    def get_queryset(self):
        queryset = apply_search(
            RevenueShare.objects.select_related("owner"),
            self.request,
            ["owner__username", "notes"],
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in RevenueShare.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                RevenueShare.Status.choices,
            )
        )
        return context


class RevenueShareCreateView(_StaffRequiredMixin, CreateView):
    model = RevenueShare
    form_class = RevenueShareForm
    template_name = "marketing/revenue_share_form.html"
    success_url = "/marketing/revenue-shares/"


class RevenueShareUpdateView(_StaffRequiredMixin, UpdateView):
    model = RevenueShare
    form_class = RevenueShareForm
    template_name = "marketing/revenue_share_form.html"
    success_url = "/marketing/revenue-shares/"


class RevenueShareDeleteView(_StaffRequiredMixin, DeleteView):
    model = RevenueShare
    template_name = "marketing/revenue_share_confirm_delete.html"
    success_url = "/marketing/revenue-shares/"


class MyRevenueSharesView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = RevenueShare
    paginate_by = 20
    context_object_name = "revenueshare_list"
    template_name = "marketing/revenue_share_mine.html"

    def get_queryset(self):
        return apply_search(
            super().get_queryset(), self.request, ["notes"]
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        shares = self.get_queryset().exclude(status=RevenueShare.Status.CANCELLED)
        monthly = {}
        for share in shares:
            key = share.period_end.strftime("%Y-%m")
            row = monthly.setdefault(key, {"label": share.period_end.strftime("%b %Y"), "amount": 0.0})
            row["amount"] += float(share.amount)
        points = sorted(monthly.values(), key=lambda r: r["label"])
        context["earnings_chart"] = json.dumps({
            "labels": [p["label"] for p in points],
            "amounts": [round(p["amount"], 2) for p in points],
        })
        return context


@login_required
@require_POST
def revenue_share_mark_paid(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Only staff can mark revenue shares as paid.")
        return redirect("marketing:revenueshare_list")
    share = get_object_or_404(RevenueShare, pk=pk)
    if share.status != RevenueShare.Status.PAID:
        share.status = RevenueShare.Status.PAID
        share.paid_at = timezone.now()
        share.save(update_fields=["status", "paid_at"])
        messages.success(request, "Revenue share marked as paid.")
    return redirect("marketing:revenueshare_list")


class ReferralListView(LoginRequiredMixin, ListView):
    model = Referral
    paginate_by = 20
    context_object_name = "referral_list"
    template_name = "marketing/referral_list.html"

    def get_queryset(self):
        queryset = apply_search(
            (Referral.objects.filter(referrer=self.request.user) | Referral.objects.filter(referee=self.request.user)).distinct().order_by("-created_at"),
            self.request,
            ["referral_code", "referee__username", "referrer__username"],
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in Referral.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                Referral.Status.choices,
            )
        )
        context["attribute_form"] = ReferralAttributeForm()
        context["placements"] = AdPlacement.objects.filter(is_active=True).select_related("sponsor")[:10]
        return context


@login_required
@require_POST
def referral_generate(request):
    generate_referral_code(request.user)
    messages.success(request, "Referral code generated.")
    return redirect("marketing:referral_list")


@login_required
@require_POST
def referral_attribute(request):
    form = ReferralAttributeForm(request.POST)
    if form.is_valid():
        ref = attribute_referral(form.cleaned_data["code"], request.user)
        if ref:
            messages.success(request, "Referral attributed.")
        else:
            messages.error(request, "Invalid or unavailable referral code.")
    return redirect("marketing:referral_list")


@require_POST
def ad_impression(request, pk):
    """Beacon endpoint for ad impressions; POST-only so crawlers/GETs don't inflate counts."""
    from django.http import HttpResponse

    placement = get_object_or_404(AdPlacement, pk=pk)
    if record_ad_impression(placement) is None:
        return HttpResponse(status=404)
    return HttpResponse(status=204)


def ad_click(request, pk):
    """Ad click-through redirect; counts only trackable placements."""
    placement = get_object_or_404(AdPlacement, pk=pk)
    record_ad_click(placement)
    return redirect(placement.target_url or "marketing:sponsor_list")


class SponsorshipForm(forms.ModelForm):
    class Meta:
        model = Sponsorship
        fields = ["sponsor", "title", "starts_on", "ends_on"]
        widgets = {
            "starts_on": forms.DateInput(attrs={"type": "date"}),
            "ends_on": forms.DateInput(attrs={"type": "date"}),
        }


def _sponsored_object(request, obj_type, obj_id):
    if obj_type == "team":
        from teams.models import Team
        obj = get_object_or_404(Team, pk=obj_id)
        return obj, is_staff_or_owner(request.user, obj, "manager")
    if obj_type == "organization":
        from organizations.models import Organization
        obj = get_object_or_404(Organization, pk=obj_id)
        return obj, is_staff_or_owner(request.user, obj, "owner")
    if obj_type == "event":
        from events.models import Event
        obj = get_object_or_404(Event, pk=obj_id)
        return obj, is_staff_or_owner(request.user, obj, "organizer")
    if obj_type == "livestream":
        from videos.models import LiveStream
        obj = get_object_or_404(LiveStream, pk=obj_id)
        return obj, is_staff_or_owner(request.user, obj, "host")
    return None, False


@login_required
def sponsorship_create(request):
    obj_type = request.GET.get("type") or request.POST.get("object_type")
    obj_id = request.GET.get("id") or request.POST.get("object_id")
    obj, can_manage = _sponsored_object(request, obj_type, obj_id)
    if not can_manage:
        messages.error(request, "You do not manage this profile.")
        return redirect("profiles:profile_list")
    if request.method == "POST":
        form = SponsorshipForm(request.POST)
        if form.is_valid():
            sponsorship = form.save(commit=False)
            sponsorship.sponsored_object_type = obj_type
            sponsorship.sponsored_object_id = obj.pk
            sponsorship.save()
            messages.success(request, "Sponsorship added.")
            return redirect(obj.get_absolute_url())
    else:
        form = SponsorshipForm()
    return render(
        request,
        "marketing/sponsorship_form.html",
        {"form": form, "object": obj, "object_type": obj_type, "object_id": obj_id},
    )


@login_required
@require_POST
def sponsorship_delete(request, pk):
    sponsorship = get_object_or_404(Sponsorship, pk=pk)
    obj, can_manage = _sponsored_object(request, sponsorship.sponsored_object_type, sponsorship.sponsored_object_id)
    if not can_manage:
        messages.error(request, "Permission denied.")
        return redirect("profiles:profile_list")
    sponsorship.delete()
    messages.success(request, "Sponsorship removed.")
    return redirect(obj.get_absolute_url())


sponsor_list = SponsorListView.as_view()
referral_list = ReferralListView.as_view()
