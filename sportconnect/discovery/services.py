from datetime import timedelta

from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.db.models import Q, Count
from django.utils import timezone

from .models import FeedPreference, Recommendation, SavedSearch


def get_or_create_feed_preference(user):
    pref, _ = FeedPreference.objects.get_or_create(user=user)
    return pref


def _followed_user_ids(user):
    """Return PKs of users this user follows."""
    from django.contrib.auth import get_user_model
    from connections.models import Follow
    User = get_user_model()
    ct = ContentType.objects.get_for_model(User)
    return list(
        Follow.objects.filter(user=user, content_type=ct)
        .values_list("object_id", flat=True)
    )


def _followed_community_ids(user):
    """Return PKs of communities the user is an active member of."""
    from communities.models import CommunityMembership
    return list(
        CommunityMembership.objects.filter(
            user=user, status=CommunityMembership.Status.ACTIVE
        ).values_list("community_id", flat=True)
    )


def _user_sport_ids(user):
    """Return the sports the user selected or set on their athlete profile."""
    ids = []
    try:
        ids.append(user.profile.athlete_profile.sport_id)
    except Exception:
        pass
    try:
        from taxonomy.models import UserInterest
        ids += list(
            UserInterest.objects.filter(user=user)
            .exclude(sport__isnull=True)
            .values_list("sport_id", flat=True)
        )
    except Exception:
        pass
    return [i for i in ids if i]


def _user_interest_ids(user):
    from taxonomy.models import UserInterest

    return list(
        UserInterest.objects.filter(user=user).values_list("interest_id", flat=True)
    )


def _followed_hashtag_ids(user):
    from connections.models import Follow
    from taxonomy.models import Hashtag

    content_type = ContentType.objects.get_for_model(Hashtag)
    return list(
        Follow.objects.filter(user=user, content_type=content_type)
        .values_list("object_id", flat=True)
    )


def _user_taste_profile(user):
    """Aggregate the attributes of posts the user has engaged with.

    Built from reactions and comments over the last 180 days and cached for
    15 minutes. This is the feed's learning loop: engagement history shapes
    both candidate retrieval (recommended bucket) and ranking boosts.
    """
    key = f"sc:taste:{user.pk}"
    try:
        cached = cache.get(key)
        if cached is not None:
            return cached
    except Exception:
        cached = None

    from posts.models import Comment, Post, Reaction

    post_ct = ContentType.objects.get_for_model(Post)
    since = timezone.now() - timedelta(days=180)
    engaged_ids = set(
        Reaction.objects.filter(
            user=user, content_type=post_ct, created_at__gte=since
        ).values_list("object_id", flat=True)
    ) | set(
        Comment.objects.filter(
            author=user, content_type=post_ct, created_at__gte=since
        ).values_list("object_id", flat=True)
    )

    profile = {
        "sport_ids": set(),
        "interest_ids": set(),
        "hashtag_ids": set(),
        "post_types": set(),
        "author_ids": set(),
    }
    if engaged_ids:
        posts = Post.objects.filter(pk__in=engaged_ids)
        profile["sport_ids"] = set(
            posts.exclude(sport__isnull=True)
            .values_list("sport_id", flat=True)
            .distinct()
        )
        profile["interest_ids"] = {
            i for i in posts.values_list("interests__id", flat=True).distinct() if i
        }
        profile["hashtag_ids"] = {
            h for h in posts.values_list("hashtags__id", flat=True).distinct() if h
        }
        profile["post_types"] = set(
            posts.values_list("post_type", flat=True).distinct()
        )
        profile["author_ids"] = set(
            posts.values_list("author_id", flat=True).distinct()
        ) - {user.pk}

    try:
        cache.set(key, profile, timeout=900)
    except Exception:
        pass
    return profile


def _location_terms(suburb, region_text):
    """Human-readable place terms used for text fallbacks and reasons."""
    terms = []
    if suburb is not None:
        terms.extend([suburb.name, suburb.city.name])
    if region_text:
        terms.append(region_text)
    seen = set()
    return [t for t in terms if t and not (t in seen or seen.add(t))]


def _post_location_q(suburb, region_text):
    """Q matching posts local to the given suburb/city or text region."""
    q = None
    if suburb is not None:
        q = (
            Q(suburb__city_id=suburb.city_id)
            | Q(place_name__icontains=suburb.city.name)
            | Q(place_name__icontains=suburb.name)
        )
    for term in _location_terms(suburb, region_text):
        term_q = (
            Q(place_name__icontains=term)
            | Q(suburb__name__icontains=term)
            | Q(suburb__city__name__icontains=term)
        )
        q = term_q if q is None else q | term_q
    return q


def _post_qs_location_filter(qs, suburb, region_text):
    """Restrict a post queryset to the local area, keeping untagged posts."""
    loc_q = _post_location_q(suburb, region_text)
    if loc_q is None:
        return qs
    return qs.filter(loc_q | Q(suburb__isnull=True, place_name=""))


def build_algorithm_feed(
    user,
    sport_id=None,
    interest_id=None,
    content_type_filter="",
    topic="",
    suburb=None,
    limit=60,
):
    """
    Returns a dict with five balanced feed buckets:
      following   – posts from followed users and community announcements
      local       – posts/events near the user's location
      trending    – trending achievements and active challenges
      recommended – interest-matched posts the user hasn't seen
      educational – articles and educational posts
    Each bucket is a list of dicts with keys: kind, object, score, reason.
    """
    from posts.models import Post
    from events.models import Event
    from communities.models import CommunityAnnouncement
    from challenges.models import Challenge
    from education.models import Article
    from profiles.models import Achievement

    pref = get_or_create_feed_preference(user)
    suburb = suburb or getattr(pref, "suburb", None)
    region_text = ""
    if suburb is None:
        try:
            region_text = user.profile.location or ""
        except Exception:
            region_text = ""
    location_terms = _location_terms(suburb, region_text)
    muted_sport_ids = set(pref.muted_sports.values_list("pk", flat=True))
    followed_ids = _followed_user_ids(user)
    community_ids = _followed_community_ids(user)
    sport_ids = _user_sport_ids(user)
    interest_ids = _user_interest_ids(user)
    followed_hashtag_ids = _followed_hashtag_ids(user)
    taste = _user_taste_profile(user)
    if sport_id:
        sport_ids = [sport_id]
    if interest_id:
        interest_ids = [interest_id]

    per_bucket = limit // 5

    def _post_qs(base_qs):
        qs = base_qs.filter(status=Post.Status.PUBLISHED).visible_to(user)
        if topic:
            qs = qs.filter(
                Q(topic__icontains=topic)
                | Q(body__icontains=topic)
                | Q(hashtags__name__icontains=topic)
            )
        qs = _post_qs_location_filter(qs, suburb, region_text)
        if muted_sport_ids:
            qs = qs.exclude(author__profile__athlete_profile__sport_id__in=muted_sport_ids)
        if sport_id:
            qs = qs.filter(
                Q(sport_id=sport_id)
                | Q(author__profile__athlete_profile__sport_id=sport_id)
            )
        if content_type_filter and content_type_filter != "all":
            qs = qs.filter(post_type=content_type_filter)
        return qs.distinct().select_related(
            "author",
            "author__profile",
            "author__profile__professional_profile",
            "author__profile__athlete_profile",
            "suburb",
            "sport",
        ).prefetch_related(
            "hashtags",
            "interests",
            "tagged_users__profile",
            "media_items__media",
            "media_items__pair_with__media",
        )

    feed = {
        "following": [],
        "local": [],
        "trending": [],
        "recommended": [],
        "educational": [],
    }

    # ── 1. Following: posts from followed users + community announcements ─────
    if followed_ids:
        for post in _post_qs(
            Post.objects.filter(author_id__in=followed_ids)
        ).order_by("-published_at", "-created_at")[:per_bucket]:
            feed["following"].append({"kind": "post", "object": post,
                                       "score": pref.following_weight,
                                       "reason": "From someone you follow"})
    if community_ids:
        ann_qs = CommunityAnnouncement.objects.filter(
            community_id__in=community_ids
        ).select_related("community", "author").order_by("-created_at")[:per_bucket // 2]
        for ann in ann_qs:
            feed["following"].append({"kind": "announcement", "object": ann,
                                       "score": pref.following_weight - 2,
                                       "reason": f"From {ann.community.name}"})

    # ── 2. Local / regional ───────────────────────────────────────────────────
    user_location = ", ".join(location_terms[:2])
    local_city = suburb.city if suburb is not None else None
    if location_terms:
        event_location_q = Q()
        if local_city is not None:
            event_location_q |= Q(venue__suburb__city=local_city)
        for term in location_terms:
            event_location_q |= (
                Q(venue__suburb__city__name__icontains=term)
                | Q(venue__suburb__name__icontains=term)
                | Q(place_name__icontains=term)
            )
        local_event_query = Event.objects.visible_to(user).filter(
            status=Event.Status.PUBLISHED,
        ).filter(event_location_q)
        if interest_ids:
            local_event_query = local_event_query.filter(
                Q(interests__in=interest_ids) | Q(interests__isnull=True)
            )
        local_events = (
            local_event_query
            .distinct()
            .select_related("organizer", "venue")
            .order_by("starts_at")[:per_bucket]
        )
        for ev in local_events:
            feed["local"].append({"kind": "event", "object": ev,
                                   "score": 15,
                                   "reason": f"Near {user_location}"})
        local_post_q = _post_location_q(suburb, region_text)
        if region_text:
            local_post_q = (
                local_post_q | Q(author__profile__location__icontains=region_text)
                if local_post_q is not None
                else Q(author__profile__location__icontains=region_text)
            )
        if local_post_q is not None:
            local_posts = _post_qs(
                Post.objects.filter(local_post_q).exclude(
                    author_id__in=followed_ids
                )
            ).order_by("-published_at")[:per_bucket]
            for post in local_posts:
                feed["local"].append({"kind": "post", "object": post,
                                       "score": 12,
                                       "reason": f"From {user_location}"})
        news_post_qs = _post_qs_location_filter(
            Post.objects.filter(
                post_type__in=[
                    Post.PostType.NEWS,
                    Post.PostType.OFFICIAL_UPDATE,
                    Post.PostType.COMMUNITY_COVERAGE,
                ]
            ),
            suburb,
            region_text,
        ).order_by("-published_at", "-created_at")[:per_bucket]
        for post in news_post_qs:
            feed["local"].append({"kind": "post", "object": post,
                                   "score": 14,
                                   "reason": f"Local news from {user_location}"})

    # ── 3. Trending: achievements + active challenges ─────────────────────────
    trending_posts = _post_qs(
        Post.objects.filter(post_type=Post.PostType.ACHIEVEMENT)
    ).order_by("-reaction_count", "-published_at")[:per_bucket // 2]
    for post in trending_posts:
        feed["trending"].append({"kind": "post", "object": post,
                                  "score": post.reaction_count + 10,
                                  "reason": "Trending achievement"})
    trending_news = _post_qs(
        Post.objects.filter(
            post_type__in=[
                Post.PostType.NEWS,
                Post.PostType.INDUSTRY_NEWS,
                Post.PostType.ATHLETE_SPOTLIGHT,
                Post.PostType.INTERVIEW,
                Post.PostType.TRAINING_TIP,
                Post.PostType.EVENT_RECAP,
            ]
        )
    ).order_by("-reaction_count", "-published_at")[:per_bucket // 2]
    for post in trending_news:
        feed["trending"].append({"kind": "post", "object": post,
                                  "score": post.reaction_count + 12,
                                  "reason": "Trending news"})

    active_challenges = (
        Challenge.objects.filter(status=Challenge.Status.ACTIVE)
        .order_by("-created_at")[:per_bucket // 2]
    )
    for ch in active_challenges:
        feed["trending"].append({"kind": "challenge", "object": ch,
                                  "score": 18,
                                  "reason": "Active challenge"})

    # ── 4. Recommended: interest/taste-matched posts not from followed users ──
    taste_sport_ids = [s for s in taste["sport_ids"] if s not in sport_ids]
    taste_interest_ids = [i for i in taste["interest_ids"] if i not in interest_ids]
    taste_hashtag_ids = [
        h for h in taste["hashtag_ids"] if h not in followed_hashtag_ids
    ]
    if (
        sport_ids
        or interest_ids
        or followed_hashtag_ids
        or taste_sport_ids
        or taste_interest_ids
        or taste_hashtag_ids
    ):
        match = Q()
        if sport_ids:
            match |= Q(sport_id__in=sport_ids) | Q(
                author__profile__athlete_profile__sport_id__in=sport_ids
            )
        if interest_ids:
            match |= Q(interests__in=interest_ids)
        if followed_hashtag_ids:
            match |= Q(hashtags__id__in=followed_hashtag_ids)
        if taste_sport_ids:
            match |= Q(sport_id__in=taste_sport_ids)
        if taste_interest_ids:
            match |= Q(interests__in=taste_interest_ids)
        if taste_hashtag_ids:
            match |= Q(hashtags__id__in=taste_hashtag_ids)
        followed_topics = pref.followed_topics or []
        for followed_topic in followed_topics:
            match |= (
                Q(topic__icontains=followed_topic)
                | Q(body__icontains=followed_topic)
                | Q(hashtags__name__icontains=followed_topic)
            )
        rec_posts = _post_qs(
            Post.objects.filter(match).exclude(author_id__in=followed_ids + [user.pk])
        ).order_by("-reaction_count", "-published_at")[:per_bucket]
        for post in rec_posts:
            taste_hits = 0
            if taste_sport_ids and post.sport_id in taste_sport_ids:
                taste_hits += 1
            if taste_interest_ids and post.interests.filter(
                pk__in=taste_interest_ids
            ).exists():
                taste_hits += 1
            if taste_hashtag_ids and post.hashtags.filter(
                pk__in=taste_hashtag_ids
            ).exists():
                taste_hits += 1
            if post.interests.filter(pk__in=interest_ids).exists():
                reason = "Matches your interests"
            elif post.hashtags.filter(pk__in=followed_hashtag_ids).exists():
                reason = "From a hashtag you follow"
            elif taste_hits:
                reason = "Similar to posts you engage with"
            elif any(
                topic.lower() in post.topic.lower()
                or topic.lower() in post.body.lower()
                for topic in followed_topics
            ):
                reason = "Matches a topic you follow"
            else:
                reason = "Matches your sport"
            feed["recommended"].append({"kind": "post", "object": post,
                                         "score": pref.interests_weight + taste_hits * 3,
                                         "reason": reason})

    # ── 5. Educational: articles + educational/recovery posts ─────────────────
    try:
        articles = (
            Article.objects.filter(status="published")
            .select_related("author")
            .order_by("-published_at")[:per_bucket // 2]
        )
        for art in articles:
            feed["educational"].append({"kind": "article", "object": art,
                                         "score": 8,
                                         "reason": "Educational content"})
    except Exception:
        pass

    edu_posts = _post_qs(
        Post.objects.filter(
            post_type__in=[Post.PostType.RECOVERY_TIP, Post.PostType.NUTRITION]
        ).exclude(author_id__in=followed_ids)
    ).order_by("-published_at")[:per_bucket // 2]
    for post in edu_posts:
        feed["educational"].append({"kind": "post", "object": post,
                                     "score": 7,
                                     "reason": "Health & nutrition tip"})

    _apply_engagement_boost(
        user, feed, recency_weight=pref.recency_weight or 0, taste=taste
    )
    from .scoring import dedupe_impressed, diversify_items, feed_item_author_id

    dedupe_impressed(feed, user)
    for bucket_name, items in feed.items():
        feed[bucket_name] = diversify_items(
            items, author_of=lambda item: feed_item_author_id(item)
        )
    return feed


def _apply_engagement_boost(user, feed, recency_weight=0, taste=None):
    """Re-rank boost v2: nudge post scores using the viewer's own engagement
    history (authors they've reacted to or commented on) plus a small
    popularity term. Pure ORM aggregates — no new infrastructure."""
    from django.contrib.contenttypes.models import ContentType
    from posts.models import Comment, Post, Reaction

    post_ids = {
        item["object"].pk
        for bucket in feed.values()
        for item in bucket
        if item["kind"] == "post"
    }
    if not post_ids:
        return
    post_ct = ContentType.objects.get_for_model(Post)

    # Author affinity: how much the viewer has engaged with each author.
    reacted_author_ids = set(
        Reaction.objects.filter(
            user=user, content_type=post_ct, object_id__in=post_ids
        ).values_list("object_id", flat=True)
    )
    comment_author_ids = set(
        Comment.objects.filter(
            author=user, content_type=post_ct, object_id__in=post_ids
        ).values_list("object_id", flat=True)
    )
    affinity_post_ids = reacted_author_ids | comment_author_ids

    # Impression signal: posts the viewer was shown recently but never
    # engaged with get a small downrank ("seen, ignored").
    from analytics.models import ContentImpression

    impressed_ids = set(
        ContentImpression.objects.filter(
            user=user,
            content_type=post_ct,
            object_id__in=post_ids,
            created_at__gte=timezone.now() - timedelta(days=14),
        ).values_list("object_id", flat=True)
    ) - affinity_post_ids

    taste = taste or _user_taste_profile(user)
    taste_author_ids = taste.get("author_ids", set())
    taste_sport_ids = taste.get("sport_ids", set())
    taste_interest_ids = taste.get("interest_ids", set())
    taste_hashtag_ids = taste.get("hashtag_ids", set())

    author_ids = set(
        Post.objects.filter(pk__in=post_ids).values_list("author_id", flat=True)
    )
    engaged_author_ids = set(
        Post.objects.filter(
            pk__in=list(affinity_post_ids), author_id__in=author_ids
        ).values_list("author_id", flat=True)
    ) if affinity_post_ids else set()

    # Pre-fetch M2M taste matches for feed posts in two queries.
    taste_interest_map = {}
    taste_hashtag_map = {}
    if taste_interest_ids or taste_hashtag_ids:
        for pid, iid in Post.objects.filter(pk__in=post_ids).values_list(
            "pk", "interests__id"
        ):
            if iid:
                taste_interest_map.setdefault(pid, set()).add(iid)
        for pid, hid in Post.objects.filter(pk__in=post_ids).values_list(
            "pk", "hashtags__id"
        ):
            if hid:
                taste_hashtag_map.setdefault(pid, set()).add(hid)

    for bucket in feed.values():
        for item in bucket:
            if item["kind"] != "post":
                continue
            post = item["object"]
            boost = 0.0
            if post.author_id in engaged_author_ids:
                boost += 8.0
                item["reason"] = "From an author you engage with"
            elif post.author_id in taste_author_ids:
                boost += 5.0
                item["reason"] = "From an author you engage with"
            taste_hits = 0
            if post.sport_id and post.sport_id in taste_sport_ids:
                taste_hits += 1
            if taste_interest_ids & taste_interest_map.get(post.pk, set()):
                taste_hits += 1
            if taste_hashtag_ids & taste_hashtag_map.get(post.pk, set()):
                taste_hits += 1
            boost += min(taste_hits, 3) * 1.5
            if post.pk in impressed_ids:
                boost -= 1.5
            popularity = min(float(getattr(post, "reaction_count", 0) or 0) / 20.0, 5.0)
            item["score"] = float(item.get("score", 0)) + boost + popularity
            if recency_weight:
                published_at = getattr(post, "published_at", None) or getattr(
                    post, "created_at", None
                )
                if published_at:
                    age_days = max(
                        (timezone.now() - published_at).total_seconds() / 86400.0,
                        0.0,
                    )
                    item["score"] += recency_weight * max(
                        0.0, 1.0 - age_days / 14.0
                    )
        bucket.sort(key=lambda i: i.get("score", 0), reverse=True)


def generate_partner_recommendations(user, limit=10):
    """Score and store PARTNER Recommendations for compatible athletes."""
    from profiles.models import Profile
    from taxonomy.models import UserInterest
    from athletes.models import PerformanceMetric
    from connections.models import Block

    profile = getattr(user, "profile", None)
    if profile is None:
        return []
    athlete = getattr(profile, "athlete_profile", None)
    sport_id = getattr(athlete, "sport_id", None)

    blocked_ids = set(
        Block.objects.filter(blocker=user).values_list("blocked_id", flat=True)
    ) | set(
        Block.objects.filter(blocked=user).values_list("blocker_id", flat=True)
    )
    my_interest_ids = set(
        UserInterest.objects.filter(user=user).values_list("interest_id", flat=True)
    )
    my_location = (profile.location or "").strip().lower()
    my_suburb_ids = set(
        profile.training_facilities.values_list("suburb_id", flat=True)
    )

    my_metrics = {}
    for metric in (
        PerformanceMetric.objects.filter(profile=profile)
        .select_related("metric_type")
        .order_by("metric_type_id", "-recorded_on")
    ):
        my_metrics.setdefault(metric.metric_type_id, metric)

    candidates = list(
        Profile.objects.exclude(user=user)
        .exclude(user_id__in=blocked_ids)
        .select_related("user", "athlete_profile")
        .prefetch_related("user__user_interests", "training_facilities")[:200]
    )
    candidate_ids = [p.pk for p in candidates]
    candidate_metrics = {}
    if candidate_ids and my_metrics:
        for metric in (
            PerformanceMetric.objects.filter(
                profile_id__in=candidate_ids,
                metric_type_id__in=my_metrics.keys(),
            )
            .select_related("metric_type")
            .order_by("profile_id", "metric_type_id", "-recorded_on")
        ):
            candidate_metrics.setdefault(
                (metric.profile_id, metric.metric_type_id), metric
            )

    scored = []
    for candidate in candidates:
        score = 0.0
        reasons = []
        cand_sport = getattr(
            getattr(candidate, "athlete_profile", None), "sport_id", None
        )
        if sport_id and cand_sport == sport_id:
            score += 30
            reasons.append("Same sport")
        shared = my_interest_ids & {
            ui.interest_id for ui in candidate.user.user_interests.all()
        }
        if shared:
            score += min(30, 10 * len(shared))
            reasons.append(f"{len(shared)} shared interest(s)")
        cand_suburbs = {
            venue.suburb_id
            for venue in candidate.training_facilities.all()
            if venue.suburb_id
        }
        if my_suburb_ids & cand_suburbs:
            score += 20
            reasons.append("Trains nearby")
        elif my_location and candidate.location:
            other = candidate.location.strip().lower()
            if my_location in other or other in my_location:
                score += 20
                reasons.append("Same area")
        metric_reason = None
        for metric_type_id, my_metric in my_metrics.items():
            other_metric = candidate_metrics.get((candidate.pk, metric_type_id))
            if (
                other_metric is not None
                and my_metric.value
                and abs(other_metric.value - my_metric.value) / my_metric.value
                <= 0.10
            ):
                score += 15
                metric_reason = f"Similar {my_metric.metric_type.name}"
                break
        if metric_reason:
            reasons.append(metric_reason)
        if score > 0:
            scored.append((score, candidate, reasons))

    scored.sort(key=lambda item: item[0], reverse=True)
    profile_ct = ContentType.objects.get_for_model(Profile)
    created = []
    for score, candidate, reasons in scored[:limit]:
        created.append(
            Recommendation.objects.create(
                user=user,
                kind=Recommendation.Kind.PARTNER,
                content_type=profile_ct,
                object_id=candidate.pk,
                score=score,
                reason="; ".join(reasons[:3]) or "Training partner match",
            )
        )
    return created


def generate_recommendations_for_user(user, limit=20):
    """Refresh Recommendation rows for the sidebar widget."""
    Recommendation.objects.filter(user=user).delete()
    created = []
    try:
        from profiles.models import Profile
        from taxonomy.models import UserInterest

        interest_ids = UserInterest.objects.filter(user=user).values_list(
            "interest_id", flat=True
        )
        profiles = Profile.objects.exclude(user=user).select_related("user")
        if interest_ids:
            profiles = profiles.filter(
                user__user_interests__interest_id__in=interest_ids
            ).distinct()
        for profile in profiles[:limit]:
            rec = Recommendation.objects.create(
                user=user,
                kind=Recommendation.Kind.USER,
                content_type=ContentType.objects.get_for_model(profile),
                object_id=profile.pk,
                score=10.0,
                reason="Shares your interests" if interest_ids else "Suggested profile",
            )
            created.append(rec)
    except Exception:
        pass
    try:
        from events.models import Event
        qs = Event.objects.visible_to(user).filter(status=Event.Status.PUBLISHED)
        if interest_ids:
            qs = qs.filter(interests__in=interest_ids).distinct()
        for event in qs.order_by("-created_at")[:limit]:
            rec = Recommendation.objects.create(
                user=user,
                kind=Recommendation.Kind.EVENT,
                content_type=ContentType.objects.get_for_model(event),
                object_id=event.pk,
                score=8.0,
                reason="Event recommendation",
            )
            created.append(rec)
    except Exception:
        pass
    try:
        from jobs.models import JobListing
        qs = JobListing.objects.filter(status=JobListing.Status.ACTIVE)
        for job in qs.order_by("-created_at")[:limit]:
            rec = Recommendation.objects.create(
                user=user,
                kind=Recommendation.Kind.JOB,
                content_type=ContentType.objects.get_for_model(job),
                object_id=job.pk,
                score=7.0,
                reason="Job recommendation",
            )
            created.append(rec)
    except Exception:
        pass
    try:
        created.extend(generate_partner_recommendations(user, limit=limit))
    except Exception:
        pass
    return created[:limit]


def _saved_search_new_matches(saved, since):
    """Items matching the saved query created after ``since``."""
    from django.db.models import Q

    q = (saved.query or "").strip()
    matches = {"posts": 0, "events": 0, "jobs": 0}
    samples = []
    try:
        from posts.models import Post

        posts = Post.objects.filter(body__icontains=q, created_at__gte=since)[
            :5
        ]
        matches["posts"] = Post.objects.filter(
            body__icontains=q, created_at__gte=since
        ).count()
        samples.extend(posts)
    except Exception:
        pass
    try:
        from events.models import Event

        events = Event.objects.filter(
            Q(title__icontains=q) | Q(description__icontains=q),
            created_at__gte=since,
        )[:5]
        matches["events"] = Event.objects.filter(
            Q(title__icontains=q) | Q(description__icontains=q),
            created_at__gte=since,
        ).count()
        samples.extend(events)
    except Exception:
        pass
    try:
        from jobs.models import JobListing

        jobs = JobListing.objects.filter(
            Q(title__icontains=q) | Q(description__icontains=q),
            created_at__gte=since,
        )[:5]
        matches["jobs"] = JobListing.objects.filter(
            Q(title__icontains=q) | Q(description__icontains=q),
            created_at__gte=since,
        ).count()
        samples.extend(jobs)
    except Exception:
        pass
    return matches, samples


def run_saved_search_alerts(now=None):
    """Notify users about NEW items matching their saved searches.

    ``filters["last_alerted_at"]`` stores the high-water mark so each run
    only reports items created since the previous alert. The first run
    baselines at the search's creation time to avoid alerting on history.
    """
    from notifications.services import send_notification

    now = now or timezone.now()
    sent = 0
    for saved in SavedSearch.objects.filter(alert_enabled=True).select_related("user"):
        q = (saved.query or "").strip()
        if not q:
            continue
        filters = dict(saved.filters or {})
        last = filters.get("last_alerted_at")
        if last:
            try:
                since = timezone.datetime.fromisoformat(last)
                if timezone.is_naive(since):
                    since = timezone.make_aware(since)
            except ValueError:
                since = saved.created_at
        else:
            since = saved.created_at
        matches, samples = _saved_search_new_matches(saved, since)
        total = sum(matches.values())
        if total:
            parts = [f"{n} {kind}" for kind, n in matches.items() if n]
            sample = samples[0] if samples else None
            send_notification(
                saved.user,
                "system",
                f"Saved search '{saved.name}': {', '.join(parts)} new",
                body="New items match your saved search.",
                url="/discovery/search/?q=" + q,
                content_object=sample or saved,
            )
            sent += 1
        filters["last_alerted_at"] = now.isoformat()
        saved.filters = filters
        saved.save(update_fields=["filters", "updated_at"])
    return sent
