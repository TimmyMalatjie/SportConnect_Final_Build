"""Vendor-aware full-text search helpers.

On PostgreSQL this uses ``django.contrib.postgres.search`` (tsvector/tsquery
with websearch syntax and ranking). On other databases it falls back to
case-insensitive substring matching so tests and local sqlite keep working.
"""

from django.db import connection
from django.db.models import Q


def text_search(queryset, query, *fields):
    """Filter ``queryset`` by ``query`` across ``fields``.

    Postgres: ranked full-text search (results ordered by ``_rank`` desc).
    Fallback: OR'd ``icontains`` filters preserving queryset ordering.
    """
    query = (query or "").strip()
    if not query:
        return queryset.none()
    if connection.vendor == "postgresql":
        from django.contrib.postgres.search import (
            SearchQuery,
            SearchRank,
            SearchVector,
        )

        vector = SearchVector(*fields)
        search_query = SearchQuery(query, search_type="websearch")
        return (
            queryset.annotate(_rank=SearchRank(vector, search_query))
            .filter(_rank__gt=0)
            .order_by("-_rank")
        )
    condition = Q()
    for field in fields:
        condition |= Q(**{f"{field}__icontains": query})
    return queryset.filter(condition)
