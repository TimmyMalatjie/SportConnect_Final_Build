# Feed ranking v2 decisions (Phase 3.3)

## Pipeline (shipped)

`build_algorithm_feed` (discovery/services.py) still produces the five
buckets via candidate retrieval + `_apply_engagement_boost` (taste
affinity, author affinity, popularity, recency). Two new post-passes run
on every feed build:

- **Impression dedupe** — `scoring.dedupe_impressed` drops items from
  `recommended` that the viewer already has a `ContentImpression` for in
  the last 14 days. Batched per content type; `following`/`local` are
  exempt (users expect to re-see followed/local content).
- **Diversity re-rank** — `scoring.diversify_items` greedily reorders each
  bucket so no author appears more than twice in any 3-item window.
  Scores and reasons are untouched; only sequence changes.
- **Seen-not-engaged penalty** — `_apply_engagement_boost` subtracts 1.5
  from posts the viewer was impressed with in the last 14 days but never
  reacted to or commented on.

`feed_item_author_id` resolves author/uploader/organizer/owner/host for
the diversity pass across all feed item kinds.

## Semantic search: pgvector vs Meilisearch — DEFERRED (both)

Postgres `ts_rank`/`SearchVector` already powers `discovery` search
(`scoring._ranked`); partner/profile/article semantic matching has no
measured gap. Decision: **neither pgvector nor Meilisearch now**.

- pgvector requires the `vector` extension on the prod Postgres — verify
  availability before committing; embeddings need a model + refresh
  pipeline that doesn't exist yet.
- Meilisearch adds a second datastore to operate; its typo-tolerance is
  the only clear win over current `icontains`/`ts_rank` and is not
  justified by current query volume.

**Revisit triggers:** search zero-result rate >15%, or a product need for
"similar athletes/posts" semantic matching. If pgvector: add
`django-pgvector` + `Embedding` fields on Post/Profile, nightly Celery
embedding task, cosine `<=>` ordering behind a feature flag. If
Meilisearch: `meilisearch-django`Indexer on Post/Article/Profile with
synonyms for sport names.

## Partner recommendations — already surfaced

`generate_partner_recommendations` writes `Recommendation` rows shown in
the feed sidebar card (`feed_for_user`); no change needed — verified
against `discovery/views.py::FeedView`.
