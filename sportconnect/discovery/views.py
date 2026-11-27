from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import redirect, render
from django.views.generic import DeleteView, DetailView, ListView, TemplateView, UpdateView

from core.view_mixins import OwnerScopedQuerysetMixin

from .forms import FeedPreferenceForm, SavedSearchForm, SearchForm
from .models import SavedSearch, SearchQueryLog
from .selectors import feed_for_user, list_suggested_profiles_for_user
from .services import generate_recommendations_for_user, get_or_create_feed_preference


def _ranked(queryset, vector_fields, q):
    """Order a text-filtered queryset by relevance.

    Uses Postgres full-text ranking (ts_rank) when available; other
    backends fall back to most-recent-first. Filtering is unchanged —
    this only reorders, so no icontains match is ever dropped.
    """
    if not q:
        return queryset
    from django.db import connection

    if connection.vendor == "postgresql":
        from django.contrib.postgres.search import (
            SearchQuery,
            SearchRank,
            SearchVector,
        )

        return queryset.annotate(
            _rank=SearchRank(
                SearchVector(*vector_fields),
                SearchQuery(q, search_type="websearch"),
            )
        ).order_by("-_rank", "-created_at")
    return queryset.order_by("-created_at")


def _run_search(cleaned, user):
    """
    Multi-dimensional search. Returns a dict keyed by result category.
    Each value is a (queryset-or-list, total_count) tuple.
    """
    q = cleaned.get("q", "").strip()
    category = cleaned.get("category", "")
    sport = cleaned.get("sport")
    location = cleaned.get("location")
    metric_name = cleaned.get("metric_name", "").strip()
    metric_op = cleaned.get("metric_op", "lte")
    metric_value = cleaned.get("metric_value")
    interest = cleaned.get("interest")

    results = {}
    from taxonomy.models import Interest

    matching_interests = Interest.objects.filter(
        Q(name__icontains=q) | Q(description__icontains=q)
    )
    if interest:
        matching_interests = Interest.objects.filter(pk=interest.pk)
    if not category or category == "interests":
        results["interests"] = matching_interests.order_by(
            "category", "name"
        )[:20]

    matching_interest_ids = list(
        matching_interests.values_list("pk", flat=True)[:50]
    )
    if matching_interest_ids:
        from posts.models import Post
        from events.models import Event
        from communities.models import Community

        interest_posts = Post.objects.published().filter(
            interests__in=matching_interest_ids
        )
        interest_events = Event.objects.filter(
            status=Event.Status.PUBLISHED, interests__in=matching_interest_ids
        )
        interest_communities = Community.objects.filter(
            interests__in=matching_interest_ids
        )
        if user.is_authenticated:
            interest_posts = interest_posts.visible_to(user)
            interest_events = interest_events.visible_to(user)
            interest_communities = interest_communities.visible_to(user)
        else:
            interest_posts = interest_posts.filter(
                visibility=Post.Visibility.PUBLIC
            )
            interest_events = interest_events.filter(
                visibility=Event.Visibility.PUBLIC
            )
            interest_communities = interest_communities.filter(
                visibility=Community.Visibility.PUBLIC
            )
        results["interest_posts"] = interest_posts.distinct().select_related(
            "author"
        )[:20]
        results["interest_events"] = interest_events.distinct().select_related(
            "organizer"
        )[:20]
        results["interest_communities"] = interest_communities.distinct()[:20]

    # ── People ────────────────────────────────────────────────────────────────
    if not category or category == "users":
        from django.contrib.auth import get_user_model
        from profiles.models import Profile
        User = get_user_model()
        qs = Profile.objects.select_related("user", "athlete_profile__sport").filter(
            Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(user__username__icontains=q)
            | Q(bio__icontains=q)
            | Q(specializations__name__icontains=q)
        ).distinct()
        if sport:
            qs = qs.filter(athlete_profile__sport=sport)
        if interest:
            qs = qs.filter(user__user_interests__interest=interest)
        if location:
            qs = qs.filter(
                Q(suburb=location) | Q(location__icontains=location.name)
            )
        results["users"] = _ranked(
            qs, ["bio", "location"], q
        )[:20]

    # ── Posts ─────────────────────────────────────────────────────────────
    if not category or category == "posts":
        from posts.models import Post

        posts = Post.objects.published().filter(body__icontains=q)
        if user.is_authenticated:
            posts = posts.visible_to(user)
        else:
            posts = posts.filter(visibility=Post.Visibility.PUBLIC)
        results["posts"] = _ranked(posts, ["body"], q).select_related(
            "author"
        )[:20]

    # ── Hashtags & Topics ─────────────────────────────────────────────────────
    if not category or category == "hashtags":
        from taxonomy.models import Hashtag
        qs = Hashtag.objects.filter(name__icontains=q).order_by("name")
        results["hashtags"] = qs[:20]

    # ── Communities ───────────────────────────────────────────────────────────
    if not category or category == "communities":
        from communities.models import Community
        qs = Community.objects.filter(
            Q(name__icontains=q)
            | Q(description__icontains=q)
        ).distinct()
        if sport:
            qs = qs.filter(sport=sport)
        if interest:
            qs = qs.filter(interests=interest)
        results["communities"] = _ranked(
            qs, ["name", "description"], q
        )[:20]

    # ── Events ────────────────────────────────────────────────────────────────
    if not category or category == "events":
        from events.models import Event
        qs = Event.objects.filter(
            Q(title__icontains=q)
            | Q(description__icontains=q)
            | Q(summary__icontains=q)
        ).exclude(status=Event.Status.CANCELLED).distinct()
        if user.is_authenticated:
            qs = qs.visible_to(user)
        else:
            qs = qs.filter(visibility=Event.Visibility.PUBLIC)
        if interest:
            qs = qs.filter(interests=interest)
        if location:
            qs = qs.filter(
                Q(venue__suburb=location)
                | Q(venue__suburb__name__iexact=location.name)
            )
        ranked = _ranked(qs, ["title", "description", "summary"], q)
        if q:
            results["events"] = ranked[:20]
        else:
            results["events"] = qs.order_by("starts_at")[:20]

    # ── Performance metrics ───────────────────────────────────────────────────
    if not category or category == "performance":
        if metric_name and metric_value is not None:
            from athletes.models import PersonalRecord
            op_map = {"lte": "value__lte", "gte": "value__gte", "exact": "value"}
            op_field = op_map.get(metric_op, "value__lte")
            qs = PersonalRecord.objects.select_related(
                "profile__user", "profile", "metric_type"
            ).filter(
                metric_type__name__icontains=metric_name,
                **{op_field: metric_value},
            )
            if location:
                qs = qs.filter(
                    Q(profile__suburb=location)
                    | Q(profile__location__icontains=location.name)
                )
            if sport:
                qs = qs.filter(profile__athlete_profile__sport=sport)
            results["performance"] = qs.order_by("value")[:20]
        elif q and not metric_name:
            # fallback: search by metric type name using q
            from athletes.models import PersonalRecord
            qs = PersonalRecord.objects.select_related(
                "profile__user", "profile", "metric_type"
            ).filter(metric_type__name__icontains=q)
            if location:
                qs = qs.filter(
                    Q(profile__suburb=location)
                    | Q(profile__location__icontains=location.name)
                )
            results["performance"] = qs.order_by("value")[:20]

    return results


class SearchView(TemplateView):
    template_name = "discovery/search.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = SearchForm(self.request.GET or None)
        context["form"] = form
        context["results"] = {}
        context["total_count"] = 0
        if form.is_valid():
            results = _run_search(form.cleaned_data, self.request.user)
            from profiles.location_privacy import mark_profile_location_visibility

            location_search = bool(form.cleaned_data.get("location"))
            if "users" in results:
                profiles = mark_profile_location_visibility(
                    results["users"], self.request.user
                )
                results["users"] = (
                    [profile for profile in profiles if profile.show_location]
                    if location_search
                    else profiles
                )
            if "performance" in results:
                records = list(results["performance"])
                mark_profile_location_visibility(
                    [record.profile for record in records], self.request.user
                )
                results["performance"] = (
                    [
                        record for record in records
                        if record.profile.show_location
                    ]
                    if location_search
                    else records
                )
            context["results"] = results
            context["total_count"] = sum(
                len(v) for v in context["results"].values()
            )
            if self.request.user.is_authenticated:
                SearchQueryLog.objects.create(
                    user=self.request.user,
                    query=form.cleaned_data["q"],
                    result_count=context["total_count"],
                )
        return context


class FeedView(LoginRequiredMixin, TemplateView):
    template_name = "discovery/feed.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from posts.models import Post
        from events.models import Event
        from .forms import FeedFilterForm
        from .services import build_algorithm_feed

        user = self.request.user
        pref = get_or_create_feed_preference(user)

        filter_form = FeedFilterForm(self.request.GET or None)
        sport_id = None
        interest_id = None
        content_type_filter = ""
        topic = ""
        suburb = None
        if filter_form.is_valid():
            sport_id = filter_form.cleaned_data.get("sport")
            sport_id = sport_id.pk if sport_id else None
            selected_interest = filter_form.cleaned_data.get("interest")
            interest_id = selected_interest.pk if selected_interest else None
            content_type_filter = filter_form.cleaned_data.get("content_type_filter", "")
            topic = filter_form.cleaned_data.get("topic", "")
            suburb = filter_form.cleaned_data.get("suburb")

        algo_feed = build_algorithm_feed(
            user,
            sport_id=sport_id,
            interest_id=interest_id,
            content_type_filter=content_type_filter,
            topic=topic,
            suburb=suburb,
        )

        context["filter_form"] = filter_form
        context["algo_feed"] = algo_feed
        context["post_types"] = Post.PostType.choices
        from posts.selectors import attach_feed_context

        feed_posts = [
            item["object"]
            for bucket in algo_feed.values()
            for item in bucket
            if item["kind"] == "post"
        ]
        context["feed_ctx"] = attach_feed_context(feed_posts, user)
        try:
            from analytics.services import record_impression
            from discovery.scoring import iter_feed_items

            impression_kinds = {"post", "event", "challenge", "article", "announcement"}
            for _bucket, item in iter_feed_items(algo_feed):
                if item["kind"] not in impression_kinds:
                    continue
                record_impression(item["object"], user=user, surface="feed")
        except Exception:
            pass
        context["recommendations"] = feed_for_user(user)
        context["suggested_profiles"] = list_suggested_profiles_for_user(user)
        context["preference"] = pref
        from taxonomy.models import UserInterest

        interest_ids = UserInterest.objects.filter(user=user).values_list(
            "interest_id", flat=True
        )
        from communities.models import Community, CommunityMembership

        communities = Community.objects.visible_to(user)
        if interest_ids:
            communities = communities.filter(interests__in=interest_ids)
        else:
            communities = communities.none()
        member_ids = CommunityMembership.objects.filter(
            user=user, status=CommunityMembership.Status.ACTIVE
        ).values_list("community_id", flat=True)
        context["recommended_communities"] = (
            communities.exclude(pk__in=member_ids)
            .distinct()
            .order_by("name")[:5]
        )
        context["upcoming_events"] = (
            Event.objects.visible_to(user).filter(status=Event.Status.PUBLISHED)
            .select_related("organizer")
            .order_by("starts_at")[:4]
        )
        return context


class ExploreView(TemplateView):
    """Discovery page surfacing trending content across the platform."""

    template_name = "discovery/explore.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        from posts.models import Post
        from events.models import Event
        from communities.models import Community
        from taxonomy.models import Hashtag
        from django.db.models import Count

        context["trending_posts"] = (
            Post.objects.published()
            .visible_to(user)
            .select_related("author")
            .order_by("-reaction_count", "-comment_count", "-created_at")[:12]
        )
        context["upcoming_events"] = (
            Event.objects.visible_to(user)
            .filter(status=Event.Status.PUBLISHED)
            .select_related("organizer")
            .order_by("starts_at")[:8]
        )
        context["communities"] = (
            Community.objects.visible_to(user)
            .select_related("city", "province")
            .order_by("name")[:8]
        )
        context["trending_hashtags"] = (
            Hashtag.objects.annotate(post_count=Count("posts"))
            .order_by("-post_count", "name")[:20]
        )
        if user.is_authenticated:
            context["suggested_profiles"] = list_suggested_profiles_for_user(user)[:6]
        return context


class SavedSearchListView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = SavedSearch
    owner_field = "user"
    paginate_by = 20
    context_object_name = "savedsearch_list"

    def get_queryset(self):
        queryset = super().get_queryset()
        q = self.request.GET.get("q", "").strip()
        if q:
            queryset = queryset.filter(name__icontains=q)
        return queryset


@login_required
def savedsearch_save(request):
    if request.method == "POST":
        form = SavedSearchForm(request.POST)
        if form.is_valid():
            saved = form.save(commit=False)
            saved.user = request.user
            saved.save()
            messages.success(request, "Saved search created.")
    return redirect("discovery:savedsearch_list")


@login_required
def feed_preferences(request):
    pref = get_or_create_feed_preference(request.user)
    if request.method == "POST":
        form = FeedPreferenceForm(request.POST, instance=pref)
        if form.is_valid():
            form.save()
            messages.success(request, "Feed preferences saved.")
            return redirect("discovery:feed")
    else:
        form = FeedPreferenceForm(instance=pref)
    return render(request, "discovery/feedpreference_form.html", {"form": form, "preference": pref})


@login_required
def generate_recommendations(request):
    if request.method == "POST":
        generate_recommendations_for_user(request.user)
        messages.success(request, "Recommendations refreshed.")
    return redirect("discovery:feed")


class SavedSearchDetailView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DetailView):
    model = SavedSearch
    owner_field = "user"
    context_object_name = "savedsearch"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from urllib.parse import urlencode

        from django.urls import reverse

        filters = self.object.filters if isinstance(self.object.filters, dict) else {}
        params = {"q": self.object.query}
        params.update(
            {k: v for k, v in filters.items() if v not in (None, "")}
        )
        context["search_url"] = (
            f"{reverse('discovery:search')}?{urlencode(params)}"
        )
        filter_items = []
        for key, value in filters.items():
            if value in (None, ""):
                continue
            label = key.replace("_", " ").title()
            display = value
            if key == "interest":
                from taxonomy.models import Interest

                interest = Interest.objects.filter(pk=value).first()
                display = interest.name if interest else value
            elif key == "sport":
                from taxonomy.models import Sport

                sport = Sport.objects.filter(pk=value).first()
                display = sport.name if sport else value
            elif key == "location":
                from locations.models import Suburb

                suburb = Suburb.objects.filter(pk=value).first()
                display = suburb.name if suburb else value
            elif key == "category":
                display = dict(SearchForm.CATEGORY_CHOICES).get(value, value)
            filter_items.append((label, display))
        context["filter_items"] = filter_items
        return context


class SavedSearchUpdateView(LoginRequiredMixin, OwnerScopedQuerysetMixin, UpdateView):
    model = SavedSearch
    owner_field = "user"
    form_class = SavedSearchForm
    context_object_name = "savedsearch"

    def get_success_url(self):
        return self.object.get_absolute_url()


class SavedSearchDeleteView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DeleteView):
    model = SavedSearch
    owner_field = "user"
    context_object_name = "savedsearch"

    def get_success_url(self):
        from django.urls import reverse
        return reverse("discovery:savedsearch_list")


search = SearchView.as_view()
explore = ExploreView.as_view()
feed = FeedView.as_view()
savedsearch_list = SavedSearchListView.as_view()
savedsearch_detail = SavedSearchDetailView.as_view()
savedsearch_update = SavedSearchUpdateView.as_view()
savedsearch_delete = SavedSearchDeleteView.as_view()
