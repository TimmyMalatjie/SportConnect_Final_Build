"""Database-agnostic geo helpers.

Radius queries currently run a Python-side haversine over a capped result
set. ``geo_radius_q`` adds a cheap bounding-box prefilter at the DB level
so only candidate rows are fetched — exact distance is still computed in
Python. When PostGIS lands (Phase 3.2 decision doc), these helpers are the
single swap point for ``ST_DWithin`` lookups.
"""

from math import cos, radians

from django.db.models import Q

_DEG_PER_KM_LAT = 1 / 111.32


def bounding_box(latitude, longitude, radius_km):
    """Return ``(min_lat, max_lat, min_lng, max_lng)``.

    ``min_lng``/``max_lng`` are ``None`` when the box crosses the
    antimeridian (±180°), in which case callers must skip the longitude
    bound rather than return wrong results.
    """
    lat = float(latitude)
    lng = float(longitude)
    radius_km = float(radius_km)
    lat_delta = radius_km * _DEG_PER_KM_LAT
    lng_delta = radius_km * _DEG_PER_KM_LAT / max(
        0.01, abs(cos(radians(lat)))
    )
    min_lat = max(-90.0, lat - lat_delta)
    max_lat = min(90.0, lat + lat_delta)
    min_lng = lng - lng_delta
    max_lng = lng + lng_delta
    if min_lng < -180.0 or max_lng > 180.0:
        return min_lat, max_lat, None, None
    return min_lat, max_lat, min_lng, max_lng


def geo_radius_q(latitude, longitude, radius_km, lat_field="latitude",
                 lng_field="longitude"):
    """Return a ``Q`` bounding-box filter for a radius search.

    Combine with ``|`` to cover alternate coordinate sources (e.g. a
    venue's coordinates for an event). Always still verify exact distance
    with ``locations.views._distance_km`` — the box is a superset filter.
    """
    min_lat, max_lat, min_lng, max_lng = bounding_box(
        latitude, longitude, radius_km
    )
    q = Q(**{f"{lat_field}__gte": min_lat, f"{lat_field}__lte": max_lat})
    if min_lng is not None:
        q &= Q(**{f"{lng_field}__gte": min_lng, f"{lng_field}__lte": max_lng})
    return q


def geo_radius_prefilter(queryset, latitude, longitude, radius_km,
                         lat_field="latitude", lng_field="longitude"):
    """Apply the bounding-box prefilter to ``queryset``."""
    return queryset.filter(
        geo_radius_q(latitude, longitude, radius_km, lat_field, lng_field)
    )
