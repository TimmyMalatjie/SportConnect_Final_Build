from datetime import datetime, timedelta, timezone as dt_timezone

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from core.permissions import is_staff_or_owner

from .exceptions import BookingConflictError, BookingStateError
from .forms import (
    AvailabilityExceptionForm,
    AvailabilityRuleForm,
    BookingForm,
    BookingRescheduleForm,
    ServiceForm,
    ServicePackageForm,
)
from .models import (
    AvailabilityException, AvailabilityRule, Booking, PackagePurchase,
    Service, ServicePackage,
)
from .selectors import bookings_visible_to
from .services import (
    available_slots,
    cancel_booking,
    cancellation_fee,
    complete_booking,
    confirm_booking,
    create_booking,
    mark_no_show,
    purchase_package,
    reschedule_booking,
)
from core.view_mixins import OwnerScopedQuerysetMixin, apply_search


# ── Bookings ────────────────────────────────────────────────────────────────

BOOKING_STATUS_TABS = [
    (Booking.Status.PENDING, "Pending"),
    (Booking.Status.CONFIRMED, "Confirmed"),
    (Booking.Status.COMPLETED, "Completed"),
    (Booking.Status.CANCELLED, "Cancelled"),
    (Booking.Status.NO_SHOW, "No Show"),
]


def _status_tab_context(qs, selected):
    """Build {param,current,items} for includes/_status_tabs.html."""
    counts = {
        row["status"]: row["n"]
        for row in qs.values("status").annotate(n=Count("pk"))
    }
    items = [
        {
            "value": value,
            "label": label,
            "count": counts.get(value, 0),
        }
        for value, label in BOOKING_STATUS_TABS
    ]
    return {
        "param": "status",
        "current": selected if selected in dict(BOOKING_STATUS_TABS) else "",
        "items": items,
    }


class BookingListView(LoginRequiredMixin, ListView):
    paginate_by = 20
    context_object_name = "booking_list"
    template_name = "bookings/booking_list.html"

    def get_queryset(self):
        qs = Booking.objects.for_participant(self.request.user).select_related(
            "service", "service__owner", "owner"
        )
        status = self.request.GET.get("status", "")
        if status in dict(BOOKING_STATUS_TABS):
            qs = qs.filter(status=status)
        return apply_search(
            qs, self.request, ["service__name", "service__owner__username"]
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        base_qs = Booking.objects.for_participant(self.request.user)
        context.update(
            _status_tab_context(base_qs, self.request.GET.get("status", ""))
        )
        return context


class ProviderBookingsView(LoginRequiredMixin, ListView):
    """Bookings on services the current user provides."""

    paginate_by = 20
    context_object_name = "booking_list"
    template_name = "bookings/provider_bookings.html"

    def get_queryset(self):
        qs = Booking.objects.for_provider(self.request.user).select_related(
            "service", "owner"
        ).order_by("-starts_at")
        status = self.request.GET.get("status", "")
        if status in dict(BOOKING_STATUS_TABS):
            qs = qs.filter(status=status)
        return apply_search(
            qs, self.request, ["service__name", "owner__username"]
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        base_qs = Booking.objects.for_provider(self.request.user)
        context.update(
            _status_tab_context(base_qs, self.request.GET.get("status", ""))
        )
        return context


class BookingCreateView(LoginRequiredMixin, CreateView):
    model = Booking
    form_class = BookingForm
    template_name = "bookings/booking_form.html"

    def _active_services(self):
        return Service.objects.filter(is_active=True)

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["service"].queryset = self._active_services()
        service_id = self.request.GET.get("service")
        if service_id:
            form.fields["service"].initial = service_id
        return form

    def _package_purchase(self, service):
        purchase_id = self.request.GET.get("package_purchase")
        if not purchase_id:
            return None
        purchase = PackagePurchase.objects.filter(
            pk=purchase_id, user=self.request.user
        ).select_related("package", "package__service").first()
        if purchase is None or not purchase.is_usable:
            return None
        if purchase.package.service_id != service.pk:
            return None
        return purchase

    def form_valid(self, form):
        cleaned = form.cleaned_data
        try:
            booking = create_booking(
                owner=self.request.user,
                service=cleaned["service"],
                starts_at=cleaned["starts_at"],
                session_mode=cleaned["session_mode"],
                notes=cleaned.get("notes", ""),
                package_purchase=self._package_purchase(cleaned["service"]),
            )
        except BookingConflictError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        self.object = booking
        from analytics.models import ConversionEvent
        from analytics.services import record_conversion

        service = booking.service
        record_conversion(
            self.request.user,
            ConversionEvent.Kind.BOOKING,
            target=booking,
            value_amount=service.rate_amount,
            currency_code=service.rate_currency_code,
            owner=service.owner,
        )
        messages.success(self.request, "Booking request submitted.")
        return HttpResponseRedirect(self.get_success_url())


class BookingUpdateView(LoginRequiredMixin, UpdateView):
    model = Booking
    form_class = BookingForm
    template_name = "bookings/booking_form.html"

    def get_queryset(self):
        return Booking.objects.filter(
            owner=self.request.user,
            status=Booking.Status.PENDING,
        ).select_related("service")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["service"].queryset = Service.objects.filter(is_active=True)
        return form

    def form_valid(self, form):
        messages.success(self.request, "Booking request updated.")
        return super().form_valid(form)


@login_required
def booking_detail(request, pk):
    bookings = bookings_visible_to(
        request.user,
        select_related_fields=("service", "service__owner", "owner"),
    )
    booking = get_object_or_404(bookings, pk=pk)
    can_manage = is_staff_or_owner(request.user, booking.service, "owner")
    payment_paid = bool(
        booking.payment_id and booking.payment.status == "paid"
    )
    ctx = {
        "booking": booking,
        "payment_paid": payment_paid,
        "awaiting_provider_confirmation": (
            booking.status == Booking.Status.PENDING and payment_paid
        ),
        "can_confirm": can_manage and booking.status == Booking.Status.PENDING,
        "can_cancel": (
            is_staff_or_owner(request.user, booking, "owner")
            or is_staff_or_owner(request.user, booking.service, "owner")
        )
        and booking.status in (Booking.Status.PENDING, Booking.Status.CONFIRMED),
        "can_update": booking.owner_id == request.user.pk
        and booking.status == Booking.Status.PENDING,
        "can_reschedule": booking.status == Booking.Status.CONFIRMED
        and (
            booking.owner_id == request.user.pk
            or is_staff_or_owner(request.user, booking.service, "owner")
        ),
        "can_complete": can_manage
        and booking.status == Booking.Status.CONFIRMED,
        "can_no_show": can_manage
        and booking.status == Booking.Status.CONFIRMED,
        "can_pay": booking.owner_id == request.user.pk
        and booking.status in (Booking.Status.PENDING, Booking.Status.CONFIRMED)
        and booking.payment_id is None,
        "cancellation_fee": (
            cancellation_fee(booking, actor=request.user)
            if booking.status in (Booking.Status.PENDING, Booking.Status.CONFIRMED)
            else None
        ),
    }
    ctx["quick_actions"] = _booking_quick_actions(request, booking, ctx)
    return render(request, "bookings/booking_detail.html", ctx)


def _booking_quick_actions(request, booking, ctx):
    from django.urls import reverse

    actions = []
    if ctx["can_update"]:
        actions.append({
            "label": "Edit request",
            "url": reverse("bookings:booking_update", args=[booking.pk]),
        })
    if ctx["can_reschedule"]:
        actions.append({
            "label": "Reschedule", "icon": "📅",
            "url": reverse("bookings:booking_reschedule", args=[booking.pk]),
        })
    if ctx["can_confirm"]:
        actions.append({
            "label": "Confirm booking", "icon": "✓",
            "url": reverse("bookings:booking_confirm", args=[booking.pk]),
            "method": "POST",
        })
    if ctx["can_complete"]:
        actions.append({
            "label": "Mark completed", "icon": "✔",
            "url": reverse("bookings:booking_complete", args=[booking.pk]),
            "method": "POST",
        })
    if ctx["can_no_show"]:
        actions.append({
            "label": "Mark no-show",
            "url": reverse("bookings:booking_no_show", args=[booking.pk]),
            "method": "POST",
        })
    if ctx["can_pay"]:
        actions.append({
            "label": "Pay for booking", "icon": "💳",
            "url": reverse("payments:booking_payment_create", args=[booking.pk]),
            "method": "POST",
        })
    if booking.payment_id:
        actions.append({
            "label": "View payment",
            "url": reverse(
                "payments:payment_detail",
                kwargs={"public_id": booking.payment.public_id},
            ),
        })
    actions.append({
        "label": "Add to calendar (.ics)", "icon": "📆",
        "url": reverse("bookings:booking_ics", args=[booking.pk]),
    })
    return actions


@login_required
@require_POST
def booking_confirm(request, pk):
    bookings = bookings_visible_to(request.user, for_provider=True)
    booking = get_object_or_404(bookings, pk=pk)
    if booking.status != Booking.Status.PENDING:
        messages.error(request, "Only pending bookings can be confirmed.")
    else:
        confirm_booking(booking, actor=request.user)
        messages.success(request, "Booking confirmed.")
    return redirect("bookings:booking_detail", pk=booking.pk)


@login_required
@require_POST
def booking_cancel(request, pk):
    bookings = bookings_visible_to(request.user)
    booking = get_object_or_404(bookings, pk=pk)
    if booking.status not in (Booking.Status.PENDING, Booking.Status.CONFIRMED):
        messages.error(request, "This booking can no longer be cancelled.")
    else:
        reason = request.POST.get("reason", "").strip()
        cancel_booking(booking, actor=request.user, reason=reason)
        messages.success(request, "Booking cancelled.")
    return redirect("bookings:booking_detail", pk=booking.pk)


@login_required
def booking_reschedule(request, pk):
    bookings = bookings_visible_to(request.user)
    booking = get_object_or_404(bookings.select_related("service"), pk=pk)
    is_participant = booking.owner_id == request.user.pk
    is_provider = booking.service.owner_id == request.user.pk
    if not (is_participant or is_provider) and not request.user.is_staff:
        raise PermissionError("You cannot reschedule this booking.")
    if booking.status != Booking.Status.CONFIRMED:
        messages.error(request, "Only confirmed bookings can be rescheduled.")
        return redirect("bookings:booking_detail", pk=booking.pk)
    form = BookingRescheduleForm(
        request.POST or None, instance=booking
    )
    if request.method == "POST" and form.is_valid():
        try:
            reschedule_booking(
                booking,
                form.cleaned_data["starts_at"],
                actor=request.user,
            )
        except (BookingConflictError, BookingStateError) as exc:
            form.add_error(None, str(exc))
        else:
            booking.session_mode = form.cleaned_data["session_mode"]
            booking.notes = form.cleaned_data.get("notes", "")
            booking.save(update_fields=["session_mode", "notes", "updated_at"])
            messages.success(request, "Booking rescheduled.")
            return redirect("bookings:booking_detail", pk=booking.pk)
    return render(
        request,
        "bookings/booking_reschedule.html",
        {"booking": booking, "form": form},
    )


@login_required
def booking_ics(request, pk):
    bookings = bookings_visible_to(request.user)
    booking = get_object_or_404(
        bookings.select_related("service", "service__owner", "owner"), pk=pk
    )

    def ics_datetime(value):
        return value.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def escape(value):
        return (
            str(value or "")
            .replace("\\", "\\\\")
            .replace("\n", "\\n")
            .replace(",", "\\,")
            .replace(";", "\\;")
        )

    ends_at = booking.starts_at + timedelta(
        minutes=booking.service.duration_minutes
    )
    provider = booking.service.owner.get_full_name() or booking.service.owner.username
    booker = booking.owner.get_full_name() or booking.owner.username
    ics = "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//SportConnect//Bookings//EN",
            "BEGIN:VEVENT",
            f"UID:booking-{booking.pk}@sportconnect",
            f"DTSTAMP:{ics_datetime(timezone.now())}",
            f"DTSTART:{ics_datetime(booking.starts_at)}",
            f"DTEND:{ics_datetime(ends_at)}",
            f"SUMMARY:{escape(booking.service.name)}",
            f"DESCRIPTION:{escape(f'Booking with {provider} (booked by {booker}). Mode: {booking.get_session_mode_display()}')}",
            f"LOCATION:{escape('Online' if booking.session_mode == Booking.SessionMode.ONLINE else 'In person')}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
    response = HttpResponse(ics, content_type="text/calendar")
    response["Content-Disposition"] = (
        f'attachment; filename="booking-{booking.pk}.ics"'
    )
    return response


def _manageable_booking_or_404(request, pk):
    return get_object_or_404(bookings_visible_to(request.user, for_provider=True), pk=pk)


@login_required
@require_POST
def booking_complete(request, pk):
    booking = _manageable_booking_or_404(request, pk)
    if booking.status != Booking.Status.CONFIRMED:
        messages.error(request, "Only confirmed bookings can be completed.")
    else:
        try:
            complete_booking(booking)
            messages.success(request, "Booking marked as completed.")
        except BookingStateError as exc:
            messages.error(request, str(exc))
    return redirect("bookings:booking_detail", pk=booking.pk)


@login_required
@require_POST
def booking_no_show(request, pk):
    booking = _manageable_booking_or_404(request, pk)
    if booking.status != Booking.Status.CONFIRMED:
        messages.error(request, "Only confirmed bookings can be marked as no-show.")
    else:
        try:
            mark_no_show(booking)
            messages.success(request, "Booking marked as no-show.")
        except BookingStateError as exc:
            messages.error(request, str(exc))
    return redirect("bookings:booking_detail", pk=booking.pk)


# ── Services ────────────────────────────────────────────────────────────────

class ServiceListView(LoginRequiredMixin, ListView):
    model = Service
    paginate_by = 20
    context_object_name = "service_list"
    template_name = "bookings/service_list.html"

    def get_queryset(self):
        qs = (
            Service.objects.filter(owner=self.request.user)
            .annotate(booking_count=Count("bookings"))
            .order_by("name", "pk")
        )
        queryset = apply_search(qs, self.request, ["name", "description"])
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
                    {"value": "0", "label": "Inactive", "count": self._base_qs.filter(is_active=False).count()},
                ],
            }
        )
        return context


class ServiceCreateView(LoginRequiredMixin, CreateView):
    model = Service
    form_class = ServiceForm
    template_name = "bookings/service_form.html"
    success_url = reverse_lazy("bookings:service_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, "Service created.")
        return super().form_valid(form)


class ServiceUpdateView(LoginRequiredMixin, OwnerScopedQuerysetMixin, UpdateView):
    model = Service
    form_class = ServiceForm
    template_name = "bookings/service_form.html"
    success_url = reverse_lazy("bookings:service_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Service updated.")
        return response


class ServiceDeleteView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DeleteView):
    model = Service
    template_name = "bookings/service_confirm_delete.html"
    success_url = reverse_lazy("bookings:service_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["has_bookings"] = self.object.bookings.exists()
        return context

    def form_valid(self, form):
        if self.object.bookings.exists():
            messages.error(
                self.request,
                "This service cannot be deleted while it has bookings.",
            )
            return redirect("bookings:service_list")
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                "This service cannot be deleted while it has bookings.",
            )
            return redirect("bookings:service_list")
        messages.success(self.request, "Service deleted.")
        return response


# ── Service Packages ─────────────────────────────────────────────────────────

class ServicePackageListView(LoginRequiredMixin, ListView):
    model = ServicePackage
    paginate_by = 30
    context_object_name = "servicepackage_list"
    template_name = "bookings/servicepackage_list.html"

    def get_queryset(self):
        if self.request.GET.get("scope") == "browse":
            qs = ServicePackage.objects.filter(
                is_active=True, service__is_active=True
            ).select_related("service", "service__owner")
        else:
            qs = ServicePackage.objects.filter(
                service__owner=self.request.user
            ).select_related("service")
        queryset = apply_search(qs, self.request, ["name", "service__name"])
        self._base_qs = queryset
        active = self.request.GET.get("active", "")
        if active in ("1", "0"):
            queryset = queryset.filter(is_active=(active == "1"))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["scope"] = self.request.GET.get("scope", "")
        if context["scope"] == "browse":
            return context
        active = self.request.GET.get("active", "")
        context.update(
            {
                "param": "active",
                "current": active if active in ("1", "0") else "",
                "items": [
                    {"value": "1", "label": "Active", "count": self._base_qs.filter(is_active=True).count()},
                    {"value": "0", "label": "Inactive", "count": self._base_qs.filter(is_active=False).count()},
                ],
            }
        )
        return context


class PackagePurchaseListView(LoginRequiredMixin, ListView):
    model = PackagePurchase
    template_name = "bookings/packagepurchase_list.html"
    context_object_name = "purchase_list"
    paginate_by = 20

    def get_queryset(self):
        return (
            PackagePurchase.objects.filter(user=self.request.user)
            .select_related("package", "package__service", "payment")
            .order_by("-created_at")
        )


@login_required
@require_POST
def servicepackage_purchase(request, pk):
    package = get_object_or_404(
        ServicePackage.objects.select_related("service"), pk=pk, is_active=True
    )
    try:
        purchase = purchase_package(request.user, package)
    except BookingStateError as exc:
        messages.error(request, str(exc))
        return redirect("bookings:servicepackage_list")
    return redirect("payments:payment_checkout", public_id=purchase.payment.public_id)


class ServicePackageCreateView(LoginRequiredMixin, CreateView):
    model = ServicePackage
    form_class = ServicePackageForm
    template_name = "bookings/servicepackage_form.html"
    success_url = reverse_lazy("bookings:servicepackage_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["service"].queryset = Service.objects.filter(owner=self.request.user)
        return form

    def form_valid(self, form):
        messages.success(self.request, "Package created.")
        return super().form_valid(form)


class ServicePackageUpdateView(LoginRequiredMixin, UpdateView):
    model = ServicePackage
    form_class = ServicePackageForm
    template_name = "bookings/servicepackage_form.html"
    success_url = reverse_lazy("bookings:servicepackage_list")

    def get_queryset(self):
        return ServicePackage.objects.filter(service__owner=self.request.user)

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["service"].queryset = Service.objects.filter(owner=self.request.user)
        return form

    def form_valid(self, form):
        messages.success(self.request, "Package updated.")
        return super().form_valid(form)


class ServicePackageDeleteView(LoginRequiredMixin, DeleteView):
    model = ServicePackage
    template_name = "bookings/servicepackage_confirm_delete.html"
    success_url = reverse_lazy("bookings:servicepackage_list")

    def get_queryset(self):
        return ServicePackage.objects.filter(service__owner=self.request.user)


# ── Availability calendar (public weekly view) ───────────────────────────────

@login_required
@require_GET
def availability_slots(request):
    """JSON list of bookable start times for a service on a given date."""
    service = get_object_or_404(Service, pk=request.GET.get("service"), is_active=True)
    try:
        day = datetime.strptime(request.GET.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"slots": []}, status=400)
    return JsonResponse({"slots": available_slots(service, day)})


@login_required
def availability_calendar(request, user_id):
    from django.contrib.auth import get_user_model
    target = get_object_or_404(get_user_model(), pk=user_id)
    rules = AvailabilityRule.objects.filter(owner=target).order_by("weekday", "start_time")
    exceptions = AvailabilityException.objects.filter(owner=target).order_by("starts_at")[:30]
    upcoming = (
        Booking.objects.filter(service__owner=target)
        .filter(
            status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED],
            starts_at__gte=timezone.now(),
        )
        .select_related("owner", "service")
        .order_by("starts_at")[:30]
    )
    by_day = {i: [] for i in range(7)}
    for rule in rules:
        by_day[rule.weekday].append(rule)
    week_schedule = [
        {"value": value, "label": label, "rules": by_day[value]}
        for value, label in AvailabilityRule.Weekday.choices
    ]
    return render(
        request,
        "bookings/availability_calendar.html",
        {
            "target": target,
            "week_schedule": week_schedule,
            "exceptions": exceptions,
            "upcoming": upcoming,
        },
    )


# ── Availability ─────────────────────────────────────────────────────────────

class AvailabilityRuleListView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = AvailabilityRule
    paginate_by = 20
    context_object_name = "availabilityrule_list"
    template_name = "bookings/availabilityrule_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["rule_form"] = AvailabilityRuleForm()
        ctx["exception_form"] = AvailabilityExceptionForm()
        ctx["exceptions"] = AvailabilityException.objects.filter(owner=self.request.user).order_by("-starts_at")[:20]
        return ctx


@login_required
def availabilityrule_create(request):
    if request.method == "POST":
        form = AvailabilityRuleForm(request.POST)
        if form.is_valid():
            rule = form.save(commit=False)
            rule.owner = request.user
            rule.save()
            messages.success(request, "Availability rule added.")
    return redirect("bookings:availabilityrule_list")


@login_required
def availabilityrule_delete(request, pk):
    rule = get_object_or_404(AvailabilityRule, pk=pk, owner=request.user)
    if request.method == "POST":
        rule.delete()
        messages.success(request, "Rule removed.")
    return redirect("bookings:availabilityrule_list")


@login_required
def availabilityexception_create(request):
    if request.method == "POST":
        form = AvailabilityExceptionForm(request.POST)
        if form.is_valid():
            exc = form.save(commit=False)
            exc.owner = request.user
            exc.save()
            messages.success(request, "Availability exception added.")
    return redirect("bookings:availabilityrule_list")


@login_required
def availabilityexception_delete(request, pk):
    exc = get_object_or_404(AvailabilityException, pk=pk, owner=request.user)
    if request.method == "POST":
        exc.delete()
        messages.success(request, "Exception removed.")
    return redirect("bookings:availabilityrule_list")
