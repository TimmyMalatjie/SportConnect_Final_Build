"""Feed scoring and ranking helpers.

``build_algorithm_feed`` (services.py) produces the five content buckets.
This module is the single place that flattens, orders and serializes feed
items so the web feed and ``/api/v1/feed/`` always agree. Phase 3 ranking
work swaps in here without touching views.
"""

BUCKET_ORDER = ("following", "local", "trending", "recommended", "educational")


def iter_feed_items(feed):
    """Yield ``(bucket, item)`` pairs in display order."""
    for bucket in BUCKET_ORDER:
        for item in feed.get(bucket, []):
            yield bucket, item


def flatten_feed(feed, limit=None):
    """Return feed items as a flat list of dicts with a ``bucket`` key."""
    items = [
        {"bucket": bucket, **item} for bucket, item in iter_feed_items(feed)
    ]
    return items[:limit] if limit else items


def feed_item_payload(item):
    """Serialize one feed item for API consumers.

    ``item`` is a dict with keys ``kind``, ``object``, ``score``, ``reason``
    and optionally ``bucket``. Object payloads are deliberately small and
    privacy-safe: public fields only, resolved URL when available.
    """
    obj = item["object"]
    title = (
        getattr(obj, "title", None)
        or getattr(obj, "name", None)
        or getattr(obj, "subject", None)
        or ""
    )
    url = ""
    get_url = getattr(obj, "get_absolute_url", None)
    if callable(get_url):
        try:
            url = get_url()
        except Exception:
            url = ""
    return {
        "kind": item["kind"],
        "bucket": item.get("bucket", ""),
        "object_type": obj._meta.label_lower,
        "object_id": obj.pk,
        "title": str(title)[:200],
        "url": url,
        "score": float(item.get("score") or 0),
        "reason": item.get("reason", ""),
    }
