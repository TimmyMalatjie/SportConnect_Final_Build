import hashlib
import json
import secrets

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.serializers.json import DjangoJSONEncoder
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST
from django.db.models import Q
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from core.view_mixins import apply_search

from .forms import WebhookEndpointForm
from .models import ApiKey, ApiUsageLog, WebhookDelivery, WebhookEndpoint
from .services import create_api_key, create_webhook_endpoint, process_pending_webhooks
from core.view_mixins import OwnerScopedQuerysetMixin


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _json(data, status=200):
    return JsonResponse(data, status=status, encoder=DjangoJSONEncoder, safe=isinstance(data, dict))


def _error(msg, status=400):
    return _json({"error": msg}, status=status)


API_RATE_LIMIT_PER_MINUTE = 120
PUBLIC_RATE_LIMIT_PER_MINUTE = 60


def _rate_limit_exceeded(bucket, limit):
    """Fixed-window rate limit via cache. Returns True when over the limit."""
    from django.core.cache import cache
    key = f"api_rl:{bucket}"
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, 60)
        return False
    return count > limit


def _check_scope(api_key, required):
    """Bearer keys must hold the scope; session auth is unrestricted."""
    if api_key is None:
        return None
    scopes = api_key.scopes or []
    if ApiKey.Scope.ADMIN in scopes or required in scopes:
        return None
    return _error(f"API key missing required scope: {required}.", 403)


def _resolve_api_user(request):
    """Return (user, api_key, error_response).

    Accepts session auth or Bearer ApiKey. Enforces per-identity rate
    limiting and read/write scope checks on API keys.
    """
    if request.user.is_authenticated:
        user, api_key = request.user, None
        bucket = f"u:{user.pk}"
    else:
        auth = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth.startswith("Bearer "):
            return None, None, _error("Authentication required.", 401)
        raw = auth[7:]
        prefix = raw[:8]
        key_hash = hashlib.sha256(raw.encode()).hexdigest()
        try:
            api_key = ApiKey.objects.select_related("owner").get(
                key_prefix=prefix, key_hash=key_hash, is_active=True
            )
        except ApiKey.DoesNotExist:
            return None, None, _error("Invalid or inactive API key.", 401)
        if api_key.expires_at and api_key.expires_at < timezone.now():
            return None, None, _error("API key expired.", 401)
        user = api_key.owner
        bucket = f"k:{api_key.pk}"
        api_key.last_used_at = timezone.now()
        api_key.save(update_fields=["last_used_at"])

    request.api_key = api_key
    request.api_user = user

    if _rate_limit_exceeded(bucket, API_RATE_LIMIT_PER_MINUTE):
        return None, None, _json({"error": "Rate limit exceeded."}, status=429)

    required_scope = "read" if request.method in ("GET", "HEAD", "OPTIONS") else "write"
    scope_err = _check_scope(api_key, required_scope)
    if scope_err:
        return None, None, scope_err

    return user, api_key, None


def _public_guard(request):
    """Rate-limit unauthenticated public endpoints by client IP."""
    ip = request.META.get("REMOTE_ADDR") or "unknown"
    if _rate_limit_exceeded(f"pub:{ip}", PUBLIC_RATE_LIMIT_PER_MINUTE):
        return _json({"error": "Rate limit exceeded."}, status=429)
    return None


# ---------------------------------------------------------------------------
# Management views (HTML)
# ---------------------------------------------------------------------------

class ApiKeyCreateForm(forms.ModelForm):
    scopes = forms.MultipleChoiceField(
        choices=ApiKey.Scope.choices,
        initial=[ApiKey.Scope.READ],
        widget=forms.CheckboxSelectMultiple,
        help_text="Read allows GET endpoints; write also allows POST.",
    )

    class Meta:
        model = ApiKey
        fields = ["name"]


class DeveloperPortalView(LoginRequiredMixin, TemplateView):
    template_name = "api/developer_portal.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["api_key_count"] = ApiKey.objects.filter(owner=self.request.user).count()
        context["webhook_endpoint_count"] = WebhookEndpoint.objects.filter(owner=self.request.user).count()
        return context


class EndpointDirectoryView(LoginRequiredMixin, TemplateView):
    """Browsable directory of every endpoint in the project.

    Generated from the URL resolver via endpoint_registry so it always
    matches urls.py. Auth column is advisory (see endpoint_registry docs).
    """

    template_name = "api/endpoint_directory.html"

    def get_context_data(self, **kwargs):
        from .endpoint_registry import collect_endpoints

        context = super().get_context_data(**kwargs)
        context.update(collect_endpoints())
        return context


class ApiUsageLogListView(LoginRequiredMixin, ListView):
    model = ApiUsageLog
    paginate_by = 50
    context_object_name = "apiusagelog_list"

    def get_queryset(self):
        return apply_search(
            ApiUsageLog.objects.filter(
                Q(api_key__owner=self.request.user) | Q(user=self.request.user)
            ).select_related("api_key"),
            self.request,
            ["path", "method", "api_key__name"],
        )


class ApiKeyListView(LoginRequiredMixin, ListView):
    model = ApiKey
    paginate_by = 20
    context_object_name = "apikey_list"

    def get_queryset(self):
        queryset = apply_search(
            ApiKey.objects.filter(owner=self.request.user).order_by("-created_at"),
            self.request,
            ["name", "key_prefix"],
        )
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


class ApiKeyCreateView(LoginRequiredMixin, CreateView):
    model = ApiKey
    form_class = ApiKeyCreateForm
    template_name = "api/apikey_form.html"
    success_url = reverse_lazy("api:apikey_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        raw = secrets.token_urlsafe(32)
        form.instance.key_prefix = raw[:8]
        form.instance.key_hash = hashlib.sha256(raw.encode()).hexdigest()
        form.instance.scopes = form.cleaned_data.get("scopes") or [ApiKey.Scope.READ]
        response = super().form_valid(form)
        self.request.session["new_api_key"] = raw
        return redirect("api:apikey_reveal")


@login_required
def apikey_reveal(request):
    raw = request.session.pop("new_api_key", None)
    if not raw:
        return redirect("api:apikey_list")
    return render(request, "api/apikey_reveal.html", {"raw_key": raw})


class WebhookEndpointListView(LoginRequiredMixin, ListView):
    model = WebhookEndpoint
    paginate_by = 20
    context_object_name = "webhookendpoint_list"

    def get_queryset(self):
        queryset = apply_search(
            WebhookEndpoint.objects.filter(owner=self.request.user).order_by(
                "-created_at"
            ),
            self.request,
            ["url", "description"],
        )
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


class WebhookEndpointUpdateView(LoginRequiredMixin, OwnerScopedQuerysetMixin, UpdateView):
    model = WebhookEndpoint
    form_class = WebhookEndpointForm
    template_name = "api/webhookendpoint_form.html"
    context_object_name = "endpoint"

    def get_initial(self):
        initial = super().get_initial()
        initial["subscribed_events"] = ", ".join(self.object.subscribed_events)
        return initial

    def form_valid(self, form):
        form.instance.subscribed_events = form.cleaned_data["subscribed_events"]
        response = super().form_valid(form)
        messages.success(self.request, "Webhook endpoint updated.")
        return response

    def get_success_url(self):
        return reverse_lazy("api:webhookendpoint_list")


class WebhookEndpointDeleteView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DeleteView):
    model = WebhookEndpoint
    template_name = "api/webhookendpoint_confirm_delete.html"
    context_object_name = "endpoint"
    success_url = reverse_lazy("api:webhookendpoint_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Webhook endpoint deleted.")
        return response


@login_required
def webhookendpoint_create(request):
    if request.method == "POST":
        form = WebhookEndpointForm(request.POST)
        if form.is_valid():
            endpoint = form.save(commit=False)
            endpoint.owner = request.user
            endpoint.subscribed_events = form.cleaned_data.get("subscribed_events") or []
            endpoint.secret = endpoint.secret or secrets.token_hex(16)
            endpoint.save()
            messages.success(request, "Webhook endpoint created.")
            return redirect("api:webhookendpoint_list")
    else:
        form = WebhookEndpointForm()
    return render(request, "api/webhookendpoint_form.html", {"form": form})


@login_required
@require_POST
def webhook_deliveries_process(request):
    if request.user.is_staff:
        count = process_pending_webhooks(limit=100)
        messages.success(request, f"Processed {count} webhook deliveries.")
    else:
        messages.error(request, "Permission denied.")
    return redirect("api:webhookendpoint_list")


# ---------------------------------------------------------------------------
# v1 – Public JSON endpoints (no auth required)
# ---------------------------------------------------------------------------

@require_http_methods(["GET"])
def public_health(request):
    guard = _public_guard(request)
    if guard:
        return guard
    return _json({"status": "ok", "timestamp": timezone.now().isoformat()})


@require_http_methods(["GET"])
def public_events(request):
    guard = _public_guard(request)
    if guard:
        return guard
    from events.models import Event
    qs = Event.objects.filter(status="published").order_by("-starts_at")[:50]
    data = [
        {
            "id": e.pk,
            "title": e.title,
            "slug": e.slug,
            "summary": getattr(e, "summary", ""),
            "event_type": e.event_type,
            "starts_at": e.starts_at,
            "place_name": getattr(e, "place_name", ""),
        }
        for e in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET"])
def public_jobs(request):
    guard = _public_guard(request)
    if guard:
        return guard
    from jobs.models import JobListing
    qs = JobListing.objects.filter(status="active").select_related(
        "employer"
    ).order_by("-created_at")[:50]
    data = [
        {
            "id": j.pk,
            "title": j.title,
            "slug": j.slug,
            "listing_type": j.listing_type,
            "description": j.description[:300],
            "organization": str(j.employer) if j.employer_id else None,
        }
        for j in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET"])
def public_articles(request):
    guard = _public_guard(request)
    if guard:
        return guard
    from education.models import Article
    qs = Article.objects.filter(status="published").order_by("-published_at")[:50]
    data = [
        {
            "id": a.pk,
            "title": a.title,
            "slug": a.slug,
            "summary": getattr(a, "summary", ""),
            "published_at": a.published_at,
        }
        for a in qs
    ]
    return _json({"results": data, "count": len(data)})


# ---------------------------------------------------------------------------
# v1 – Authenticated JSON endpoints
# ---------------------------------------------------------------------------

@require_http_methods(["GET"])
def api_me(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    profile = getattr(user, "profile", None)
    return _json({
        "id": user.pk,
        "username": user.username,
        "email": user.email,
        "full_name": user.get_full_name(),
        "signup_role": getattr(user, "signup_role", ""),
        "roles": sorted(getattr(user, "roles", {getattr(user, "signup_role", "")})),
        "profile_slug": profile.slug if profile else None,
        "is_verified": getattr(profile, "is_verified", False) if profile else False,
    })


@require_http_methods(["GET"])
def api_posts(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from posts.models import Post
    qs = Post.objects.published().visible_to(user).select_related("author").order_by("-created_at")[:50]
    data = [
        {
            "id": p.pk,
            "author": p.author.get_full_name() or p.author.username,
            "post_type": p.post_type,
            "body": p.body[:500],
            "comment_count": p.comment_count,
            "reaction_count": p.reaction_count,
            "created_at": p.created_at,
            "url": request.build_absolute_uri(p.get_absolute_url()),
        }
        for p in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET", "POST"])
@csrf_exempt
def api_posts_create(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    if request.method == "GET":
        return api_posts(request)
    try:
        import ujson

        payload = ujson.loads(request.body)
    except (ValueError, TypeError):
        return _error("Invalid JSON body.")
    body = (payload.get("body") or "").strip()
    post_type = payload.get("post_type", "training_update")
    if not body:
        return _error("body is required.")
    from core.sanitize import sanitize_html

    body = sanitize_html(body)
    from django.utils import timezone
    from posts.models import Post
    if post_type not in Post.PostType.values:
        return _error(f"Invalid post_type. Allowed: {', '.join(Post.PostType.values)}")
    from moderation.services import auto_moderate_text
    action, _matches = auto_moderate_text(body, scope="post")
    if action == "block":
        return _error("This post was blocked by community safety rules.", status=403)
    post = Post.objects.create(
        author=user,
        body=body,
        post_type=post_type,
        status=Post.Status.PUBLISHED,
        published_at=timezone.now(),
    )
    from posts.services import create_mentions, notify_hashtag_followers
    notify_hashtag_followers(post)
    create_mentions(user, post)
    return _json({"id": post.pk, "created": True}, status=201)


@require_http_methods(["GET"])
def api_notifications(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from notifications.models import Notification
    qs = Notification.objects.filter(recipient=user).order_by("-created_at")[:50]
    data = [
        {
            "id": n.pk,
            "kind": n.kind,
            "title": n.title,
            "is_read": n.is_read,
            "url": n.url,
            "created_at": n.created_at,
        }
        for n in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["POST"])
@csrf_exempt
def api_notifications_mark_read(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from notifications.models import Notification
    updated = Notification.objects.filter(recipient=user, is_read=False).update(is_read=True)
    return _json({"marked_read": updated})


@require_http_methods(["GET"])
def api_feed(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    # Same algorithmic feed as the web UI so API and web never diverge.
    from discovery.scoring import feed_item_payload, flatten_feed
    from discovery.services import build_algorithm_feed

    algo_feed = build_algorithm_feed(user, limit=30)
    items = flatten_feed(algo_feed, limit=30)
    data = [feed_item_payload(item) for item in items]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET"])
def api_communities(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from communities.models import Community
    qs = (
        Community.objects.visible_to(user)
        .order_by("-member_count")[:50]
    )
    data = [
        {
            "id": c.pk,
            "name": c.name,
            "slug": c.slug,
            "community_type": c.community_type,
            "member_count": c.member_count,
            "join_policy": c.join_policy,
        }
        for c in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET"])
def api_profile(request, slug):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from profiles.models import Profile
    profile = get_object_or_404(
        Profile.objects.select_related("user"), slug=slug
    )
    is_owner = user.is_authenticated and profile.user_id == user.pk
    privacy_setting = getattr(profile.user, "privacy_setting", None)
    if not is_owner and not (privacy_setting and privacy_setting.visibility == "public"):
        return _error("Profile is not publicly visible.", 404)
    return _json({
        "slug": profile.slug,
        "full_name": profile.user.get_full_name(),
        "username": profile.user.username,
        "bio": getattr(profile, "bio", ""),
        "is_verified": getattr(profile, "is_verified", False),
    })


# ---------------------------------------------------------------------------
# v1 – bookings, teams, events, messaging
# ---------------------------------------------------------------------------

@require_http_methods(["GET"])
def api_services(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from bookings.models import Service
    qs = Service.objects.filter(is_active=True).select_related("owner")[:50]
    data = [
        {
            "id": s.pk,
            "name": s.name,
            "owner": s.owner.username,
            "duration_minutes": s.duration_minutes,
            "rate_amount": str(s.rate_amount) if s.rate_amount is not None else None,
            "currency": s.rate_currency_code,
        }
        for s in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET", "POST"])
@csrf_exempt
def api_bookings(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from bookings.models import Booking
    if request.method == "GET":
        qs = (
            Booking.objects.for_participant(user)
            .select_related("service", "service__owner")
            .order_by("-starts_at")[:50]
        )
        data = [
            {
                "id": b.pk,
                "service": b.service.name,
                "provider": b.service.owner.username,
                "starts_at": b.starts_at,
                "status": b.status,
                "session_mode": b.session_mode,
            }
            for b in qs
        ]
        return _json({"results": data, "count": len(data)})

    try:
        import ujson

        payload = ujson.loads(request.body)
    except (ValueError, TypeError):
        return _error("Invalid JSON body.")
    from django.utils.dateparse import parse_datetime
    from bookings.models import Service
    from bookings.services import create_booking
    from bookings.exceptions import BookingConflictError, BookingStateError

    service = Service.objects.filter(pk=payload.get("service_id"), is_active=True).first()
    if service is None:
        return _error("service_id is required and must reference an active service.", 404)
    starts_at = parse_datetime(str(payload.get("starts_at") or ""))
    if starts_at is None:
        return _error("starts_at must be an ISO datetime.")
    session_mode = payload.get("session_mode", Booking.SessionMode.IN_PERSON)
    if session_mode not in Booking.SessionMode.values:
        return _error(f"Invalid session_mode. Allowed: {', '.join(Booking.SessionMode.values)}")
    try:
        booking = create_booking(
            owner=user,
            service=service,
            starts_at=starts_at,
            session_mode=session_mode,
            notes=(payload.get("notes") or "")[:2000],
        )
    except (BookingConflictError, BookingStateError) as exc:
        return _error(str(exc), 409)
    return _json(
        {
            "id": booking.pk,
            "service": booking.service.name,
            "starts_at": booking.starts_at,
            "status": booking.status,
            "created": True,
        },
        status=201,
    )


@require_http_methods(["GET"])
def api_teams(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from teams.models import Team
    qs = Team.objects.visible_to(user).select_related("sport", "manager")[:50]
    data = [
        {
            "id": t.pk,
            "name": t.name,
            "slug": t.slug,
            "sport": t.sport.name if t.sport_id else None,
            "member_count": t.member_count,
            "manager": t.manager.username if t.manager_id else None,
        }
        for t in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET"])
def api_events(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from events.models import Event
    qs = (
        Event.objects.published()
        .visible_to(user)
        .filter(starts_at__gte=timezone.now())
        .select_related("venue", "organizer")
        .order_by("starts_at")[:50]
    )
    data = [
        {
            "id": e.pk,
            "title": e.title,
            "slug": e.slug,
            "event_type": e.event_type,
            "starts_at": e.starts_at,
            "venue": e.venue.name if e.venue_id else None,
            "organizer": e.organizer.username,
            "entry_fee": str(e.entry_fee) if e.entry_fee is not None else None,
        }
        for e in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["POST"])
@csrf_exempt
def api_event_rsvp(request, slug):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from events.models import Event, EventRegistration
    from events.services import rsvp
    from events.exceptions import RegistrationStateError

    event = get_object_or_404(
        Event.objects.published().visible_to(user), slug=slug
    )
    try:
        import ujson

        payload = ujson.loads(request.body or b"{}")
    except (ValueError, TypeError):
        payload = {}
    status = payload.get("status", EventRegistration.Status.GOING)
    try:
        registration = rsvp(user, event, status=status)
    except RegistrationStateError as exc:
        return _error(str(exc), 400)
    return _json(
        {"event": event.slug, "status": registration.status, "created": True},
        status=201,
    )


@require_http_methods(["GET"])
def api_conversations(request):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from messaging.models import Conversation, ConversationParticipant

    conv_ids = ConversationParticipant.objects.filter(
        user=user, left_at__isnull=True
    ).values_list("conversation_id", flat=True)
    qs = (
        Conversation.objects.filter(pk__in=conv_ids)
        .order_by("-updated_at")[:50]
    )
    data = []
    for c in qs:
        last = c.messages.exclude(deleted_at__isnull=False).order_by("-created_at").first()
        data.append(
            {
                "id": str(c.public_id),
                "kind": c.kind,
                "title": c.title,
                "last_message": last.preview if last else None,
                "last_message_at": last.created_at if last else None,
            }
        )
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET", "POST"])
@csrf_exempt
def api_conversation_messages(request, public_id):
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    import uuid as uuid_mod

    from messaging.models import Conversation, ConversationParticipant
    from messaging.services import send_message

    try:
        conv_uuid = uuid_mod.UUID(str(public_id))
    except (ValueError, AttributeError):
        return _error("Invalid conversation id.", 404)
    conversation = get_object_or_404(Conversation, public_id=conv_uuid)
    is_member = conversation.participants.filter(
        user=user, left_at__isnull=True
    ).exists()
    if not (is_member or user.is_staff):
        return _error("Not a participant of this conversation.", 403)

    if request.method == "GET":
        qs = (
            conversation.messages.exclude(deleted_at__isnull=False)
            .exclude(expires_at__lt=timezone.now())
            .select_related("sender")
            .order_by("-created_at")[:50]
        )
        data = [
            {
                "id": str(m.public_id),
                "sender": m.sender.username,
                "kind": m.kind,
                "body": m.body,
                "edited": m.edited_at is not None,
                "created_at": m.created_at,
            }
            for m in reversed(list(qs))
        ]
        return _json({"results": data, "count": len(data)})

    try:
        import ujson

        payload = ujson.loads(request.body)
    except (ValueError, TypeError):
        return _error("Invalid JSON body.")
    body = (payload.get("body") or "").strip()
    if not body:
        return _error("body is required.")
    try:
        message = send_message(user, conversation, body=body[:5000])
    except PermissionError as exc:
        return _error(str(exc), 403)
    return _json(
        {
            "id": str(message.public_id),
            "sender": message.sender.username,
            "body": message.body,
            "created_at": message.created_at,
            "created": True,
        },
        status=201,
    )


# ---------------------------------------------------------------------------
# View aliases
# ---------------------------------------------------------------------------

apikey_list = ApiKeyListView.as_view()
apikey_create = ApiKeyCreateView.as_view()
webhookendpoint_list = WebhookEndpointListView.as_view()
webhookendpoint_update = WebhookEndpointUpdateView.as_view()
webhookendpoint_delete = WebhookEndpointDeleteView.as_view()


@login_required
@require_POST
def apikey_revoke(request, public_id):
    api_key = get_object_or_404(
        ApiKey, public_id=public_id, owner=request.user
    )
    if api_key.is_active:
        api_key.is_active = False
        api_key.save(update_fields=["is_active", "updated_at"])
        messages.success(request, "API key revoked.")
    else:
        messages.info(request, "This API key is already revoked.")
    return redirect("api:apikey_list")


# ---------------------------------------------------------------------------
# v1 authenticated — Phase 4 mobile coverage
# ---------------------------------------------------------------------------

@require_http_methods(["GET"])
def api_workouts(request):
    """List the authenticated user's workout sessions."""
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from training.models import WorkoutSession

    qs = (
        WorkoutSession.objects.filter(profile__user=user)
        .select_related("profile", "planned_session")
        .order_by("-started_at")[:100]
    )
    data = [
        {
            "id": s.pk,
            "title": s.title,
            "started_at": s.started_at,
            "ended_at": s.ended_at,
            "is_finished": s.is_finished,
            "planned_session_id": s.planned_session_id,
        }
        for s in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET"])
def api_challenges(request):
    """List the authenticated user's challenge participations."""
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from challenges.models import ChallengeParticipation

    qs = (
        ChallengeParticipation.objects.filter(user=user)
        .select_related("challenge")
        .order_by("-created_at")[:100]
    )
    data = [
        {
            "id": p.pk,
            "challenge_id": p.challenge_id,
            "challenge_title": p.challenge.title,
            "status": p.status,
            "progress_value": str(p.progress_value) if p.progress_value is not None else None,
            "progress_unit": p.progress_unit,
            "joined_on": p.joined_on,
        }
        for p in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET"])
def api_payments(request):
    """List payments where the user is payer or payee."""
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from django.db.models import Q
    from payments.models import Payment

    qs = (
        Payment.objects.filter(Q(payer=user) | Q(payee=user))
        .order_by("-created_at")[:100]
    )
    data = [
        {
            "id": str(p.public_id),
            "purpose": p.purpose,
            "status": p.status,
            "amount": str(p.amount),
            "currency_code": p.currency_code,
            "description": p.description,
            "role": "payer" if p.payer_id == user.pk else "payee",
            "paid_at": p.paid_at,
            "created_at": p.created_at,
        }
        for p in qs
    ]
    return _json({"results": data, "count": len(data)})


@require_http_methods(["GET"])
def api_health_shares(request):
    """List health data shares the user granted or received (own data only)."""
    user, api_key, err = _resolve_api_user(request)
    if err:
        return err
    from django.db.models import Q
    from health.models import HealthDataShare

    qs = (
        HealthDataShare.objects.filter(
            Q(medical_profile__profile__user=user)
            | Q(recipient=user)
        )
        .select_related("medical_profile__profile__user", "recipient")
        .order_by("-created_at")[:100]
    )
    data = [
        {
            "id": s.pk,
            "direction": "granted" if s.medical_profile.profile.user_id == user.pk else "received",
            "owner": s.medical_profile.profile.user.username,
            "recipient": s.recipient.username,
            "purpose": s.purpose,
            "is_active": s.is_active,
            "granted_on": s.granted_on,
            "expires_on": s.expires_on,
            "revoked_on": s.revoked_on,
            "emergency_access": s.emergency_access,
        }
        for s in qs
    ]
    return _json({"results": data, "count": len(data)})
