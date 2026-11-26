# Naming conventions audit

Audit of the codebase against `Naming conventions.txt` (companion to
`Connect.txt`). Run date: 2026-11-26. Method: Django app-registry
introspection (`audit_naming.py`, kept at repo root of `sportconnect/` for
re-runs) plus grep sweeps for templates, URLs, settings and env vars.

## Fixed in this pass

| Area | Finding | Resolution |
|---|---|---|
| File layout | `communities`, `privacy`, `shop` had >6 models in a single `models.py`; convention is a `models/` package with one file per model | Converted all three to `models/` packages (`community.py`, `privacysetting.py`, `product.py`, …) with `__init__.py` re-exports. No migration needed — app labels and model names unchanged. `manage.py check` clean. |
| File layout | `shop` had no `README.md` (every other app has one) | Added `shop/README.md` describing owned models and cross-app reads. |
| Templatetags | `core/templatetags/` had four modules (`sc_tags`, `nav_tags`, `seo_tags`, `viz_tags`); convention is `<app>_tags.py` | Merged into `core/templatetags/core_tags.py` (one `register`, all 23 tags/filters preserved). Updated `{% load %}` in 168 templates; deleted the four old modules. `manage.py check` clean. |
| Settings/env | Five custom env vars lacked the `SPORTCONNECT_` prefix: `GOOGLE_MAPS_API_KEY`, `PUSH_PROVIDER`, `EXPO_ACCESS_TOKEN`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | `base.py` now reads `SPORTCONNECT_*` names; setting attribute names unchanged so no code refs broke. `.env.example` and `DEPLOYMENT.md` updated. **Deployment note:** hosts must rename these vars in their environment. |

## Verified compliant (no action)

- **URL namespaces** — all 38 `urls.py` files set `app_name` to the app name.
- **`db_table`** — zero overrides; Django default `<app>_<model>` everywhere.
- **Migration filenames** — all follow `NNNN_<verb-phrase>.py`.
- **Choice stored values** — zero non-lowercase-snake values across all `TextChoices` fields.
- **related_name clashes** — zero true clashes (two FKs to the same target model sharing an accessor). Earlier raw hits were cross-model false positives.
- **Stray `tests.py`** — none; every app uses a `tests/` package.
- **Project tests** — all 15 `test_checkpoint_*` and 5 `test_flow_*` files present in `sportconnect/tests/`.
- **Third-party noise excluded** — `auth.*`, `admin.*`, `contenttypes.*`, `django_celery_beat.*` findings are Django/contrib internals and were discounted.

## Accepted as-is (documented exceptions)

| Finding | Why accepted |
|---|---|
| `GoalMilestone`, `ClientMilestone` model names contain reserved word "milestone" | Section 4 of the naming doc explicitly lists both as owned models; the registry itself sanctions them. |
| `HealthProvider`, `JobAlert` contain "provider"/"alert" | `JobAlert` is the documented exception in the vocabulary table; `HealthProvider` is a facilities directory entry, not a professional account, and is listed in Section 4. |
| `provider` fields on `WearableConnection`, `Payment`, `LiveStream`, `SocialLoginLink`, `WeatherSnapshot`, `WearableWebhookEvent`, `PaymentWebhookEvent` | Section 5 explicitly sanctions `provider`/`external_id`/`last_synced_at` as the external-service field trio; Section 6 defines provider value lists. |
| `auth.Permission.group`, `auth.Group` | Django contrib internals. |
| `related_name` `_set` defaults on `ContentType` generic-relation targets | Implicit reverse accessors from `GenericForeignKey`/`GenericRelation`; cannot be given clean plural names and are not referenced by app code. |
| Infra env vars without prefix: `REDIS_URL`, `CELERY_*`, `AWS_*`, `EMAIL_*`, `EMAIL_BACKEND` | Industry-standard names expected by deployment platforms and libraries; the `SPORTCONNECT_` rule targets application-specific settings. |
| ~28 `BooleanField`s not `is_/has_/allow_` prefixed (`expert_verified`, `completed`, `passed`, `processed`, `enabled`, `emergency_access`, `gps_verification_required`, …) | Real Section 5 violations, but each rename is an `AlterField` migration plus code/template churn across many files. Deferred as tracked debt — rename opportunistically when touching each app, or schedule a dedicated pass. |
| `accounts/forms_extra.py` | Minor: second forms module; acceptable while it stays cohesive, fold into `forms.py` if it grows. |

## url_verb_review notes

The audit's verb allowlist flagged ~870 URL names; after excluding `admin::`
names (Django defaults) and API resource endpoints (`api:api_posts`,
`api:api_teams`, … which are REST-style nouns, not CRUD verbs), the remaining
names follow `<stem>_<domain-noun>` or `<stem>_<action>` patterns consistent
with Section 7. No mass renames performed — URL names are referenced across
templates, JS and tests, so changes are high-blast-radius/low-value unless a
specific name is genuinely wrong.

## Re-run

```
cd sportconnect
DJANGO_SETTINGS_MODULE=config.settings.test python audit_naming.py
```

The script is read-only; it prints findings grouped by category. Third-party
apps (`django_celery_beat`, `auth`, `admin`, `contenttypes`, `sessions`,
`messages`) should be mentally filtered from `boolean_naming`,
`related_name_style`, `reserved_vocab_*` and `url_verb_review` output.
