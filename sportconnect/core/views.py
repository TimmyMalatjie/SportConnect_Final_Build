import os
from datetime import datetime, time as dt_time, timedelta

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import (
    Http404,
    HttpResponse,
    HttpResponseServerError,
    JsonResponse,
)
from django.shortcuts import render
from django.template import loader
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from events.models import Event
from posts.models import Post


class HomeView(TemplateView):
    template_name = "index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["post_list"] = (
            Post.objects.published().visible_to(self.request.user)
            .select_related("author")[:10]
        )
        context["event_list"] = (
            Event.objects.published().visible_to(self.request.user)
            .select_related("organizer")[:5]
        )
        return context


home = HomeView.as_view()


class MyActivityView(LoginRequiredMixin, TemplateView):
    """Unified hub linking to everything the user owns or participates in."""

    template_name = "core/my_activity.html"

    def get_context_data(self, **kwargs):
        from api.models import ApiKey, WebhookEndpoint
        from bookings.models import (
            AvailabilityRule,
            Booking,
            Service,
            ServicePackage,
        )
        from challenges.models import Challenge, ChallengeParticipation
        from coaching.models import CoachingRelationship
        from communities.models import Community, CommunityMembership
        from education.models import (
            Article,
            Bookmark,
            Collection,
            LearningPath,
            Quiz,
        )
        from events.models import (
            Event,
            EventRegistration,
            ResultCertificate,
        )
        from health.models import HealthDataShare, MedicalProfile
        from jobs.models import JobAlert, JobApplication, JobListing
        from athletes.models import (
            BodyMeasurement,
            CompetitionEntry,
            Goal,
            PerformanceMetric,
            PersonalRecord,
            TrainingLoadSnapshot,
        )
        from discovery.models import SavedSearch
        from marketing.models import AdPlacement, Referral, RevenueShare
        from media.models import MediaAsset
        from messaging.models import ConversationParticipant
        from music.models import MusicAccountLink, MusicChallenge, MusicPlaylist
        from organizations.models import Organization, OrganizationMembership
        from payments.models import Invoice, Payment, Refund, Subscription
        from privacy.models import DataDeletionRequest, DataExportRequest
        from recruitment.models import RecruitmentApplication, RecruitmentPost
        from shop.models import Order, Product
        from teams.models import Team, TeamMembership
        from training.models import TrainingPlan
        from videos.models import LiveStream, Reel, Video, VideoPlaylist
        from wearables.models import WearableConnection

        from urllib.parse import urlencode

        from django.urls import reverse

        context = super().get_context_data(**kwargs)
        user = self.request.user
        raw_sections = [
            {
                "label": "Posts",
                "url": "posts:post_list",
                "query": {"scope": "mine"},
                "count": Post.objects.filter(author=user).count(),
                "icon": "✍️",
            },
            {
                "label": "Videos",
                "url": "videos:video_list",
                "query": {"scope": "mine"},
                "count": Video.objects.filter(uploader=user).count(),
                "icon": "🎬",
            },
            {
                "label": "Reels",
                "url": "videos:reel_list",
                "count": Reel.objects.filter(uploader=user).count(),
                "icon": "🎞️",
            },
            {
                "label": "Livestreams",
                "url": "videos:livestream_list",
                "count": LiveStream.objects.filter(host=user).count(),
                "icon": "🔴",
            },
            {
                "label": "Video playlists",
                "url": "videos:playlist_list",
                "count": VideoPlaylist.objects.filter(owner=user).count(),
                "icon": "📺",
            },
            {
                "label": "Bookings",
                "url": "bookings:booking_list",
                "count": Booking.objects.for_participant(user).count(),
                "icon": "📅",
            },
            {
                "label": "Provider bookings",
                "url": "bookings:provider_bookings",
                "count": Booking.objects.for_provider(user).count(),
                "icon": "🩺",
            },
            {
                "label": "Services",
                "url": "bookings:service_list",
                "count": Service.objects.filter(owner=user).count(),
                "icon": "🧰",
            },
            {
                "label": "Service packages",
                "url": "bookings:servicepackage_list",
                "count": ServicePackage.objects.filter(
                    service__owner=user
                ).count(),
                "icon": "📦",
            },
            {
                "label": "Availability",
                "url": "bookings:availabilityrule_list",
                "count": AvailabilityRule.objects.filter(owner=user).count(),
                "icon": "🕒",
            },
            {
                "label": "Event registrations",
                "url": "events:my_registrations",
                "count": EventRegistration.objects.filter(user=user).count(),
                "icon": "🎫",
            },
            {
                "label": "Events organized",
                "url": "events:event_list",
                "query": {"scope": "organized"},
                "count": Event.objects.filter(organizer=user).count(),
                "icon": "🏁",
            },
            {
                "label": "Certificates",
                "url": "events:my_certificates",
                "count": ResultCertificate.objects.filter(user=user).count(),
                "icon": "🏅",
            },
            {
                "label": "Job applications",
                "url": "jobs:jobapplication_list",
                "count": JobApplication.objects.filter(applicant=user).count(),
                "icon": "💼",
            },
            {
                "label": "Job listings posted",
                "url": "jobs:joblisting_list",
                "count": JobListing.objects.filter(poster=user).count(),
                "icon": "📢",
            },
            {
                "label": "Job alerts",
                "url": "jobs:jobalert_list",
                "count": JobAlert.objects.filter(user=user).count(),
                "icon": "🔔",
            },
            {
                "label": "Recruitment applications",
                "url": "recruitment:recruitmentapplication_list",
                "count": RecruitmentApplication.objects.filter(
                    applicant=user
                ).count(),
                "icon": "🤝",
            },
            {
                "label": "Recruitment posts",
                "url": "recruitment:recruitmentpost_list",
                "count": RecruitmentPost.objects.filter(posted_by=user).count(),
                "icon": "📣",
            },
            {
                "label": "Orders",
                "url": "shop:order_list",
                "count": Order.objects.filter(buyer=user).count(),
                "icon": "🛒",
            },
            {
                "label": "Products listed",
                "url": "shop:product_list",
                "count": Product.objects.filter(seller=user).count(),
                "icon": "🏷️",
            },
            {
                "label": "Community memberships",
                "url": "communities:community_list",
                "count": CommunityMembership.objects.filter(
                    user=user, status=CommunityMembership.Status.ACTIVE
                ).count(),
                "icon": "👥",
            },
            {
                "label": "Communities owned",
                "url": "communities:community_list",
                "query": {"scope": "owned"},
                "count": Community.objects.filter(owner=user).count(),
                "icon": "🏘️",
            },
            {
                "label": "Team memberships",
                "url": "teams:team_list",
                "count": TeamMembership.objects.filter(user=user).count(),
                "icon": "🏟️",
            },
            {
                "label": "Teams managed",
                "url": "teams:team_list",
                "query": {"scope": "managed"},
                "count": Team.objects.filter(manager=user).count(),
                "icon": "📋",
            },
            {
                "label": "Challenge entries",
                "url": "challenges:challenge_list",
                "count": ChallengeParticipation.objects.filter(user=user).count(),
                "icon": "🏆",
            },
            {
                "label": "Challenges owned",
                "url": "challenges:challenge_list",
                "query": {"scope": "owned"},
                "count": Challenge.objects.filter(owner=user).count(),
                "icon": "🎯",
            },
            {
                "label": "Training plans",
                "url": "training:trainingplan_list",
                "count": TrainingPlan.objects.filter(
                    profile__user=user
                ).count(),
                "icon": "🏋️",
            },
            {
                "label": "Coached plans",
                "url": "training:trainingplan_list",
                "query": {"scope": "coached"},
                "count": TrainingPlan.objects.filter(coach=user).count(),
                "icon": "📘",
            },
            {
                "label": "Coaching clients",
                "url": "coaching:coachingrelationship_list",
                "query": {"scope": "clients"},
                "count": CoachingRelationship.objects.filter(
                    coach=user
                ).count(),
                "icon": "🤝",
            },
            {
                "label": "Coaching relationships",
                "url": "coaching:coachingrelationship_list",
                "query": {"scope": "as_client"},
                "count": CoachingRelationship.objects.filter(
                    client=user
                ).count(),
                "icon": "🤗",
            },
            {
                "label": "Organizations",
                "url": "organizations:organization_list",
                "query": {"scope": "owned"},
                "count": Organization.objects.filter(owner=user).count(),
                "icon": "🏢",
            },
            {
                "label": "Organization memberships",
                "url": "organizations:organization_list",
                "query": {"scope": "member"},
                "count": OrganizationMembership.objects.filter(
                    user=user
                ).count(),
                "icon": "🪪",
            },
            {
                "label": "Subscriptions",
                "url": "payments:subscription_list",
                "count": Subscription.objects.filter(subscriber=user).count(),
                "icon": "🔁",
            },
            {
                "label": "Payments",
                "url": "payments:payment_list",
                "count": Payment.objects.filter(payer=user).count(),
                "icon": "💳",
            },
            {
                "label": "Invoices",
                "url": "payments:invoice_list",
                "count": Invoice.objects.filter(billed_to=user).count(),
                "icon": "🧾",
            },
            {
                "label": "Revenue shares",
                "url": "marketing:revenue_share_mine",
                "count": RevenueShare.objects.filter(owner=user).count(),
                "icon": "💰",
            },
            {
                "label": "Referrals",
                "url": "marketing:referral_list",
                "count": Referral.objects.filter(referrer=user).count(),
                "icon": "🔗",
            },
            {
                "label": "Ad placements",
                "url": "marketing:adplacement_mine",
                "count": AdPlacement.objects.filter(submitted_by=user).count(),
                "icon": "📣",
            },
            {
                "label": "Articles",
                "url": "education:article_list",
                "count": Article.objects.filter(author=user).count(),
                "icon": "📰",
            },
            {
                "label": "Learning paths",
                "url": "education:learningpath_list",
                "count": LearningPath.objects.filter(owner=user).count(),
                "icon": "🧭",
            },
            {
                "label": "Quizzes",
                "url": "education:quiz_list",
                "count": Quiz.objects.filter(owner=user).count(),
                "icon": "❓",
            },
            {
                "label": "Collections",
                "url": "education:collection_list",
                "count": Collection.objects.filter(owner=user).count(),
                "icon": "🗂️",
            },
            {
                "label": "Bookmarks",
                "url": "education:bookmark_list",
                "count": Bookmark.objects.filter(user=user).count(),
                "icon": "🔖",
            },
            {
                "label": "Music playlists",
                "url": "music:musicplaylist_list",
                "count": MusicPlaylist.objects.filter(owner=user).count(),
                "icon": "🎵",
            },
            {
                "label": "Music accounts",
                "url": "music:musicaccountlink_list",
                "count": MusicAccountLink.objects.filter(user=user).count(),
                "icon": "🎧",
            },
            {
                "label": "Medical profile",
                "url": "health:medical_profile",
                "count": MedicalProfile.objects.filter(
                    profile__user=user
                ).count(),
                "icon": "🩺",
            },
            {
                "label": "Health shares granted",
                "url": "health:medical_profile",
                "count": HealthDataShare.objects.filter(
                    medical_profile__profile__user=user
                ).count(),
                "icon": "🔐",
            },
            {
                "label": "Wearable connections",
                "url": "wearables:wearableconnection_list",
                "count": WearableConnection.objects.filter(user=user).count(),
                "icon": "⌚",
            },
            {
                "label": "API keys",
                "url": "api:apikey_list",
                "count": ApiKey.objects.filter(owner=user).count(),
                "icon": "🔑",
            },
            {
                "label": "Webhook endpoints",
                "url": "api:webhookendpoint_list",
                "count": WebhookEndpoint.objects.filter(owner=user).count(),
                "icon": "🪝",
            },
            {
                "label": "Data export requests",
                "url": "privacy:dataexportrequest_list",
                "count": DataExportRequest.objects.filter(user=user).count(),
                "icon": "📤",
            },
            {
                "label": "Deletion requests",
                "url": "privacy:datadeletionrequest_list",
                "count": DataDeletionRequest.objects.filter(user=user).count(),
                "icon": "🗑️",
            },
            {
                "label": "Refunds",
                "url": "payments:refund_list",
                "count": Refund.objects.filter(requested_by=user).count(),
                "icon": "↩️",
            },
            {
                "label": "Media assets",
                "url": "media:mediaasset_list",
                "count": MediaAsset.objects.filter(owner=user).count(),
                "icon": "🖼️",
            },
            {
                "label": "Conversations",
                "url": "messaging:conversation_list",
                "count": ConversationParticipant.objects.filter(user=user).count(),
                "icon": "💬",
            },
            {
                "label": "Goals",
                "url": "athletes:goal_list",
                "count": Goal.objects.filter(profile__user=user).count(),
                "icon": "🎯",
            },
            {
                "label": "Personal records",
                "url": "athletes:personalrecord_list",
                "count": PersonalRecord.objects.filter(profile__user=user).count(),
                "icon": "🏅",
            },
            {
                "label": "Performance metrics",
                "url": "athletes:performancemetric_list",
                "count": PerformanceMetric.objects.filter(profile__user=user).count(),
                "icon": "📊",
            },
            {
                "label": "Competition entries",
                "url": "athletes:competitionentry_list",
                "count": CompetitionEntry.objects.filter(profile__user=user).count(),
                "icon": "🏁",
            },
            {
                "label": "Body measurements",
                "url": "athletes:bodymeasurement_list",
                "count": BodyMeasurement.objects.filter(profile__user=user).count(),
                "icon": "📏",
            },
            {
                "label": "Training load",
                "url": "athletes:trainingloadsnapshot_list",
                "count": TrainingLoadSnapshot.objects.filter(profile__user=user).count(),
                "icon": "📈",
            },
            {
                "label": "Saved searches",
                "url": "discovery:savedsearch_list",
                "count": SavedSearch.objects.filter(user=user).count(),
                "icon": "🔖",
            },
            {
                "label": "Music challenges",
                "url": "music:musicchallenge_list",
                "count": MusicChallenge.objects.filter(owner=user).count(),
                "icon": "🎶",
            },
        ]
        sections = []
        for section in raw_sections:
            try:
                href = reverse(section["url"])
            except Exception:
                continue
            query = section.get("query")
            if query:
                href = f"{href}?{urlencode(query)}"
            sections.append({
                "label": section["label"],
                "href": href,
                "count": section["count"],
                "icon": section["icon"],
            })
        context["sections"] = sections
        context["total_items"] = sum(s["count"] for s in sections)
        return context


my_activity = MyActivityView.as_view()


class DirectoryView(TemplateView):
    """"All pages" index — every nav link, grouped, role-filtered.

    Rendered from the same core.nav registry as the sidebar so nothing is
    ever unreachable from plain browsing (no command-palette knowledge
    required). Groups render fully expanded here.
    """

    template_name = "core/directory.html"


directory = DirectoryView.as_view()


# ── Unified calendar ──────────────────────────────────────────────────────────

CALENDAR_KIND_COLORS = {
    "organized": "#0a84ff",
    "competition": "#30d158",
    "registered": "#30d158",
    "event": "#0a84ff",
    "booking": "#ff9f0a",
    "booking_provider": "#ff9f0a",
    "availability_extra": "#64d2ff",
    "availability_blocked": "#8e8e93",
    "planned_session": "#64d2ff",
    "workout": "#30d158",
    "team_session": "#64d2ff",
    "fixture": "#ff375f",
    "post": "#bf5af2",
    "challenge": "#ff9f0a",
    "livestream": "#ff375f",
}

CALENDAR_CANCELLED_COLOR = "#8e8e93"


class CalendarView(LoginRequiredMixin, TemplateView):
    template_name = "calendar.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["event_type_choices"] = Event.EventType.choices
        from taxonomy.models import Interest

        context["interest_choices"] = Interest.objects.order_by(
            "category", "name"
        )
        context["ics_url"] = _calendar_ics_url(self.request.user)
        return context


def _calendar_ics_url(user):
    """Signed subscribe URL for external calendar apps (no login needed)."""
    from django.core import signing
    from django.urls import reverse

    token = signing.dumps({"u": user.pk}, salt="sc-calendar-ics")
    return f"{reverse('core:calendar_ics')}?token={token}"


calendar = CalendarView.as_view()


def _ics_escape(text):
    return (
        str(text or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _ics_datetime(value, all_day=False):
    if all_day or not hasattr(value, "hour"):
        return value.strftime("%Y%m%d")
    if timezone.is_naive(value):
        value = timezone.make_aware(value)
    return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


@require_GET
def calendar_ics(request):
    """Subscribed .ics feed of the user's calendar (signed token or session)."""
    from django.core import signing

    user = request.user if request.user.is_authenticated else None
    token = request.GET.get("token", "")
    if user is None or not user.is_authenticated:
        try:
            data = signing.loads(token, salt="sc-calendar-ics", max_age=60 * 60 * 24 * 365)
            from django.contrib.auth import get_user_model

            user = get_user_model().objects.filter(pk=data.get("u")).first()
        except signing.BadSignature:
            user = None
    if user is None:
        return HttpResponse("Invalid or missing calendar token.", status=403)

    from .selectors import list_calendar_items

    now = timezone.now()
    range_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    range_end = range_start + timedelta(days=365)
    items = list_calendar_items(user, range_start, range_end)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SportConnect//Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    for index, item in enumerate(items):
        start = item.get("start")
        if start is None:
            continue
        all_day = item.get("all_day", False)
        end = item.get("end") or start
        uid = f"{item.get('kind', 'item')}-{item.get('ref_id') or index}@sportconnect"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{timezone.now().strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART:{_ics_datetime(start, all_day)}",
            f"DTEND:{_ics_datetime(end, all_day)}",
            f"SUMMARY:{_ics_escape(item.get('title'))}",
        ]
        url = item.get("url")
        if url:
            lines.append(f"URL:{url}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")

    response = HttpResponse("\r\n".join(lines) + "\r\n", content_type="text/calendar")
    response["Content-Disposition"] = 'attachment; filename="sportconnect.ics"'
    return response


def _parse_calendar_bound(raw, end=False):
    """Parse a FullCalendar ISO ``start``/``end`` parameter to an aware datetime."""
    if not raw:
        return None
    value = parse_datetime(raw)
    if value is None:
        day = parse_date(raw)
        if day is None:
            return None
        value = datetime.combine(day, dt_time.max if end else dt_time.min)
    if timezone.is_naive(value):
        value = timezone.make_aware(value)
    return value


def _calendar_event_json(item):
    kind = item["kind"]
    start = item["start"]
    end = item["end"]
    cancelled = item.get("status") in {"cancelled", "withdrawn", "no_show"}
    color = CALENDAR_CANCELLED_COLOR if cancelled else CALENDAR_KIND_COLORS.get(
        kind, "#0a84ff"
    )
    event = {
        "id": f"{kind}:{item.get('ref_id', item['title'])}",
        "title": item["title"],
        "start": start.isoformat() if hasattr(start, "isoformat") else str(start),
        "allDay": item.get("all_day", False),
        "url": item.get("url") or None,
        "backgroundColor": color,
        "borderColor": color,
        "extendedProps": {"kind": kind, "status": item.get("status", "")},
    }
    if end is not None:
        event["end"] = end.isoformat() if hasattr(end, "isoformat") else str(end)
    return event


@require_GET
def calendar_feed(request):
    """JSON event feed for FullCalendar. ``scope=mine|discover``."""
    from .selectors import list_calendar_items, list_discover_events

    scope = request.GET.get("scope", "mine")
    range_start = _parse_calendar_bound(request.GET.get("start"))
    range_end = _parse_calendar_bound(request.GET.get("end"), end=True)
    if range_start is None or range_end is None:
        now = timezone.now()
        range_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        range_end = range_start + timedelta(days=42)

    filters = {
        "event_type": request.GET.get("event_type", ""),
        "interest": request.GET.get("interest", ""),
        "q": request.GET.get("q", ""),
    }

    if scope == "discover":
        events = list_discover_events(request.user, range_start, range_end, filters)
        items = [
            {
                "kind": "event",
                "title": event.title,
                "start": event.starts_at,
                "end": event.ends_at,
                "all_day": False,
                "url": _event_url(event),
                "status": event.status,
                "ref_id": event.pk,
            }
            for event in events
        ]
    elif scope == "mine":
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Authentication required."}, status=403)
        items = list_calendar_items(request.user, range_start, range_end)
    else:
        return JsonResponse({"error": "Unknown scope."}, status=400)

    return JsonResponse([_calendar_event_json(item) for item in items], safe=False)


def _event_url(event):
    from django.urls import reverse

    return reverse("events:event_detail", kwargs={"slug": event.slug})


@login_required
@require_GET
def live_counts(request):
    """JSON badge counts polled by static/core/js/live_counts.js."""
    from connections.models import ConnectionRequest
    from messaging.models import MessageRequest
    from notifications.models import Notification

    return JsonResponse(
        {
            "unread_notifications": Notification.objects.filter(
                recipient=request.user, is_read=False
            ).count(),
            "pending_message_requests": MessageRequest.objects.filter(
                recipient=request.user, status=MessageRequest.Status.PENDING
            ).count(),
            "pending_connection_requests": ConnectionRequest.objects.filter(
                recipient=request.user, status=ConnectionRequest.Status.PENDING
            ).count(),
        }
    )


@login_required
@require_GET
def live_stats(request):
    """JSON stats polled by static/core/js/live_stats.js.

    ``?challenge=<slug>`` adds the viewer's rank/progress for that challenge.
    """
    stats = {}

    challenge_slug = request.GET.get("challenge", "").strip()
    if challenge_slug:
        from challenges.models import Challenge, ChallengeParticipation
        from challenges.services import challenge_standings

        challenge = Challenge.objects.filter(slug=challenge_slug).first()
        participation = (
            ChallengeParticipation.objects.filter(
                challenge=challenge, user=request.user
            ).first()
            if challenge
            else None
        )
        if participation is not None:
            standings = list(
                challenge_standings(challenge).values_list("pk", flat=True)
            )
            rank = (
                standings.index(participation.pk) + 1
                if participation.pk in standings
                else None
            )
            stats["challenge_rank"] = f"#{rank}" if rank else "—"
            unit = participation.progress_unit or challenge.goal_unit or ""
            stats["challenge_progress"] = (
                f"{participation.progress_value or 0} {unit}".strip()
            )

    from notifications.models import Notification

    stats["unread_notifications"] = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()

    return JsonResponse({"stats": stats})


def ads_txt(request):
    """Serve /ads.txt for authorized ad sellers (e.g. Google AdSense)."""
    client = os.environ.get("SPORTCONNECT_ADSENSE_CLIENT", "")
    if not client.startswith("ca-pub-"):
        raise Http404
    publisher_id = client.removeprefix("ca-pub-")
    body = f"google.com, pub-{publisher_id}, DIRECT, f08c47fec0942fa0\n"
    return HttpResponse(body, content_type="text/plain")


def maintenance(request):
    """Standalone maintenance page (also rendered by MaintenanceModeMiddleware)."""
    return render(request, "maintenance.html", status=503)


def access_denied(request):
    """Dedicated access-denied page."""
    return render(request, "403.html", status=403)


@require_GET
def palette_search(request):
    """JSON endpoint for the command palette.

    Public users get navigation results only; authenticated users also get
    matching posts, events and profiles.
    """
    from django.db.models import Q
    from django.urls import reverse

    from . import nav

    q = request.GET.get("q", "").strip()
    results = []
    if q:
        needle = q.lower()
        for link_id, spec in nav.LINKS.items():
            if not nav.role_allows(request.user, spec.get("roles")):
                continue
            label = spec.get("label", "")
            haystack = (
                f"{label} {link_id.replace('_', ' ')} "
                f"{spec.get('keywords', '')}"
            ).lower()
            if needle in haystack:
                try:
                    url = reverse(spec["url"])
                except Exception:
                    continue
                results.append({"type": "page", "label": label, "url": url})
        if request.user.is_authenticated:
            from core.search import text_search
            from posts.models import Post
            from events.models import Event
            from profiles.models import Profile

            for post in (
                text_search(
                    Post.objects.published().visible_to(request.user),
                    q, "body",
                )[:5]
            ):
                results.append(
                    {
                        "type": "post",
                        "label": post.body[:80],
                        "url": post.get_absolute_url(),
                    }
                )
            for event in (
                text_search(
                    Event.objects.visible_to(request.user),
                    q, "title", "description",
                )[:5]
            ):
                results.append(
                    {
                        "type": "event",
                        "label": event.title,
                        "url": event.get_absolute_url(),
                    }
                )
            for profile in (
                Profile.objects.filter(
                    Q(user__first_name__icontains=q)
                    | Q(user__last_name__icontains=q)
                    | Q(user__username__icontains=q)
                ).select_related("user")[:5]
            ):
                results.append(
                    {
                        "type": "profile",
                        "label": profile.user.display_name,
                        "url": profile.get_absolute_url(),
                    }
                )
    return JsonResponse({"results": results[:25]})


# ── Error handlers (wired via handler* in config/urls.py) ────────────────────


def bad_request(request, exception):
    """400 — SuspiciousOperation or otherwise malformed request."""
    return render(request, "400.html", status=400)


def permission_denied(request, exception):
    """403 — PermissionDenied raised anywhere in the app."""
    return render(request, "403.html", status=403)


def page_not_found(request, exception):
    """404 — unresolved URL or Http404 raised in a view."""
    return render(request, "404.html", status=404)


def server_error(request):
    """500 — unhandled exception. Rendered without request context so a broken
    DB or context processor can't take the error page down with it."""
    template = loader.get_template("500.html")
    return HttpResponseServerError(template.render())
