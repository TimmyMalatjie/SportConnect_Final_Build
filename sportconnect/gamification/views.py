from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import BadgeForm, LeaderboardForm, LevelDefinitionForm
from .models import (
    Badge,
    BadgeAward,
    Leaderboard,
    LeaderboardEntry,
    LevelDefinition,
    PointsEntry,
    UserStreak,
)
from core.view_mixins import OwnerScopedQuerysetMixin, apply_search

from .services import level_progress, points_total


def _leaderboard_sport_choices():
    from taxonomy.models import Sport

    return Sport.objects.order_by("name")


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class BadgeListView(LoginRequiredMixin, ListView):
    model = Badge
    paginate_by = 50
    context_object_name = "badge_list"

    def get_queryset(self):
        return apply_search(
            Badge.objects.select_related("icon_asset").annotate(
                award_count=Count("awards")
            ).order_by("name"),
            self.request,
            ["name", "description", "criterion"],
        )


class BadgeDetailView(LoginRequiredMixin, DetailView):
    model = Badge
    slug_field = "slug"
    slug_url_kwarg = "slug"
    context_object_name = "badge"

    def get_queryset(self):
        return Badge.objects.select_related("icon_asset").annotate(
            award_count=Count("awards")
        )


class BadgeCreateView(StaffRequiredMixin, CreateView):
    model = Badge
    form_class = BadgeForm
    template_name = "gamification/badge_form.html"

    def get_success_url(self):
        return reverse("gamification:badge_detail", kwargs={"slug": self.object.slug})


class BadgeUpdateView(StaffRequiredMixin, UpdateView):
    model = Badge
    form_class = BadgeForm
    template_name = "gamification/badge_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_success_url(self):
        return reverse("gamification:badge_detail", kwargs={"slug": self.object.slug})


class BadgeDeleteView(StaffRequiredMixin, DeleteView):
    model = Badge
    template_name = "gamification/badge_confirm_delete.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("gamification:badge_list")


class MyBadgeListView(LoginRequiredMixin, ListView):
    model = BadgeAward
    paginate_by = 50
    context_object_name = "badgeaward_list"
    template_name = "gamification/badgeaward_list.html"

    def get_queryset(self):
        return apply_search(
            BadgeAward.objects.filter(user=self.request.user).select_related("badge"),
            self.request,
            ["badge__name", "reason"],
        )


class LeaderboardListView(LoginRequiredMixin, ListView):
    model = Leaderboard
    paginate_by = 50
    context_object_name = "leaderboard_list"

    def get_queryset(self):
        return apply_search(
            Leaderboard.objects.annotate(entry_count=Count("entries")).order_by(
                "name"
            ),
            self.request,
            ["name", "scope"],
        )


class LeaderboardDetailView(LoginRequiredMixin, DetailView):
    model = Leaderboard
    slug_field = "slug"
    slug_url_kwarg = "slug"
    context_object_name = "leaderboard"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        entries = LeaderboardEntry.objects.filter(
            leaderboard=self.object
        ).select_related("user", "user__profile", "user__profile__athlete_profile")

        sport = self.request.GET.get("sport", "").strip()
        region = self.request.GET.get("region", "").strip()
        age_bracket = self.request.GET.get("age_bracket", "").strip()
        q = self.request.GET.get("q", "").strip()

        if sport.isdigit():
            entries = entries.filter(
                user__profile__athlete_profile__sport_id=int(sport)
            )
        if region:
            entries = entries.filter(user__profile__location__icontains=region)
        if age_bracket:
            from datetime import date

            today = date.today()

            def years_ago(years):
                try:
                    return today.replace(year=today.year - years)
                except ValueError:
                    return today.replace(year=today.year - years, day=28)

            brackets = {
                "u18": {"gte": years_ago(18)},
                "18-24": {"gte": years_ago(25), "lt": years_ago(18)},
                "25-34": {"gte": years_ago(35), "lt": years_ago(25)},
                "35-44": {"gte": years_ago(45), "lt": years_ago(35)},
                "45plus": {"lt": years_ago(45)},
            }
            bracket = brackets.get(age_bracket)
            if bracket:
                birth_filter = Q()
                if "gte" in bracket:
                    birth_filter &= Q(user__profile__birth_date__gte=bracket["gte"])
                if "lt" in bracket:
                    birth_filter &= Q(user__profile__birth_date__lt=bracket["lt"])
                entries = entries.filter(birth_filter)
        if q:
            entries = entries.filter(
                Q(user__username__icontains=q)
                | Q(user__first_name__icontains=q)
                | Q(user__last_name__icontains=q)
            )

        entries = entries.order_by(F("rank").asc(nulls_last=True), "-score")
        page = Paginator(entries, 50).get_page(self.request.GET.get("page"))
        context["leaderboard_entries"] = page.object_list
        context["page_obj"] = page
        context["paginator"] = page.paginator
        context["is_paginated"] = page.has_other_pages()
        context["entry_count"] = page.paginator.count
        context["my_entry"] = entries.filter(user=self.request.user).first()
        context["filter_sport"] = sport
        context["filter_region"] = region
        context["filter_age_bracket"] = age_bracket
        context["filter_q"] = q
        context["sport_choices"] = _leaderboard_sport_choices()
        return context


class LeaderboardCreateView(StaffRequiredMixin, CreateView):
    model = Leaderboard
    form_class = LeaderboardForm
    template_name = "gamification/leaderboard_form.html"

    def get_success_url(self):
        return reverse(
            "gamification:leaderboard_detail",
            kwargs={"slug": self.object.slug},
        )


class LeaderboardUpdateView(StaffRequiredMixin, UpdateView):
    model = Leaderboard
    form_class = LeaderboardForm
    template_name = "gamification/leaderboard_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_success_url(self):
        return reverse(
            "gamification:leaderboard_detail",
            kwargs={"slug": self.object.slug},
        )


class LeaderboardDeleteView(StaffRequiredMixin, DeleteView):
    model = Leaderboard
    template_name = "gamification/leaderboard_confirm_delete.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("gamification:leaderboard_list")


class PointsEntryListView(LoginRequiredMixin, ListView):
    model = PointsEntry
    paginate_by = 50
    context_object_name = "pointsentry_list"

    def get_queryset(self):
        return apply_search(
            PointsEntry.objects.filter(user=self.request.user),
            self.request,
            ["reason"],
        )


class UserStreakListView(LoginRequiredMixin, OwnerScopedQuerysetMixin, ListView):
    model = UserStreak
    owner_field = "user"
    paginate_by = 50
    context_object_name = "userstreak_list"


class LevelDefinitionListView(StaffRequiredMixin, ListView):
    model = LevelDefinition
    paginate_by = 50
    context_object_name = "leveldefinition_list"
    template_name = "gamification/leveldefinition_list.html"


class LevelDefinitionCreateView(StaffRequiredMixin, CreateView):
    model = LevelDefinition
    form_class = LevelDefinitionForm
    template_name = "gamification/leveldefinition_form.html"
    success_url = reverse_lazy("gamification:leveldefinition_list")


class LevelDefinitionUpdateView(StaffRequiredMixin, UpdateView):
    model = LevelDefinition
    form_class = LevelDefinitionForm
    template_name = "gamification/leveldefinition_form.html"
    pk_url_kwarg = "pk"
    success_url = reverse_lazy("gamification:leveldefinition_list")


class LevelDefinitionDeleteView(StaffRequiredMixin, DeleteView):
    model = LevelDefinition
    template_name = "gamification/leveldefinition_confirm_delete.html"
    pk_url_kwarg = "pk"
    success_url = reverse_lazy("gamification:leveldefinition_list")


class ProgressView(LoginRequiredMixin, ListView):
    """Personal gamification dashboard: level, points, streaks, badges."""

    model = PointsEntry
    paginate_by = 20
    context_object_name = "pointsentry_list"
    template_name = "gamification/progress.html"

    def get_queryset(self):
        return apply_search(
            PointsEntry.objects.filter(user=self.request.user),
            self.request,
            ["reason"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["progress"] = level_progress(self.request.user)
        context["badge_count"] = BadgeAward.objects.filter(
            user=self.request.user
        ).count()
        context["streak"] = UserStreak.objects.filter(
            user=self.request.user
        ).first()
        context["recent_badges"] = BadgeAward.objects.filter(
            user=self.request.user
        ).select_related("badge").order_by("-created_at")[:6]
        return context


badge_list = BadgeListView.as_view()
badge_detail = BadgeDetailView.as_view()
badge_create = BadgeCreateView.as_view()
badge_update = BadgeUpdateView.as_view()
badge_delete = BadgeDeleteView.as_view()
my_badges = MyBadgeListView.as_view()
leaderboard_list = LeaderboardListView.as_view()
leaderboard_detail = LeaderboardDetailView.as_view()
leaderboard_create = LeaderboardCreateView.as_view()
leaderboard_update = LeaderboardUpdateView.as_view()
leaderboard_delete = LeaderboardDeleteView.as_view()
pointsentry_list = PointsEntryListView.as_view()
userstreak_list = UserStreakListView.as_view()
leveldefinition_list = LevelDefinitionListView.as_view()
leveldefinition_create = LevelDefinitionCreateView.as_view()
leveldefinition_update = LevelDefinitionUpdateView.as_view()
leveldefinition_delete = LevelDefinitionDeleteView.as_view()
progress = ProgressView.as_view()
