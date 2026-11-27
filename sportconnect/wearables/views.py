import secrets

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.view_mixins import (
    OwnerScopedQuerysetMixin,
    apply_search,
    status_tab_context,
)

from .forms import (
    DailyActivitySummaryForm,
    NutritionLogEntryForm,
    RecoveryMetricForm,
    SleepRecordForm,
    WearableConnectForm,
)
from .models import (
    DailyActivitySummary,
    ImportedActivity,
    NutritionLogEntry,
    RecoveryMetric,
    SleepRecord,
    WearableConnection,
    WearableSyncRun,
)
from .providers import is_provider_supported
from .services import (
    connect_wearable_oauth,
    connect_wearable_stub,
    create_strava_subscription,
    delete_strava_subscription,
    disconnect_wearable,
    get_oauth_authorize_url,
    list_strava_subscriptions,
    record_webhook_event,
    run_sync_for_connection,
    run_sync_for_user,
    set_activity_auto_post,
    share_imported_activity,
    strava_subscription_configured,
)


@login_required
@require_POST
def importedactivity_share(request, pk):
    activity = get_object_or_404(
        ImportedActivity.objects.select_related("connection__user"),
        pk=pk,
        connection__user=request.user,
    )
    post = share_imported_activity(request.user, activity)
    messages.success(request, "Workout shared to your feed.")
    return redirect(post.get_absolute_url())


@login_required
@require_POST
def wearableconnection_auto_post(request, pk):
    connection = get_object_or_404(
        WearableConnection, pk=pk, user=request.user
    )
    enabled = request.POST.get("auto_post") == "on"
    set_activity_auto_post(connection, enabled)
    messages.success(
        request,
        "New activities will be posted to your feed."
        if enabled
        else "Automatic activity posts turned off.",
    )
    return redirect("wearables:wearableconnection_detail", pk=connection.pk)


class WearableConnectionListView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = WearableConnection
    owner_field = "user"
    paginate_by = 20
    context_object_name = "wearableconnection_list"

    def get_queryset(self):
        queryset = super().get_queryset()
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in WearableConnection.Status.values:
            queryset = queryset.filter(status=status)
        return apply_search(queryset, self.request, ["provider", "external_id"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["connect_form"] = WearableConnectForm()
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                WearableConnection.Status.choices,
            )
        )
        return context


class WearableSyncRunListView(LoginRequiredMixin, ListView):
    model = WearableSyncRun
    paginate_by = 20
    context_object_name = "wearablesyncrun_list"

    def get_queryset(self):
        queryset = apply_search(
            WearableSyncRun.objects.filter(
                connection__user=self.request.user
            ).select_related("connection"),
            self.request,
            ["connection__provider", "error_message"],
        )
        self._base_qs = queryset
        status = self.request.GET.get("status", "")
        if status in WearableSyncRun.Status.values:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                WearableSyncRun.Status.choices,
            )
        )
        return context


@login_required
@require_POST
def wearable_connect(request):
    form = WearableConnectForm(request.POST)
    if form.is_valid():
        provider = form.cleaned_data["provider"]
        authorize_url, state = get_oauth_authorize_url(
            provider, request=request
        )
        if authorize_url:
            request.session["wearable_oauth_state"] = state
            request.session["wearable_oauth_provider"] = provider
            return redirect(authorize_url)
        if not is_provider_supported(provider):
            messages.warning(
                request,
                f"{provider} integration is not yet available; "
                "connected in offline/demo mode (no live sync).",
            )
        else:
            messages.success(request, f"{provider} connected (offline mode).")
        connect_wearable_stub(request.user, provider)
    else:
        messages.error(request, "Choose a valid wearable provider.")
    return redirect("wearables:wearableconnection_list")


@login_required
@require_GET
def wearable_oauth_callback(request):
    provider = request.GET.get("provider") or request.session.pop(
        "wearable_oauth_provider", None
    )
    state = request.session.pop("wearable_oauth_state", None)
    code = request.GET.get("code", "")
    if (
        not provider
        or not code
        or request.GET.get("state") != state
        or not state
    ):
        messages.error(request, "Wearable authorization failed or expired.")
        return redirect("wearables:wearableconnection_list")
    try:
        connect_wearable_oauth(request.user, provider, code)
    except Exception as exc:
        messages.error(request, f"Could not connect {provider}: {exc}")
    else:
        messages.success(request, f"{provider} connected.")
    return redirect("wearables:wearableconnection_list")


@csrf_exempt
def wearable_webhook(request):
    """Provider webhook endpoint (Strava subscription verification + events)."""
    import json
    import os

    if request.method == "GET":
        # Strava subscription handshake.
        verify_token = os.environ.get(
            "SPORTCONNECT_STRAVA_WEBHOOK_VERIFY_TOKEN", ""
        )
        if (
            request.GET.get("hub.mode") == "subscribe"
            and request.GET.get("hub.verify_token") == verify_token
            and verify_token
        ):
            return HttpResponse(request.GET.get("hub.challenge", ""))
        return HttpResponse(status=403)
    if request.method != "POST":
        return HttpResponse(status=405)
    try:
        import ujson

        data = ujson.loads(request.body or b"{}")
    except ValueError:
        return HttpResponse(status=400)
    from .schemas import StravaWebhookEvent

    try:
        StravaWebhookEvent.model_validate(data)
    except Exception:
        return HttpResponse(status=400)
    object_id = data.get("object_id")
    event_type = f"{data.get('object_type', 'unknown')}.{data.get('aspect_type', 'unknown')}"
    record_webhook_event(
        provider=WearableConnection.Provider.STRAVA,
        external_id=f"{data.get('object_type')}:{object_id}:{data.get('event_time')}",
        event_type=event_type,
        payload=data,
    )
    return JsonResponse({"status": "ok"})


def strava_subscriptions(request):
    """Staff-only management of the app-level Strava push subscription."""
    if not request.user.is_staff:
        from django.core.exceptions import PermissionDenied

        raise PermissionDenied
    context = {
        "configured": strava_subscription_configured(),
        "subscriptions": [],
        "error": "",
    }
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "create":
                create_strava_subscription(
                    callback_url=request.POST.get("callback_url", "").strip(),
                    verify_token=(
                        request.POST.get("verify_token", "").strip()
                        or secrets.token_urlsafe(24)
                    ),
                )
                messages.success(request, "Strava subscription created.")
            elif action == "delete":
                delete_strava_subscription(request.POST.get("subscription_id"))
                messages.success(request, "Strava subscription deleted.")
        except Exception as exc:  # noqa: BLE001 - surface provider errors
            messages.error(request, f"Strava subscription error: {exc}")
        return redirect("wearables:strava_subscriptions")
    if context["configured"]:
        try:
            context["subscriptions"] = list_strava_subscriptions()
        except Exception as exc:  # noqa: BLE001
            context["error"] = str(exc)
    return render(request, "wearables/strava_subscriptions.html", context)


@login_required
@require_POST
def wearable_disconnect(request, pk):
    connection = get_object_or_404(WearableConnection, pk=pk, user=request.user)
    disconnect_wearable(connection)
    messages.success(request, "Wearable disconnected and saved credentials removed.")
    return redirect("wearables:wearableconnection_list")


@login_required
@require_POST
def wearable_sync(request, pk):
    connection = get_object_or_404(WearableConnection, pk=pk, user=request.user)
    if connection.status != WearableConnection.Status.CONNECTED:
        messages.error(request, "Reconnect this wearable before syncing.")
        return redirect("wearables:wearableconnection_detail", pk=connection.pk)
    run = run_sync_for_connection(connection)
    if run.status == run.Status.SUCCEEDED:
        messages.success(
            request,
            "Sync completed."
            if not (connection.access_token or "").startswith("stub-")
            else "Sync completed (offline mode).",
        )
    else:
        messages.error(request, f"Sync failed: {run.error_message}")
    return redirect("wearables:wearablesyncrun_list")


@login_required
@require_POST
def wearable_sync_all(request):
    run_sync_for_user(request.user)
    messages.success(request, "Sync started for all connected wearables.")
    return redirect("wearables:wearablesyncrun_list")




class ImportedActivityDetailView(LoginRequiredMixin, DetailView):
    model = ImportedActivity
    template_name = "wearables/importedactivity_detail.html"
    context_object_name = "activity"

    def get_queryset(self):
        return ImportedActivity.objects.filter(
            connection__user=self.request.user
        ).select_related("connection")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        streams = self.object.gps_route or {}
        route = streams.get("route") or []
        heartrate = streams.get("heartrate") or []
        context["route_points"] = _route_polyline(route)
        context["hr_points"] = _series_polyline(heartrate)
        context["sample_count"] = streams.get("sample_count", 0)
        return context


def _route_polyline(route, width=640, height=360, pad=12):
    """Project [[lat,lng],...] onto an SVG viewBox; returns points string."""
    if len(route) < 2:
        return ""
    lats = [p[0] for p in route]
    lngs = [p[1] for p in route]
    min_lat, max_lat = min(lats), max(lats)
    min_lng, max_lng = min(lngs), max(lngs)
    lat_span = max_lat - min_lat or 1e-9
    lng_span = max_lng - min_lng or 1e-9
    # Preserve aspect ratio: fit inside width/height.
    scale = min(
        (width - 2 * pad) / lng_span,
        (height - 2 * pad) / lat_span,
    )
    off_x = (width - lng_span * scale) / 2
    off_y = (height - lat_span * scale) / 2
    points = []
    for lat, lng in route:
        x = off_x + (lng - min_lng) * scale
        y = height - off_y - (lat - min_lat) * scale
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)


def _series_polyline(values, width=640, height=120, pad=8):
    """Sparkline points for a 1-D series (e.g. heart rate)."""
    values = [v for v in values if v is not None]
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = hi - lo or 1
    step = (width - 2 * pad) / (len(values) - 1)
    points = []
    for i, v in enumerate(values):
        x = pad + i * step
        y = height - pad - ((v - lo) / span) * (height - 2 * pad)
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)


class WearableConnectionDetailView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DetailView):
    model = WearableConnection
    owner_field = "user"
    context_object_name = "wearableconnection"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["imported_activities"] = self.object.imported_activities.all()[:20]
        return context


@login_required
def wearable_dashboard(request):
    import json

    from django.core.serializers.json import DjangoJSONEncoder

    context = {
        "connections": WearableConnection.objects.filter(user=request.user).order_by("provider"),
        "activities": ImportedActivity.objects.filter(
            connection__user=request.user
        ).select_related("connection").order_by("-started_at")[:20],
        "sleep_records": SleepRecord.objects.filter(user=request.user).order_by("-recorded_on")[:14],
        "recovery_metrics": RecoveryMetric.objects.filter(user=request.user).order_by("-recorded_on")[:20],
        "nutrition_entries": NutritionLogEntry.objects.filter(user=request.user).order_by("-logged_on")[:20],
        "daily_activity": DailyActivitySummary.objects.filter(user=request.user).order_by("-date")[:14],
        "sync_runs": WearableSyncRun.objects.filter(
            connection__user=request.user
        ).select_related("connection").order_by("-created_at")[:20],
    }
    context["chart_data"] = json.dumps(
        {
            "daily_activity": [
                {
                    "date": s.date.isoformat(),
                    "steps": s.steps,
                    "distance_m": float(s.distance_m or 0),
                    "calories": s.calories,
                    "active_minutes": s.active_minutes,
                }
                for s in reversed(context["daily_activity"])
            ],
            "sleep": [
                {
                    "date": s.recorded_on.isoformat(),
                    "minutes": s.duration_minutes or 0,
                    "quality": s.quality,
                }
                for s in reversed(context["sleep_records"])
            ],
            "recovery": [
                {
                    "date": m.recorded_on.isoformat(),
                    "metric": m.metric,
                    "value": float(m.value),
                    "unit": m.unit,
                }
                for m in context["recovery_metrics"]
            ],
        },
        cls=DjangoJSONEncoder,
    )
    return render(request, "wearables/dashboard.html", context)

wearableconnection_list = WearableConnectionListView.as_view()
wearablesyncrun_list = WearableSyncRunListView.as_view()
wearableconnection_detail = WearableConnectionDetailView.as_view()


# ── Manual entry CRUD (sleep, recovery, nutrition, daily activity) ──────────


class _UserOwnedEntryMixin(LoginRequiredMixin, OwnerScopedQuerysetMixin):
    """Scope entries to the requesting user and redirect to the dashboard."""

    owner_field = "user"
    success_url = "/wearables/dashboard/"

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class SleepRecordCreateView(_UserOwnedEntryMixin, CreateView):
    model = SleepRecord
    form_class = SleepRecordForm
    template_name = "wearables/entry_form.html"


class SleepRecordUpdateView(_UserOwnedEntryMixin, UpdateView):
    model = SleepRecord
    form_class = SleepRecordForm
    template_name = "wearables/entry_form.html"


class SleepRecordDeleteView(_UserOwnedEntryMixin, DeleteView):
    model = SleepRecord
    template_name = "wearables/entry_confirm_delete.html"


class RecoveryMetricCreateView(_UserOwnedEntryMixin, CreateView):
    model = RecoveryMetric
    form_class = RecoveryMetricForm
    template_name = "wearables/entry_form.html"


class RecoveryMetricUpdateView(_UserOwnedEntryMixin, UpdateView):
    model = RecoveryMetric
    form_class = RecoveryMetricForm
    template_name = "wearables/entry_form.html"


class RecoveryMetricDeleteView(_UserOwnedEntryMixin, DeleteView):
    model = RecoveryMetric
    template_name = "wearables/entry_confirm_delete.html"


class NutritionLogEntryCreateView(_UserOwnedEntryMixin, CreateView):
    model = NutritionLogEntry
    form_class = NutritionLogEntryForm
    template_name = "wearables/entry_form.html"


class NutritionLogEntryUpdateView(_UserOwnedEntryMixin, UpdateView):
    model = NutritionLogEntry
    form_class = NutritionLogEntryForm
    template_name = "wearables/entry_form.html"


class NutritionLogEntryDeleteView(_UserOwnedEntryMixin, DeleteView):
    model = NutritionLogEntry
    template_name = "wearables/entry_confirm_delete.html"


class DailyActivitySummaryCreateView(_UserOwnedEntryMixin, CreateView):
    model = DailyActivitySummary
    form_class = DailyActivitySummaryForm
    template_name = "wearables/entry_form.html"


class DailyActivitySummaryUpdateView(_UserOwnedEntryMixin, UpdateView):
    model = DailyActivitySummary
    form_class = DailyActivitySummaryForm
    template_name = "wearables/entry_form.html"


class DailyActivitySummaryDeleteView(_UserOwnedEntryMixin, DeleteView):
    model = DailyActivitySummary
    template_name = "wearables/entry_confirm_delete.html"


sleeprecord_create = SleepRecordCreateView.as_view()
sleeprecord_update = SleepRecordUpdateView.as_view()
sleeprecord_delete = SleepRecordDeleteView.as_view()
recoverymetric_create = RecoveryMetricCreateView.as_view()
recoverymetric_update = RecoveryMetricUpdateView.as_view()
recoverymetric_delete = RecoveryMetricDeleteView.as_view()
nutritionlogentry_create = NutritionLogEntryCreateView.as_view()
nutritionlogentry_update = NutritionLogEntryUpdateView.as_view()
nutritionlogentry_delete = NutritionLogEntryDeleteView.as_view()
dailyactivitysummary_create = DailyActivitySummaryCreateView.as_view()
dailyactivitysummary_update = DailyActivitySummaryUpdateView.as_view()
dailyactivitysummary_delete = DailyActivitySummaryDeleteView.as_view()
