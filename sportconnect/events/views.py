from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from analytics.services import classify_traffic_source, record_impression
from core.managers import publicly_visible
from core.permissions import is_staff_or_owner
from core.view_mixins import apply_search, status_tab_context
from locations.selectors import get_latest_weather_snapshot
from media.services import create_media_asset
from messaging.services import get_or_create_event_conversation

from .exceptions import CarpoolFullError
from .forms import (
    CarpoolOfferForm,
    EventForm,
    EventGalleryItemForm,
    EventGalleryItemUpdateForm,
    EventInlineFormSet,
    EventResultForm,
    EventSeriesForm,
    EventUpdateForm,
    ResultCertificateForm,
    VolunteerShiftForm,
)
from .models import (
    CarpoolOffer,
    CarpoolPassenger,
    Event,
    EventRegistration,
    EventResult,
    EventSeries,
    EventUpdate,
    EventGalleryItem,
    ResultCertificate,
    VolunteerShift,
    VolunteerSignup,
)
from .exceptions import RegistrationStateError
from .services import (
    add_event_result,
    add_event_update,
    add_gallery_item,
    cancel_carpool_offer,
    cancel_volunteer_signup,
    create_carpool_offer,
    create_volunteer_shift,
    issue_certificate,
    join_carpool_offer,
    leave_carpool_offer,
    rsvp,
    set_registration_status,
    signup_for_shift,
)


def _can_manage_event(event, user):
    return is_staff_or_owner(user, event, "organizer")


class MyCertificatesView(LoginRequiredMixin, ListView):
    model = ResultCertificate
    template_name = "events/mycertificates_list.html"
    context_object_name = "certificates"

    def get_queryset(self):
        return apply_search(
            ResultCertificate.objects.filter(user=self.request.user).select_related(
                "event", "file"
            ),
            self.request,
            ["event__title", "certificate_number"],
        )


class EventListView(ListView):
    model = Event
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["event_type_choices"] = Event.EventType.choices
        from taxonomy.models import Interest

        context["interest_choices"] = Interest.objects.order_by("category", "name")
        return context

    def get_queryset(self):
        if (
            self.request.GET.get("scope") == "organized"
            and self.request.user.is_authenticated
        ):
            queryset = Event.objects.filter(organizer=self.request.user)
        else:
            queryset = Event.objects.visible_to(self.request.user)
            if self.request.user.is_authenticated:
                queryset = queryset.filter(
                    Q(status=Event.Status.PUBLISHED)
                    | Q(organizer=self.request.user)
                )
            else:
                queryset = queryset.filter(status=Event.Status.PUBLISHED)
        queryset = queryset.select_related(
            "venue", "cover_image", "organizer"
        ).annotate(
            going_count=Count(
                "registrations",
                filter=Q(registrations__status=EventRegistration.Status.GOING),
            )
        )
        time_filter = self.request.GET.get("filter")
        event_type = self.request.GET.get("event_type")
        location = self.request.GET.get("location", "").strip()
        interest_id = self.request.GET.get("interest", "").strip()
        if event_type:
            queryset = queryset.filter(event_type=event_type)
        if location:
            queryset = queryset.filter(
                Q(place_name__icontains=location)
                | Q(venue__name__icontains=location)
                | Q(venue__suburb__name__icontains=location)
                | Q(venue__suburb__city__name__icontains=location)
            )
        if interest_id.isdigit():
            queryset = queryset.filter(interests__pk=interest_id)
        if time_filter == "past":
            queryset = queryset.filter(starts_at__lt=timezone.now()).order_by("-starts_at")
        elif time_filter == "upcoming":
            queryset = queryset.filter(starts_at__gte=timezone.now()).order_by("starts_at")
        else:
            queryset = queryset.order_by("starts_at")
        return apply_search(
            queryset,
            self.request,
            [
                "title",
                "place_name",
                "venue__name",
                "venue__suburb__name",
                "venue__suburb__city__name",
            ],
        )


class MyRegistrationsView(LoginRequiredMixin, ListView):
    model = EventRegistration
    paginate_by = 20
    context_object_name = "registration_list"
    template_name = "events/my_registrations.html"

    def get_queryset(self):
        queryset = EventRegistration.objects.filter(
            user=self.request.user
        ).select_related("event", "event__venue", "payment")
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in EventRegistration.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(queryset, self.request, ["event__title"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                EventRegistration.Status.choices,
            )
        )
        return context


class EventDetailView(DetailView):
    model = Event

    def get_queryset(self):
        return publicly_visible(
            Event.objects.visible_to(self.request.user),
            self.request.user,
            "organizer",
            [Event.Status.PUBLISHED, Event.Status.CANCELLED, Event.Status.COMPLETED, Event.Status.DRAFT],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event = self.object
        if (
            event.status == Event.Status.PUBLISHED
            and event.visibility == Event.Visibility.PUBLIC
        ):
            event_schema = {
                "@context": "https://schema.org",
                "@type": "SportsEvent",
                "name": event.title,
                "startDate": event.starts_at.isoformat(),
                "url": self.request.build_absolute_uri(event.get_absolute_url()),
                "eventStatus": "https://schema.org/EventScheduled",
                "organizer": {
                    "@type": "Person",
                    "name": event.organizer.get_full_name()
                    or event.organizer.username,
                },
            }
            if event.ends_at:
                event_schema["endDate"] = event.ends_at.isoformat()
            description = event.meta_description or event.summary or event.description
            if description:
                event_schema["description"] = description
            if event.place_name:
                event_schema["location"] = {
                    "@type": "Place",
                    "name": event.place_name,
                }
            elif event.venue_id:
                event_schema["location"] = {
                    "@type": "Place",
                    "name": event.venue.name,
                }
            if event.cover_image_id:
                image_url = self.request.build_absolute_uri(event.cover_image.file.url)
                event_schema["image"] = image_url
                context["social_image_url"] = image_url
            context["structured_data"] = event_schema
        context["event_type_choices"] = Event.EventType.choices
        user = self.request.user
        context["registration"] = None
        context["can_manage"] = _can_manage_event(event, user)
        if user.is_authenticated:
            context["registration"] = EventRegistration.objects.filter(event=event, user=user).first()
            context["my_volunteer_signups"] = {
                s.shift_id: s for s in VolunteerSignup.objects.filter(shift__event=event, user=user)
            }
        else:
            context["my_volunteer_signups"] = {}
        context["updates"] = event.updates.select_related("author")[:20]
        context["gallery_items"] = event.gallery_items.select_related("media")[:30]
        context["results"] = event.results.select_related("user").order_by("position", "-created_at")[:50]
        context["certificates"] = event.result_certificates.select_related("user", "file")[:50]
        context["volunteer_shifts"] = event.volunteer_shifts.prefetch_related("signups__user").all()
        context["carpool_offers"] = event.carpool_offers.select_related("driver").prefetch_related("passengers__user")
        try:
            from marketing.models import Sponsorship
            context["event_sponsors"] = Sponsorship.objects.filter(
                sponsored_object_type="event",
                sponsored_object_id=event.pk,
                status=Sponsorship.Status.ACTIVE,
            ).select_related("sponsor")[:10]
        except Exception:
            context["event_sponsors"] = []
        context["carpool_form"] = CarpoolOfferForm()
        if user.is_authenticated:
            context["my_carpool_offer_ids"] = set(
                CarpoolOffer.objects.filter(event=event, driver=user).values_list("pk", flat=True)
            )
            context["my_carpool_seat_ids"] = set(
                CarpoolPassenger.objects.filter(offer__event=event, user=user).values_list("offer_id", flat=True)
            )
        else:
            context["my_carpool_offer_ids"] = set()
            context["my_carpool_seat_ids"] = set()
        if event.venue_id:
            context["weather_snapshot"] = get_latest_weather_snapshot(event.venue)
        else:
            context["weather_snapshot"] = None
        if context["weather_snapshot"]:
            condition = context["weather_snapshot"].condition.lower()
            context["weather_alert"] = bool(
                context["weather_snapshot"].alerts
            ) or any(
                word in condition
                for word in ("rain", "storm", "thunder", "hail", "snow", "wind")
            )
        if context["can_manage"]:
            context["attendee_list"] = event.registrations.select_related("user")
            context["organizer_analytics"] = {
                "registrations": event.registrations.count(),
                "going": event.registrations.filter(status=EventRegistration.Status.GOING).count(),
                "attended": event.registrations.filter(status=EventRegistration.Status.ATTENDED).count(),
                "results": event.results.count(),
                "certificates": event.result_certificates.count(),
                "volunteers": sum(
                    shift.signups.count()
                    for shift in event.volunteer_shifts.all()
                ),
            }
            context["registration_statuses"] = EventRegistration.Status.choices
            context["update_form"] = EventUpdateForm()
            context["gallery_form"] = EventGalleryItemForm()
            context["result_form"] = EventResultForm()
            context["certificate_form"] = ResultCertificateForm()
            context["shift_form"] = VolunteerShiftForm()
        return context

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        record_impression(
            self.object,
            user=request.user,
            surface="event_detail",
            owner=self.object.organizer,
            team=self.object.team,
            source=classify_traffic_source(
                request.META.get("HTTP_REFERER", ""), request.get_host()
            ),
        )
        return response


class _EventOrganizerMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return is_staff_or_owner(self.request.user, self.get_object(), "organizer")


def _apply_venue_geo(instance):
    if instance.venue_id and not instance.latitude:
        venue = instance.venue
        instance.latitude = venue.latitude
        instance.longitude = venue.longitude
        if not instance.place_name:
            instance.place_name = venue.place_name
    return instance


def _sync_published_at(instance):
    if (
        instance.status == Event.Status.PUBLISHED
        and not instance.published_at
    ):
        instance.published_at = timezone.now()
        instance.save(update_fields=["published_at", "updated_at"])


class EventCreateView(LoginRequiredMixin, CreateView):
    model = Event
    form_class = EventForm

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        from teams.models import Team

        teams = Team.objects.all() if self.request.user.is_staff else Team.objects.filter(
            manager=self.request.user
        )
        form.fields["team"].queryset = teams.order_by("name")
        return form

    def form_valid(self, form):
        form.instance.organizer = self.request.user
        _apply_venue_geo(form.instance)
        response = super().form_valid(form)
        _sync_published_at(self.object)
        return response


class EventUpdateView(_EventOrganizerMixin, UpdateView):
    model = Event
    form_class = EventForm

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        from teams.models import Team

        teams = Team.objects.all() if self.request.user.is_staff else Team.objects.filter(
            manager=self.request.user
        )
        if self.object.team_id:
            teams = teams | Team.objects.filter(pk=self.object.team_id)
        form.fields["team"].queryset = teams.order_by("name").distinct()
        return form

    def form_valid(self, form):
        _apply_venue_geo(form.instance)
        response = super().form_valid(form)
        _sync_published_at(self.object)
        return response


class EventDeleteView(_EventOrganizerMixin, DeleteView):
    model = Event
    success_url = reverse_lazy("events:event_list")


class EventSeriesListView(ListView):
    model = EventSeries
    paginate_by = 20

    def get_queryset(self):
        return apply_search(
            EventSeries.objects.all(),
            self.request,
            ["title", "description"],
        )


class EventSeriesDetailView(DetailView):
    model = EventSeries


class _SeriesOrganizerMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return is_staff_or_owner(self.request.user, self.get_object(), "organizer")


class EventSeriesCreateView(LoginRequiredMixin, CreateView):
    model = EventSeries
    form_class = EventSeriesForm
    formset_class = EventInlineFormSet

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if "formset" not in context:
            context["formset"] = self.formset_class()
        return context

    def form_valid(self, form):
        formset = self.formset_class(self.request.POST, self.request.FILES)
        if not formset.is_valid():
            return self.render_to_response(
                self.get_context_data(form=form, formset=formset)
            )
        form.instance.organizer = self.request.user
        with transaction.atomic():
            self.object = form.save()
            formset.instance = self.object
            events = formset.save(commit=False)
            for event in events:
                event.organizer = self.request.user
                event.save()
        messages.success(self.request, "Event series created.")
        return redirect(self.object.get_absolute_url())


class EventSeriesUpdateView(_SeriesOrganizerMixin, UpdateView):
    model = EventSeries
    form_class = EventSeriesForm


class EventSeriesDeleteView(_SeriesOrganizerMixin, DeleteView):
    model = EventSeries
    success_url = reverse_lazy("events:eventseries_list")


_USER_RSVP_STATUSES = {
    EventRegistration.Status.GOING,
    EventRegistration.Status.INTERESTED,
    EventRegistration.Status.WAITLISTED,
    EventRegistration.Status.CANCELLED,
}


@login_required
def event_rsvp(request, slug):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    if request.method == "POST":
        status = request.POST.get("status", EventRegistration.Status.GOING)
        if status in _USER_RSVP_STATUSES:
            registration = rsvp(request.user, event, status=status)
            payment = getattr(registration, "payment", None)
            if (
                payment is not None
                and payment.status == payment.Status.PENDING
            ):
                messages.success(
                    request,
                    "Registration saved — complete payment to confirm your spot.",
                )
                return redirect(
                    "payments:payment_checkout", public_id=payment.public_id
                )
            messages.success(request, "Registration updated.")
        else:
            messages.error(request, "That status cannot be set by attendees.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def event_update_create(request, slug):
    event = get_object_or_404(Event, slug=slug)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())
    form = EventUpdateForm(request.POST)
    if form.is_valid():
        add_event_update(event, request.user, form.cleaned_data["body"])
        messages.success(request, "Update posted.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def event_gallery_add(request, slug):
    event = get_object_or_404(Event, slug=slug)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())
    form = EventGalleryItemForm(request.POST, request.FILES)
    if form.is_valid():
        asset = create_media_asset(owner=request.user, file=form.cleaned_data["image"], kind="image")
        add_gallery_item(event, asset, caption=form.cleaned_data.get("caption", ""), position=form.cleaned_data.get("position") or 0)
        messages.success(request, "Gallery item added.")
    else:
        messages.error(request, "Could not add gallery item.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def event_result_create(request, slug):
    event = get_object_or_404(Event, slug=slug)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())
    form = EventResultForm(request.POST)
    if form.is_valid():
        add_event_result(
            event,
            form.cleaned_data["user"],
            position=form.cleaned_data.get("position"),
            finish_time=form.cleaned_data.get("finish_time"),
            is_personal_best=form.cleaned_data.get("is_personal_best", False),
        )
        messages.success(request, "Result saved.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def event_certificate_create(request, slug):
    event = get_object_or_404(Event, slug=slug)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())
    form = ResultCertificateForm(request.POST)
    if form.is_valid():
        issue_certificate(
            event,
            form.cleaned_data["user"],
            form.cleaned_data["certificate_number"],
            issued_on=form.cleaned_data.get("issued_on"),
            file=form.cleaned_data.get("file"),
        )
        messages.success(request, "Certificate issued.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def volunteer_shift_create(request, slug):
    event = get_object_or_404(Event, slug=slug)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())
    form = VolunteerShiftForm(request.POST)
    if form.is_valid():
        shift = form.save(commit=False)
        shift.event = event
        shift.save()
        messages.success(request, "Volunteer shift created.")
    return redirect(event.get_absolute_url())


def _get_managed_child(request, model, pk, event):
    obj = get_object_or_404(model, pk=pk, event=event)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return None
    return obj


@login_required
def eventupdate_update(request, slug, update_id):
    event = get_object_or_404(Event, slug=slug)
    update = _get_managed_child(request, EventUpdate, update_id, event)
    if update is None:
        return redirect(event.get_absolute_url())
    if request.method == "POST":
        form = EventUpdateForm(request.POST, instance=update)
        if form.is_valid():
            form.save()
            messages.success(request, "Update edited.")
            return redirect(event.get_absolute_url())
    else:
        form = EventUpdateForm(instance=update)
    return render(
        request,
        "events/eventupdate_form.html",
        {"form": form, "event": event, "update": update},
    )


@login_required
@require_POST
def eventupdate_delete(request, slug, update_id):
    event = get_object_or_404(Event, slug=slug)
    update = _get_managed_child(request, EventUpdate, update_id, event)
    if update is not None:
        update.delete()
        messages.success(request, "Update deleted.")
    return redirect(event.get_absolute_url())


@login_required
def eventresult_update(request, slug, result_id):
    event = get_object_or_404(Event, slug=slug)
    result = _get_managed_child(request, EventResult, result_id, event)
    if result is None:
        return redirect(event.get_absolute_url())
    if request.method == "POST":
        form = EventResultForm(request.POST, instance=result)
        if form.is_valid():
            form.save()
            messages.success(request, "Result updated.")
            return redirect(event.get_absolute_url())
    else:
        form = EventResultForm(instance=result)
    return render(
        request,
        "events/eventresult_form.html",
        {"form": form, "event": event, "result": result},
    )


@login_required
@require_POST
def eventresult_delete(request, slug, result_id):
    event = get_object_or_404(Event, slug=slug)
    result = _get_managed_child(request, EventResult, result_id, event)
    if result is not None:
        result.delete()
        messages.success(request, "Result deleted.")
    return redirect(event.get_absolute_url())


@login_required
def eventgalleryitem_update(request, slug, item_id):
    event = get_object_or_404(Event, slug=slug)
    item = _get_managed_child(request, EventGalleryItem, item_id, event)
    if item is None:
        return redirect(event.get_absolute_url())
    if request.method == "POST":
        form = EventGalleryItemUpdateForm(request.POST, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, "Gallery item updated.")
            return redirect(event.get_absolute_url())
    else:
        form = EventGalleryItemUpdateForm(instance=item)
    return render(
        request,
        "events/eventgalleryitem_form.html",
        {"form": form, "event": event, "item": item},
    )


@login_required
@require_POST
def eventgalleryitem_delete(request, slug, item_id):
    event = get_object_or_404(Event, slug=slug)
    item = _get_managed_child(request, EventGalleryItem, item_id, event)
    if item is not None:
        item.delete()
        messages.success(request, "Gallery item removed.")
    return redirect(event.get_absolute_url())


@login_required
def volunteershift_update(request, slug, shift_id):
    event = get_object_or_404(Event, slug=slug)
    shift = _get_managed_child(request, VolunteerShift, shift_id, event)
    if shift is None:
        return redirect(event.get_absolute_url())
    if request.method == "POST":
        form = VolunteerShiftForm(request.POST, instance=shift)
        if form.is_valid():
            form.save()
            messages.success(request, "Shift updated.")
            return redirect(event.get_absolute_url())
    else:
        form = VolunteerShiftForm(instance=shift)
    return render(
        request,
        "events/volunteershift_form.html",
        {"form": form, "event": event, "shift": shift},
    )


@login_required
@require_POST
def volunteershift_delete(request, slug, shift_id):
    event = get_object_or_404(Event, slug=slug)
    shift = _get_managed_child(request, VolunteerShift, shift_id, event)
    if shift is not None:
        if shift.signups.exists():
            messages.error(request, "Cannot delete a shift that has volunteer signups.")
        else:
            shift.delete()
            messages.success(request, "Shift deleted.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def volunteer_signup_create(request, slug, shift_id):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    shift = get_object_or_404(VolunteerShift, pk=shift_id, event=event)
    signup_for_shift(request.user, shift)
    messages.success(request, "Volunteer signup confirmed.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def volunteer_signup_cancel(request, slug, shift_id):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    shift = get_object_or_404(VolunteerShift, pk=shift_id, event=event)
    signup = VolunteerSignup.objects.filter(shift=shift, user=request.user).first()
    if signup:
        cancel_volunteer_signup(signup)
        messages.success(request, "Volunteer signup cancelled.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def event_registration_status(request, slug, registration_id):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())
    registration = get_object_or_404(EventRegistration, pk=registration_id, event=event)
    status = request.POST.get("status")
    if status in EventRegistration.Status.values:
        try:
            set_registration_status(registration, status)
            messages.success(request, "Registration updated.")
        except RegistrationStateError as exc:
            messages.error(request, str(exc))
    return redirect(event.get_absolute_url())


@login_required
def event_manage(request, slug):
    """Event organizer console: registrants, payments, program, comms, check-in."""
    from django.db.models import Sum

    from payments.models import Payment

    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())

    registrations = (
        EventRegistration.objects.filter(event=event)
        .select_related("user", "payment")
        .order_by("-created_at")
    )
    reg_status = request.GET.get("reg_status", "")
    reg_q = request.GET.get("q", "").strip()
    if reg_status in EventRegistration.Status.values:
        registrations = registrations.filter(status=reg_status)
    if reg_q:
        registrations = registrations.filter(
            Q(user__username__icontains=reg_q)
            | Q(user__first_name__icontains=reg_q)
            | Q(user__last_name__icontains=reg_q)
        )
    base_regs = EventRegistration.objects.filter(event=event)
    status_counts = {
        row["status"]: row["n"]
        for row in base_regs.values("status").annotate(n=Count("pk"))
    }
    unpaid_regs = base_regs.filter(
        payment__status__in=[Payment.Status.PENDING, Payment.Status.FAILED]
    ).select_related("user", "payment")
    revenue = Payment.objects.filter(
        event_registrations__event=event, status=Payment.Status.PAID
    ).aggregate(total=Sum("amount"))["total"] or 0

    results = event.results.select_related("user").order_by("-created_at")[:10]
    certificates = event.result_certificates.select_related("user").order_by(
        "-issued_on"
    )[:10]
    updates = event.updates.select_related("author").order_by("-created_at")[:8]
    shifts = (
        event.volunteer_shifts.prefetch_related("signups__user")
        .order_by("starts_at")[:10]
    )
    carpool_offers = event.carpool_offers.select_related("driver").order_by(
        "-created_at"
    )[:8]

    return render(
        request,
        "events/event_manage.html",
        {
            "event": event,
            "registrations": registrations[:200],
            "reg_status": reg_status,
            "reg_status_choices": EventRegistration.Status.choices,
            "status_counts": status_counts,
            "unpaid_regs": unpaid_regs[:20],
            "revenue": revenue,
            "results": results,
            "certificates": certificates,
            "updates": updates,
            "shifts": shifts,
            "carpool_offers": carpool_offers,
            "checkin_url": reverse("events:event_checkin", kwargs={"slug": slug}),
            "checkin_actions": [{"label": "Check in", "verb": "checkin"}],
        },
    )


@login_required
@require_POST
def event_checkin(request, slug):
    """Day-of bulk check-in: mark selected registrations as attended."""
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    if not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())
    ids = request.POST.getlist("registration_ids")
    count = 0
    for reg in EventRegistration.objects.filter(
        pk__in=ids, event=event, status=EventRegistration.Status.GOING
    ):
        try:
            set_registration_status(reg, EventRegistration.Status.ATTENDED)
            count += 1
        except RegistrationStateError:
            continue
    messages.success(request, f"{count} attendee(s) checked in.")
    return redirect("events:event_manage", slug=slug)


@login_required
def event_chat(request, slug):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    try:
        conversation = get_or_create_event_conversation(event, request.user)
    except PermissionError:
        messages.error(request, "Only going attendees can join the event chat.")
        return redirect(event.get_absolute_url())
    return redirect(conversation.get_absolute_url())


def event_calendar(request, slug):
    event = get_object_or_404(
        publicly_visible(
            Event.objects.visible_to(request.user),
            request.user,
            "organizer",
            [Event.Status.PUBLISHED, Event.Status.COMPLETED],
        ),
        slug=slug,
    )
    from django.utils import timezone
    from datetime import timedelta
    ends_at = event.ends_at or event.starts_at + timedelta(hours=1)

    def ics_datetime(value):
        return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def escape(value):
        return str(value or "").replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")

    ics = "\r\n".join([
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SportConnect//Events//EN",
        "BEGIN:VEVENT",
        f"UID:{event.slug}@sportconnect",
        f"DTSTAMP:{ics_datetime(timezone.now())}",
        f"DTSTART:{ics_datetime(event.starts_at)}",
        f"DTEND:{ics_datetime(ends_at)}",
        f"SUMMARY:{escape(event.title)}",
        f"DESCRIPTION:{escape(event.summary or event.description)}",
        f"LOCATION:{escape(event.place_name or (event.venue.name if event.venue_id else ''))}",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ])
    response = HttpResponse(ics, content_type="text/calendar")
    response["Content-Disposition"] = f'attachment; filename="{event.slug}.ics"'
    return response


@login_required
@require_POST
def carpool_offer_create(request, slug):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    form = CarpoolOfferForm(request.POST)
    if form.is_valid():
        offer = form.save(commit=False)
        offer.event = event
        offer.driver = request.user
        offer.save()
        messages.success(request, "Carpool offer posted.")
    else:
        messages.error(request, "Could not post carpool offer.")
    return redirect(event.get_absolute_url())


def _get_carpool_offer(event, offer_id):
    return get_object_or_404(
        CarpoolOffer.objects.select_related("event", "driver"),
        pk=offer_id,
        event=event,
    )


@login_required
@require_POST
def carpool_join(request, slug, offer_id):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    offer = _get_carpool_offer(event, offer_id)
    try:
        join_carpool_offer(request.user, offer)
        messages.success(request, "Seat requested.")
    except CarpoolFullError:
        messages.error(request, "This carpool offer is full.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def carpool_leave(request, slug, offer_id):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    offer = _get_carpool_offer(event, offer_id)
    leave_carpool_offer(request.user, offer)
    messages.success(request, "Seat released.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def carpool_offer_delete(request, slug, offer_id):
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    offer = _get_carpool_offer(event, offer_id)
    if request.user != offer.driver and not _can_manage_event(event, request.user):
        messages.error(request, "Permission denied.")
        return redirect(event.get_absolute_url())
    cancel_carpool_offer(offer)
    messages.success(request, "Carpool offer removed.")
    return redirect(event.get_absolute_url())


my_certificates = MyCertificatesView.as_view()
event_list = EventListView.as_view()
my_registrations = MyRegistrationsView.as_view()
event_detail = EventDetailView.as_view()
event_create = EventCreateView.as_view()
event_update = EventUpdateView.as_view()
event_delete = EventDeleteView.as_view()
eventseries_list = EventSeriesListView.as_view()
eventseries_detail = EventSeriesDetailView.as_view()
eventseries_create = EventSeriesCreateView.as_view()
eventseries_update = EventSeriesUpdateView.as_view()
eventseries_delete = EventSeriesDeleteView.as_view()
