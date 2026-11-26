"""Core template tags: shared filters, navigation, SEO helpers and inline SVG charts.

Single <app>_tags.py module per the naming conventions; consolidates the
former sc_tags, nav_tags, seo_tags and viz_tags libraries.
"""
import json
import math

from django import template
from django.template.base import Variable, VariableDoesNotExist
from django.template.defaultfilters import date as date_filter
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.timesince import timesince
from nameparser import HumanName

from core import nav

register = template.Library()


# ── sc_tags.py ──


@register.simple_tag(takes_context=True)
def page_url(context, page):
    """Current query string with ``page`` replaced — preserves filters across pagination."""
    request = context.get("request")
    if request is None:
        return f"?page={page}"
    params = request.GET.copy()
    params["page"] = page
    return "?" + params.urlencode()


def _filtered_params(context):
    request = context.get("request")
    if request is None:
        from django.http import QueryDict

        return QueryDict(mutable=True)
    params = request.GET.copy()
    params.pop("page", None)
    return params


@register.simple_tag(takes_context=True)
def querystring(context, **kwargs):
    """Current GET querystring with params replaced; ``None``/``""`` removes a param.

    Resets ``page`` to 1 implicitly by removing it — filter changes should
    always return to the first page.
    """
    params = _filtered_params(context)
    for key, value in kwargs.items():
        if value is None or value == "":
            params.pop(key, None)
        else:
            params[key] = value
    qs = params.urlencode()
    return f"?{qs}" if qs else "?"


@register.simple_tag(takes_context=True)
def querystring_param(context, name, value):
    """Like ``querystring`` but the parameter name is itself a variable.

    Used by _status_tabs where the GET param name is passed in as ``param``.
    ``value`` of None/"" removes the param.
    """
    params = _filtered_params(context)
    if value is None or value == "":
        params.pop(name, None)
    else:
        params[name] = value
    qs = params.urlencode()
    return f"?{qs}" if qs else "?"


@register.filter
def get_item(mapping, key):
    """Dict lookup: {{ mydict|get_item:some_key }}."""
    if isinstance(mapping, dict):
        return mapping.get(key)
    return None


@register.filter
def is_recent(value, days=7):
    """True when a datetime is within the last ``days`` days (for 'New' badges)."""
    from django.utils import timezone

    if not value:
        return False
    try:
        days = int(days)
    except (TypeError, ValueError):
        days = 7
    return value >= timezone.now() - timezone.timedelta(days=days)


@register.filter
def display_name(obj):
    """Return a person's display name: full name, falling back to username."""
    if obj is None:
        return ""
    get_full_name = getattr(obj, "get_full_name", None)
    if callable(get_full_name):
        name = get_full_name()
        if name:
            return name
    return getattr(obj, "username", "") or str(obj)


@register.filter
def time_ago(value):
    """``{{ x|time_ago }}`` → '3 days ago' — timesince with the suffix baked in."""
    if value is None:
        return ""
    return f"{timesince(value)} ago"


@register.filter
def sc_date(value):
    """Date-only format used across the site: 'j M Y'."""
    return date_filter(value, "j M Y")


@register.filter
def sc_datetime(value):
    """Date + time format used across the site: 'j M Y, H:i'."""
    return date_filter(value, "j M Y, H:i")


@register.filter
def sanitize_rich(value):
    """Sanitized rich HTML (article allowlist) safe for ``|safe`` rendering."""
    from core.sanitize import sanitize_html

    if not value:
        return ""
    return mark_safe(sanitize_html(value, rich=True))


@register.filter
def clean_display_name(value):
    """Normalize a person's name to 'First Last' via nameparser."""
    if not value:
        return value
    try:
        name = HumanName(str(value))
        rendered = f"{name.first} {name.last}".strip()
        return rendered or str(value)
    except Exception:
        return str(value)


def _format_seconds(total_seconds):
    total_seconds = int(total_seconds)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


@register.filter
def format_metric(metric):
    """Format a metric entry ({label, value, unit, sub?}) for display."""
    if not isinstance(metric, dict):
        return ""
    value = metric.get("value")
    unit = metric.get("unit", "")
    label = metric.get("label", "")
    sub = metric.get("sub", "")

    if unit == "seconds" and isinstance(value, (int, float)):
        rendered = _format_seconds(value)
    elif unit == "kilometers" and isinstance(value, (int, float)):
        rendered = f"{value:g} km"
    elif value is None:
        rendered = ""
    else:
        rendered = f"{value} {unit}".strip()

    if sub:
        rendered = f"{rendered} · {sub}" if rendered else sub
    return f"{label}: {rendered}" if label and rendered else rendered or label


@register.filter
def metric_value(metric):
    """Return just the rendered value portion of a metric entry."""
    if not isinstance(metric, dict):
        return ""
    value = metric.get("value")
    unit = metric.get("unit", "")
    if unit == "seconds" and isinstance(value, (int, float)):
        return _format_seconds(value)
    if unit == "kilometers" and isinstance(value, (int, float)):
        return f"{value:g} km"
    if value is None:
        return ""
    return f"{value} {unit}".strip()


@register.filter
def thumbnail_url(asset):
    """MediaAsset thumbnail rendition URL, falling back to the original file."""
    if asset is None:
        return ""
    try:
        from media.services import get_thumbnail_url

        return get_thumbnail_url(asset)
    except Exception:
        file = getattr(asset, "file", None)
        return getattr(file, "url", "") or ""

# ── nav_tags.py ──


def _resolve_args(context, spec):
    if not spec:
        return []
    try:
        value = Variable(spec).resolve(context)
    except VariableDoesNotExist:
        return []
    return [value]


def _href(context, link_id):
    spec = nav.LINKS[link_id]
    try:
        return reverse(spec["url"], args=_resolve_args(context, spec.get("args")))
    except Exception:
        return "#"


def _badge_count(context, link_id):
    key = nav.LINKS[link_id].get("badge")
    if not key:
        return 0
    try:
        return Variable(key).resolve(context) or 0
    except VariableDoesNotExist:
        return 0


def _is_active(link_id, context):
    spec = nav.LINKS[link_id]
    try:
        request = Variable("request").resolve(context)
    except VariableDoesNotExist:
        return False
    path = getattr(request, "path", "") or ""

    if spec.get("match_url"):
        match = getattr(request, "resolver_match", None)
        if match and match.url_name == spec["match_url"]:
            return True
    if "exact" in spec and path == spec["exact"]:
        return True
    if "match_exact" in spec and path == spec["match_exact"]:
        return True
    match_all = spec.get("match_all") or ([spec["match"]] if spec.get("match") else [])
    if match_all and not all(m in path for m in match_all):
        return False
    match_not = spec.get("match_not") or []
    if isinstance(match_not, str):
        match_not = [match_not]
    if any(m in path for m in match_not):
        return False
    return bool(match_all)


def _label(link_id, surface):
    spec = nav.LINKS[link_id]
    return spec.get(f"{surface}_label") or spec["label"]


LIVE_BADGE_KEYS = {
    "unread_notification_count": "unread_notifications",
    "pending_message_request_count": "pending_message_requests",
    "pending_connection_request_count": "pending_connection_requests",
}


def _item(context, link_id, surface, show_badge=False):
    spec = nav.LINKS[link_id]
    item = {
        "id": link_id,
        "href": _href(context, link_id),
        "label": _label(link_id, surface),
        "icon": nav.LINKS[link_id].get("icon", ""),
        "active": _is_active(link_id, context),
    }
    if show_badge:
        key = spec.get("badge")
        item["badge"] = _badge_count(context, link_id)
        live_key = LIVE_BADGE_KEYS.get(key)
        if live_key:
            item["live_badge"] = live_key
    return item


def _normalize(spec, surface):
    """Return (link_id, label_override)."""
    if isinstance(spec, str):
        return spec, None
    if isinstance(spec, (list, tuple)):
        return spec[0], spec[1]
    return spec["link"], spec.get("label")


def _user_role_allows(roles, context):
    """Role check resolved against the template context user."""
    try:
        user = Variable("user").resolve(context)
    except VariableDoesNotExist:
        return False
    return nav.role_allows(user, roles)


def _spec_role_allows(spec, context):
    """Role check for a group dict or a link spec (str/tuple/dict)."""
    if isinstance(spec, dict) and "links" in spec:
        return _user_role_allows(spec.get("roles"), context)
    link_id, _ = _normalize(spec, "")
    return _user_role_allows(nav.LINKS.get(link_id, {}).get("roles"), context)


def _resolve_item(context, spec, surface, show_badge=False):
    link_id, label_override = _normalize(spec, surface)
    item = _item(context, link_id, surface, show_badge=show_badge)
    if label_override:
        item["label"] = label_override
    return item


@register.simple_tag(takes_context=True)
def nav_top_links(context):
    """Always-visible navbar links (guest + auth variants handled by caller)."""
    return [_item(context, lid, "navbar") for lid in nav.NAVBAR_TOP if _spec_role_allows(lid, context)]


@register.simple_tag(takes_context=True)
def nav_auth_top_links(context):
    return [_item(context, lid, "navbar") for lid in nav.NAVBAR_AUTH_TOP if _spec_role_allows(lid, context)]


@register.simple_tag(takes_context=True)
def nav_guest_links(context):
    return [_item(context, lid, "navbar") for lid in nav.NAVBAR_GUEST if _spec_role_allows(lid, context)]


@register.simple_tag(takes_context=True)
def nav_user_menu(context):
    """User-account dropdown entries; 'divider' specs become separators.
    Role-restricted links are removed along with orphaned dividers."""
    visible = [
        spec for spec in nav.USER_MENU
        if spec == "divider" or _spec_role_allows(spec, context)
    ]
    entries = []
    prev_divider = True
    for spec in visible:
        if spec == "divider":
            if not prev_divider:
                entries.append({"divider": True})
            prev_divider = True
        else:
            entries.append(_resolve_item(context, spec, "navbar"))
            prev_divider = False
    while entries and entries[-1].get("divider"):
        entries.pop()
    return entries


@register.simple_tag(takes_context=True)
def nav_sidebar_groups(context):
    """Dashboard sidebar groups with active state, badges and '+' actions."""
    groups = []
    authenticated = bool(getattr(context.get("user"), "is_authenticated", False))
    for group in nav.SIDEBAR_GROUPS:
        if not _spec_role_allows(group, context):
            continue
        link_specs = list(group.get("links", []))
        if group.get("auth_only") and not authenticated:
            link_specs = []
        items = [
            _resolve_item(context, spec, "sidebar", show_badge=True)
            for spec in link_specs
            if _spec_role_allows(spec, context)
        ]
        for spec in group.get("public_links", []):
            if _spec_role_allows(spec, context):
                items.append(_resolve_item(context, spec, "sidebar", show_badge=True))
        if not items:
            continue
        groups.append({
            "label": group["label"],
            "items": items,
            "collapsible": group.get("collapsible", True),
        })
    return groups


@register.simple_tag(takes_context=True)
def nav_quick_actions(context):
    """Role-filtered create actions for the command palette and the
    mobile '+' sheet. Authenticated users only."""
    if not getattr(context.get("user"), "is_authenticated", False):
        return []
    actions = []
    for spec in nav.QUICK_ACTIONS:
        if not _spec_role_allows(spec, context):
            continue
        link_id, _ = _normalize(spec, "")
        item = _item(context, link_id, "navbar")
        item["keywords"] = nav.LINKS[link_id].get("keywords", "")
        actions.append(item)
    return actions


@register.simple_tag(takes_context=True)
def nav_bottom_nav(context):
    """Mobile bottom-bar links: Home, Feed, Events (the '+' sheet and
    'More' button are rendered by the template, not links)."""
    return [_item(context, lid, "navbar") for lid in ("home", "feed", "events")]



# ── seo_tags.py ──


@register.simple_tag
def json_ld(value):
    serialized = json.dumps(value, ensure_ascii=False, default=str)
    serialized = (
        serialized.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    return mark_safe(serialized)

# ── viz_tags.py ──


def _clean_values(values):
    return [float(v) for v in (values or []) if v is not None]


@register.simple_tag
def render_sparkline(values, width=120, height=32, color="#0a84ff"):
    """Inline SVG sparkline from a list of numbers (oldest → newest)."""
    vals = _clean_values(values)
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    step = width / (len(vals) - 1)

    def _y(v):
        return height - ((v - lo) / span) * (height - 4) - 2

    points = " ".join(f"{i * step:.1f},{_y(v):.1f}" for i, v in enumerate(vals))
    last_x = width
    last_y = _y(vals[-1])
    svg = (
        f'<svg class="sc-sparkline" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-hidden="true">'
        f'<polyline points="{points}" fill="none" stroke="{color}" '
        f'stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>'
        f'<circle cx="{last_x}" cy="{last_y:.1f}" r="2.5" fill="{color}"/>'
        "</svg>"
    )
    return mark_safe(svg)


@register.simple_tag
def render_gauge(percent, size=64, stroke=8, color=None):
    """SVG ring gauge. ``percent`` is 0–100; color follows thresholds."""
    try:
        pct = max(0.0, min(100.0, float(percent)))
    except (TypeError, ValueError):
        return ""
    if color is None:
        color = "#28a745" if pct >= 70 else "#ffc107" if pct >= 40 else "#0a84ff"
    radius = (size - stroke) / 2
    circumference = 2 * math.pi * radius
    offset = circumference * (1 - pct / 100)
    center = size / 2
    svg = (
        f'<svg class="sc-gauge" viewBox="0 0 {size} {size}" '
        f'width="{size}" height="{size}" role="img" '
        f'aria-label="{pct:.0f}%">'
        f'<circle class="sc-gauge__track" cx="{center}" cy="{center}" '
        f'r="{radius}" fill="none" stroke-width="{stroke}"/>'
        f'<circle class="sc-gauge__fill" cx="{center}" cy="{center}" '
        f'r="{radius}" fill="none" stroke="{color}" stroke-width="{stroke}" '
        f'stroke-linecap="round" stroke-dasharray="{circumference:.1f}" '
        f'stroke-dashoffset="{offset:.1f}" '
        f'transform="rotate(-90 {center} {center})"/>'
        f'<text class="sc-gauge__value" x="{center}" y="{center}" '
        f'text-anchor="middle" dominant-baseline="central">{pct:.0f}%</text>'
        "</svg>"
    )
    return mark_safe(svg)
