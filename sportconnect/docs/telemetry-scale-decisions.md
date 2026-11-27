# Telemetry & geo scale decisions (Phase 3.2)

Decisions taken for the wearables/telemetry scale workstream. Revisit when
real data volumes or infrastructure change.

## PostGIS vs lat/lng columns — DEFERRED (conditional)

`GeoTaggedModel` keeps `latitude`/`longitude` DecimalFields. Radius queries
now use `core/geo.py::geo_radius_q` — a database-agnostic bounding-box
prefilter applied before the Python-side haversine exact check
(`locations/views.py::_distance_km`). This is correct on SQLite (dev/test)
and Postgres (prod) today.

**Migration path when needed:** add `django.contrib.gis` + a `PointField`
(alongside, not replacing, lat/lng for backward compat), backfill via a
data migration, then swap `geo_radius_q` internals to `ST_DWithin` — the
call sites in `locations/views.py` and `core/geo.py` are the only touch
points. Trigger: radius p95 > 200ms on production-like data, or a second
consumer needing spatial queries (e.g. "venues near me" in discovery).

## ImportedActivity streams — JSONField (no TimescaleDB)

Strava/Garmin stream data is stored downsampled on
`ImportedActivity.gps_route` (route polyline + HR/altitude series,
`wearables/providers/strava.py::simplify_activity_streams`, max ~600
points). At current scale (per-user activity history, not fleet-wide
telemetry) a JSONField is sufficient; TimescaleDB adds operational
complexity for no measured benefit.

**Revisit when:** cross-user aggregate time-series queries appear
(e.g. "population HR zones by route segment"), or a single field exceeds
~1M rows of high-frequency samples.

## Table partitioning — DEFERRED to Phase 4

`Message`, `ContentImpression`, `ApiUsageLog`, `AuditLogEntry` will need
partitioning at scale. Plan: native Postgres range partitioning on
`created_at` (monthly) via `pg_partman`, applied during the Phase 4
read-replica/partitioning rollout — partitioning before replicas would
double the migration risk for no current benefit. Until then, existing
indexes + `created_at` ordering carry the load.

## Provider call resilience — SHIPPED

`wearables/providers/http.py::request_with_backoff` wraps all Strava and
Garmin API calls: `429` honors `Retry-After`, `5xx`/network errors use
capped exponential backoff (3 retries, 30s cap). Strava push-subscription
management is staff-only at `/wearables/admin/strava-subscriptions/`
(`wearables:strava_subscriptions`).
