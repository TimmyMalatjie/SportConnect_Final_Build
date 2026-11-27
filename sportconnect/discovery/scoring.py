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


def diversify_items(items, author_of, window=3, max_per_author=2):
    """Reorder ``items`` so no author dominates a sliding window.

    Greedy stable re-rank: an item is deferred while its author already
    appears ``max_per_author`` times in the previous ``window`` emitted
    items. Passes repeat until everything is placed; if a pass makes no
    progress (pathological single-author feed) the head item is emitted
    anyway. Scores are never changed, only sequence.
    """
    emitted = []
    pending = list(items)
    while pending:
        deferred = []
        progressed = False
        for item in pending:
            author = author_of(item)
            recent = [author_of(i) for i in emitted[-window:]]
            if recent.count(author) < max_per_author:
                emitted.append(item)
                progressed = True
            else:
                deferred.append(item)
        if not progressed:
            # Pathological case (e.g. all items share an author): emit the
            # head anyway so the loop always terminates.
            emitted.append(deferred.pop(0))
        pending = deferred
    return emitted


def dedupe_impressed(feed, user, buckets=("recommended",), days=14):
    """Drop feed items the user was already shown recently.

    Uses ``analytics.ContentImpression`` as the "already seen" signal so
    recommendation buckets surface fresh content. GenericForeignKey lookups
    are batched per content type — one query per kind, not per item.
    """
    from datetime import timedelta

    from django.contrib.contenttypes.models import ContentType
    from django.utils import timezone

    from analytics.models import ContentImpression

    since = timezone.now() - timedelta(days=days)
    # Group candidate object ids by content type first.
    by_ct = {}
    for bucket_name in buckets:
        for item in feed.get(bucket_name, []):
            obj = item.get("object")
            if obj is None:
                continue
            ct_id = ContentType.objects.get_for_model(obj).pk
            by_ct.setdefault(ct_id, set()).add(obj.pk)
    seen_pairs = set()
    for ct_id, object_ids in by_ct.items():
        for oid in ContentImpression.objects.filter(
            user=user,
            content_type_id=ct_id,
            object_id__in=object_ids,
            created_at__gte=since,
        ).values_list("object_id", flat=True):
            seen_pairs.add((ct_id, oid))
    if not seen_pairs:
        return feed
    for bucket_name in buckets:
        kept = []
        for item in feed.get(bucket_name, []):
            obj = item.get("object")
            if obj is None:
                kept.append(item)
                continue
            ct_id = ContentType.objects.get_for_model(obj).pk
            if (ct_id, obj.pk) in seen_pairs:
                continue
            kept.append(item)
        feed[bucket_name] = kept
    return feed


def feed_item_author_id(item):
    """Best-effort author/owner id for diversity grouping."""
    obj = item.get("object")
    if obj is None:
        return None
    for attr in ("author_id", "uploader_id", "organizer_id", "owner_id", "host_id"):
        value = getattr(obj, attr, None)
        if value:
            return value
    return getattr(obj, "pk", None)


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
