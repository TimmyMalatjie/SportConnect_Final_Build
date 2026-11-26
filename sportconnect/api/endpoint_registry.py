"""Auto-generated registry of every URL endpoint in the project.

Walks the root URL resolver so the developer-facing directory can never
drift from urls.py. Auth requirements are advisory: class-based views are
detected via LoginRequiredMixin; function views and edge cases are covered
by the explicit PUBLIC_URL_NAMES / STAFF_URL_NAMES sets below.
"""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.cache import cache
from django.urls import get_resolver
from django.urls.resolvers import URLPattern, URLResolver

CACHE_KEY = "sc:api:endpoints:v2"

# Routes reachable without authentication (login, legal, public content).
PUBLIC_URL_NAMES = frozenset(
    {
        "core:home",
        "robots_txt",
        "sitemap",
        "core:ads_txt",
        "core:maintenance",
        "core:access_denied",
        "accounts:login",
        "accounts:logout",
        "accounts:register",
        "accounts:password_reset",
        "accounts:password_reset_done",
        "accounts:password_reset_confirm",
        "accounts:password_reset_complete",
        "privacy:legaldocument_detail",
        "moderation:guidelines",
        "moderation:safety_center",
        "releases:releasenote_list",
        "releases:releasenote_detail",
        "api:public_health",
        "api:public_events",
        "api:public_jobs",
        "api:public_articles",
        "wearables:wearable_webhook",
        "payments:payfast_itn",
        "profiles:profile_embed",
    }
)

# Routes restricted to staff/superusers.
STAFF_URL_NAMES = frozenset(
    {
        "verification:verification_queue",
        "verification:verification_review",
        "media:media_storage_dashboard",
    }
)

# v1 JSON endpoints that accept writes in addition to reads.
API_WRITE_URL_NAMES = frozenset(
    {
        "api:api_posts",
        "api:api_notifications_mark_read",
        "api:api_bookings",
        "api:api_event_rsvp",
        "api:api_conversation_messages",
    }
)


def _view_name(callback):
    view_class = getattr(callback, "view_class", None)
    if view_class is not None:
        return view_class.__name__
    return getattr(callback, "__name__", repr(callback))


def _auth_state(callback, url_name):
    """Return 'public', 'staff', 'login', or None (varies/unknown)."""
    view_class = getattr(callback, "view_class", None)
    if view_class is not None:
        try:
            if issubclass(view_class, LoginRequiredMixin):
                return "login"
        except TypeError:
            pass
    if url_name in STAFF_URL_NAMES:
        return "staff"
    if url_name in PUBLIC_URL_NAMES:
        return "public"
    return None


def _walk(patterns, namespace, route_prefix):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            ns = pattern.namespace or pattern.app_name or ""
            if isinstance(ns, (list, tuple)):
                ns = ns[0] if ns else ""
            child_ns = f"{namespace}:{ns}" if namespace and ns else (ns or namespace)
            yield from _walk(
                pattern.url_patterns,
                child_ns,
                route_prefix + str(pattern.pattern),
            )
        elif isinstance(pattern, URLPattern):
            route = route_prefix + str(pattern.pattern)
            name = pattern.name or ""
            full_name = f"{namespace}:{name}" if namespace and name else (name or namespace)
            callback = pattern.callback
            is_api = namespace == "api" and route.lstrip("/").startswith("api/v1/")
            yield {
                "route": route.lstrip("/"),
                "url_name": full_name,
                "view": _view_name(callback),
                "auth": _auth_state(callback, full_name),
                "is_api": is_api,
            }


def iter_url_patterns(resolver=None):
    """Yield a dict for every URLPattern under the root resolver."""
    if resolver is None:
        resolver = get_resolver()
    yield from _walk(resolver.url_patterns, "", "")


def _cache_get(key):
    try:
        return cache.get(key)
    except Exception:
        return None


def _cache_set(key, value, timeout=None):
    try:
        cache.set(key, value, timeout=timeout)
    except Exception:
        pass


def collect_endpoints():
    """Return all endpoints grouped for rendering. Cached per process."""
    cached = _cache_get(CACHE_KEY)
    if cached is not None:
        return cached

    site = []
    api_v1 = []
    webhooks = []

    for endpoint in iter_url_patterns():
        if endpoint["url_name"].startswith("admin:"):
            continue
        if endpoint["is_api"]:
            api_v1.append(endpoint)
        elif endpoint["url_name"] in (
            "wearables:wearable_webhook",
            "payments:payfast_itn",
        ):
            webhooks.append(endpoint)
        else:
            site.append(endpoint)

    def by_namespace(rows):
        groups = {}
        for row in rows:
            ns = row["url_name"].split(":", 1)[0] if ":" in row["url_name"] else "core"
            groups.setdefault(ns, []).append(row)
        return [
            {"namespace": ns, "endpoints": sorted(rows, key=lambda r: r["route"])}
            for ns, rows in sorted(groups.items())
        ]

    for row in api_v1:
        row["methods"] = "GET, POST" if row["url_name"] in API_WRITE_URL_NAMES else "GET"
    for row in webhooks:
        row["methods"] = "POST"
    for row in site:
        row["methods"] = "GET"

    payload = {
        "site": by_namespace(site),
        "api_v1": sorted(api_v1, key=lambda r: r["route"]),
        "webhooks": webhooks,
        "counts": {
            "site": len(site),
            "api_v1": len(api_v1),
            "webhooks": len(webhooks),
            "total": len(site) + len(api_v1) + len(webhooks),
        },
    }
    _cache_set(CACHE_KEY, payload, timeout=None)
    return payload


def invalidate_endpoint_cache():
    try:
        cache.delete(CACHE_KEY)
    except Exception:
        pass
