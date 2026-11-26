"""Read-only naming-convention audit against 'Naming conventions.txt'.

Run:  python audit_naming.py
Requires DJANGO_SETTINGS_MODULE=config.settings.test (or local).
"""
import os
import re
import sys
from collections import defaultdict

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
django.setup()

from django.apps import apps
from django.db import models

ROOT = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(ROOT, "templates")

issues = defaultdict(list)


def flag(category, where, detail):
    issues[category].append(f"{where}: {detail}")


# ── 1. Collect all models ──────────────────────────────────────────────
all_models = []
for model in apps.get_models():
    all_models.append(model)

model_names = defaultdict(list)
for m in all_models:
    model_names[m._meta.label_lower].append(m)

# Duplicate model names across apps (same class name in different apps is OK
# only if stems differ; flag exact same model_name in same app impossible).
by_stem = defaultdict(list)
for m in all_models:
    by_stem[(m._meta.app_label, m._meta.model_name)].append(m)

# ── 2. related_name / related_query_name audit ─────────────────────────
related_names = defaultdict(list)  # key: (target_model_label, accessor)
for m in all_models:
    for field in list(m._meta.local_fields) + list(m._meta.local_many_to_many):
        if field.is_relation and field.related_model is not None:
            rf = field.remote_field
            if rf is None or getattr(rf, "related_name", None) == "+":
                continue
            rn = rf.get_accessor_name() or getattr(rf, "related_name", None) or ""
            key = (field.related_model._meta.label_lower, rn)
            related_names[key].append(
                f"{m._meta.label}.{field.name} -> {field.related_model._meta.label}"
            )

for (target, rn), users in sorted(related_names.items()):
    if len(users) > 1:
        flag("related_name_clash", f"{target}.{rn}", f"{len(users)} FKs share this accessor: " + "; ".join(users[:4]))
    if not re.fullmatch(r"[a-z][a-z0-9_]*", rn):
        flag("related_name_format", f"{target}.{rn}", "non snake_case")
    if rn.endswith("_set") or rn.endswith("_list"):
        flag("related_name_style", f"{target}.{rn}", "Django default-ish suffix; prefer plural noun")

# ── 3. Choice values vs Section 6 vocabulary ───────────────────────────
SECTION6 = {
    "visibility": {"public", "connections", "circle", "private"},
    "status": {"draft", "scheduled", "published", "archived", "removed",
               "pending", "active", "left", "removed", "banned",
               "upcoming", "completed", "cancelled", "disqualified",
               "confirmed", "no_show", "paid", "failed", "refunded",
               "partially_refunded", "filled", "expired",
               "submitted", "in_review", "interview", "offered", "hired",
               "rejected", "withdrawn", "trial_invited",
               "going", "interested", "waitlisted", "attended",
               "live", "ended", "open", "actioned", "dismissed", "appealed",
               "approved", "in_review", "paused", "ended",
               "queued", "running", "succeeded", "failed", "disconnected",
               "expired", "error", "connected",
               "uploaded", "processing", "ready",
               "in_app", "email", "push",
               "male", "female", "prefer_not_to_say",
               },
}
CHOICE_FIELD_NAMES = {"status", "visibility", "post_type", "reaction_type",
                      "join_policy", "community_type", "organization_type",
                      "event_type", "challenge_type", "session_mode",
                      "listing_type", "post_kind", "stream_type", "provider",
                      "platform", "category", "cadence", "kind", "channel",
                      "unit", "gender", "role", "signup_role"}

for m in all_models:
    for field in m._meta.get_fields():
        if not (field.is_relation is False and hasattr(field, "choices") and field.choices):
            continue
        values = {c[0] for c in field.choices}
        fname = field.name
        # Only flag fields whose name matches known vocab fields OR whose
        # values look like status enums on models that should conform.
        if fname in CHOICE_FIELD_NAMES or fname.endswith("_type") or fname.endswith("_status"):
            for v in values:
                if not isinstance(v, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", v):
                    flag("choice_value_format", f"{m._meta.label}.{fname}", f"value {v!r} not lowercase snake")

# Reserved vocabulary used as model names or field names (exact match only)
BANNED = {
    "group": "use community/team", "club": "use organization/team",
    "squad": "use team", "forum": "use community", "provider": "use professional",
    "expert": "use professional", "trainer": "use coach", "appointment": "use booking",
    "vacancy": "use listing", "flag": "use report", "complaint": "use report",
    "milestone": "use achievement", "trophy": "use badge/award", "medal": "use badge",
    "alert": "use notification (JobAlert exception)", "ping": "use notification",
    "like": "use reaction", "friend": "use connection",
}
for m in all_models:
    low = m.__name__.lower()
    for banned, hint in BANNED.items():
        if low == banned or low.endswith(banned):
            flag("reserved_vocab_model", m._meta.label, f"'{banned}' — {hint}")
    for field in m._meta.get_fields():
        if field.name in BANNED:
            flag("reserved_vocab_field", f"{m._meta.label}.{field.name}", BANNED[field.name])

# ── 4. Field naming basics ─────────────────────────────────────────────
for m in all_models:
    for field in m._meta.local_fields:
        name = field.name
        if name != name.lower():
            flag("field_case", f"{m._meta.label}.{name}", "field name not lowercase")
        if "_" in name and name.endswith("_"):
            flag("field_trailing_underscore", f"{m._meta.label}.{name}", "")
        # boolean-ish fields should start is_/has_/allow_
        if isinstance(field, models.BooleanField) and not re.match(r"^(is_|has_|allow_|can_|show_|use_|auto_|paid|verified)", name):
            flag("boolean_naming", f"{m._meta.label}.{name}", "BooleanField not is_/has_/allow_ prefixed")

# ── 5. File layout ─────────────────────────────────────────────────────
APP_DIRS = [d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d)) and not d.startswith((".", "_", "__"))]
for app in sorted(APP_DIRS):
    adir = os.path.join(ROOT, app)
    if not os.path.exists(os.path.join(adir, "apps.py")):
        continue  # not a django app folder (config, static, templates...)
    # templatetags naming
    tt = os.path.join(adir, "templatetags")
    if os.path.isdir(tt):
        for f in os.listdir(tt):
            if f.endswith(".py") and f != "__init__.py":
                expected = f"{app}_tags.py"
                if f != expected:
                    flag("templatetag_name", f"{app}/templatetags/{f}", f"expected {expected}")
    # stray tests.py
    if os.path.exists(os.path.join(adir, "tests.py")):
        flag("tests_layout", app, "tests.py file; convention is tests/ package")
    # models.py vs models/ package — both allowed; flag apps with >6 models still on models.py
    mp = os.path.join(adir, "models.py")
    mpkg = os.path.join(adir, "models")
    app_models = [m for m in all_models if m._meta.app_label == app]
    if os.path.exists(mp) and len(app_models) > 6:
        flag("models_layout", app, f"{len(app_models)} models in models.py; >~6 suggests models/ package")
    # missing README.md
    if not os.path.exists(os.path.join(adir, "README.md")):
        flag("missing_readme", app, "no README.md")

# ── 6. URL names vs stems ──────────────────────────────────────────────
from django.urls import get_resolver

resolver = get_resolver()
url_names = defaultdict(list)

def walk(patterns, namespace=""):
    for p in patterns:
        if hasattr(p, "url_patterns"):
            walk(p.url_patterns, namespace + (p.namespace or "") + ":")
        else:
            name = p.name
            if name:
                url_names[name].append(namespace)

walk(resolver.url_patterns)

for name, ns in sorted(url_names.items()):
    for namespace in ns:
        app = namespace.rstrip(":").split(":")[0]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            flag("url_name_format", f"{namespace}{name}", "not snake_case")
        # URL name should be <stem>_<verb> where verb in allowed list
        stem_part = name.rsplit("_", 1)[0] if "_" in name else name
        verb_part = name.rsplit("_", 1)[-1] if "_" in name else ""
        allowed = {"list", "detail", "create", "update", "delete", "join", "leave",
                   "approve", "reject", "publish", "archive", "cancel", "confirm",
                   "apply", "withdraw", "follow", "unfollow", "block", "unblock",
                   "react", "report", "rsvp", "export", "verify", "revoke",
                   "new", "edit", "form", "search", "dashboard", "settings",
                   "embed", "calendar", "webhook", "itn", "login", "logout",
                   "signup", "home", "feed", "onboarding", "progress", "mine",
                   "discover", "nearby", "queue", "manage", "hub", "portal",
                   "directory", "usage", "reveal", "submit", "donate", "invite",
                   "respond", "mark", "complete", "start", "end", "live", "watch",
                   "chat", "request", "accept", "decline", "checkin", "check_in",
                   "sync", "connect", "disconnect", "link", "unlink", "share",
                   "copy", "move", "add", "remove", "toggle", "enable", "disable"}
        if verb_part and verb_part not in allowed and not verb_part.isdigit():
            # Not necessarily wrong — verbs list is not exhaustive — but flag for review
            flag("url_verb_review", f"{namespace}{name}", f"unlisted verb '{verb_part}'")

# ── 7. Settings/env prefix ─────────────────────────────────────────────
settings_file = os.path.join(ROOT, "config", "settings", "base.py")
with open(settings_file, encoding="utf-8") as fh:
    base_src = fh.read()
for match in re.finditer(r"^([A-Z][A-Z0-9_]+)\s*=", base_src, re.M):
    name = match.group(1)
    if name.startswith("SPORTCONNECT_"):
        continue
    django_names = {"DEBUG", "SECRET_KEY", "ALLOWED_HOSTS", "INSTALLED_APPS",
                    "MIDDLEWARE", "ROOT_URLCONF", "TEMPLATES", "WSGI_APPLICATION",
                    "ASGI_APPLICATION", "DATABASES", "AUTH_USER_MODEL", "LOGIN_URL",
                    "LOGIN_REDIRECT_URL", "LOGOUT_REDIRECT_URL", "LOGIN_EXEMPT_URLS",
                    "AUTH_PASSWORD_VALIDATORS", "LANGUAGE_CODE", "TIME_ZONE",
                    "USE_I18N", "USE_TZ", "STATIC_URL", "STATIC_ROOT", "STATICFILES_DIRS",
                    "MEDIA_URL", "MEDIA_ROOT", "PRIVATE_MEDIA_ROOT", "DEFAULT_AUTO_FIELD",
                    "EMAIL_BACKEND", "EMAIL_HOST", "EMAIL_PORT", "EMAIL_USE_TLS",
                    "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL",
                    "SERVER_EMAIL", "SESSION_ENGINE", "SESSION_COOKIE_AGE",
                    "CSRF_COOKIE_AGE", "DATA_UPLOAD_MAX_MEMORY_SIZE",
                    "FILE_UPLOAD_MAX_MEMORY_SIZE", "AUTHENTICATION_BACKENDS",
                    "PASSWORD_HASHERS", "LOGGING", "CACHES", "CELERY_BROKER_URL",
                    "CELERY_RESULT_BACKEND", "STRIPE_", "PAYFAST_"}
    if not any(name.startswith(d) for d in django_names):
        flag("settings_name", name, "custom setting not SPORTCONNECT_ prefixed")

# ── Report ─────────────────────────────────────────────────────────────
print("=" * 70)
for category in sorted(issues):
    items = issues[category]
    print(f"\n## {category} ({len(items)})")
    for item in items[:60]:
        print("  -", item)
    if len(items) > 60:
        print(f"  … and {len(items) - 60} more")
print("\n" + "=" * 70)
print(f"Total issues: {sum(len(v) for v in issues.values())}")
