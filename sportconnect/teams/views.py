from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.permissions import is_staff_or_owner
from core.view_mixins import ObjectPermissionMixin, apply_search, status_tab_context

from .forms import (
    FixtureForm,
    SeasonForm,
    TeamForm,
    TeamAnnouncementForm,
    TeamDocumentForm,
    TeamDocumentUpdateForm,
    TeamMembershipForm,
    TeamTrainingSessionForm,
)
from .models import (
    AttendanceRecord,
    Fixture,
    Season,
    Team,
    TeamAnnouncement,
    TeamDocument,
    TeamMembership,
    TeamTrainingSession,
)
from .services import add_member, join_team, leave_team, record_attendance, remove_member


def _can_manage(team, user):
    return is_staff_or_owner(user, team, "manager")


class _TeamManagerRequiredMixin(LoginRequiredMixin, ObjectPermissionMixin):
    """Gate team update/delete on manager rights."""

    def check_object_permission(self, obj):
        return _can_manage(obj, self.request.user)


class _TeamTrainingSessionManagerRequiredMixin(LoginRequiredMixin, ObjectPermissionMixin):
    """Gate session update/delete on rights over the session's team."""

    def check_object_permission(self, obj):
        return _can_manage(obj.team, self.request.user)


class TeamListView(ListView):
    model = Team
    paginate_by = 20

    def get_queryset(self):
        scope = self.request.GET.get("scope", "")
        if scope == "managed":
            base = Team.objects.filter(manager=self.request.user)
        else:
            base = Team.objects.visible_to(self.request.user)
        qs = (
            base
            .select_related("organization", "sport")
            .annotate(
                active_member_count=Count(
                    "memberships",
                    filter=Q(memberships__status=TeamMembership.Status.ACTIVE),
                    distinct=True,
                )
            )
            .order_by("name", "pk")
        )
        return apply_search(
            qs,
            self.request,
            ["name", "description", "sport__name", "organization__name"],
        )


class TeamDetailView(DetailView):
    model = Team

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        from analytics.services import classify_traffic_source, record_impression

        record_impression(
            self.object,
            user=request.user,
            surface="team_detail",
            owner=self.object.manager,
            team=self.object,
            source=classify_traffic_source(
                request.META.get("HTTP_REFERER", ""), request.get_host()
            ),
        )
        return response

    def get_queryset(self):
        return Team.objects.visible_to(self.request.user).select_related(
            "organization", "sport", "manager"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        team = self.object
        context["announcements"] = team.announcements.select_related("author").order_by("-published_at", "-created_at")[:10]
        context["documents"] = team.documents.select_related("document").order_by("position", "title")[:20]
        context["memberships"] = (
            team.memberships.filter(status=TeamMembership.Status.ACTIVE)
            .select_related("user")
            .order_by("user__username")
        )
        squad_metrics = []
        for membership in context["memberships"]:
            try:
                profile = membership.user.profile
                latest = list(
                    profile.performance_metrics.select_related("metric_type")
                    .order_by("-recorded_on")[:3]
                )
            except Exception:
                latest = []
            squad_metrics.append({"membership": membership, "metrics": latest})
        context["squad_metrics"] = squad_metrics
        context["member_count"] = context["memberships"].count()
        context["fixtures"] = Fixture.objects.filter(
            Q(home_team=team) | Q(away_team=team)
        ).select_related("home_team", "away_team", "venue", "season")[:10]
        context["sessions"] = team.training_sessions.select_related("venue", "coach")[:10]
        context["home_venue"] = team.home_venue
        context["can_manage"] = _can_manage(team, self.request.user)
        all_members = list(context["memberships"])
        context["staff"] = [m for m in all_members if m.role in (TeamMembership.Role.COACH, TeamMembership.Role.MANAGER)]
        context["players"] = [m for m in all_members if m.role not in (TeamMembership.Role.COACH, TeamMembership.Role.MANAGER)]
        context["current_season"] = team.seasons.filter(is_current=True).first() or team.seasons.first()
        # Standings from completed fixtures
        played = Fixture.objects.filter(
            Q(home_team=team) | Q(away_team=team),
            status=Fixture.Status.COMPLETED,
            home_score__isnull=False,
            away_score__isnull=False,
        )
        wins = draws = losses = gf = ga = 0
        for f in played:
            if f.home_team_id == team.pk:
                hs, as_ = f.home_score, f.away_score
            else:
                hs, as_ = f.away_score, f.home_score
            gf += hs
            ga += as_
            if hs > as_:
                wins += 1
            elif hs == as_:
                draws += 1
            else:
                losses += 1
        context["standings"] = {
            "played": played.count(), "wins": wins, "draws": draws,
            "losses": losses, "gf": gf, "ga": ga,
            "points": wins * 3 + draws,
        }
        try:
            from recruitment.models import RecruitmentPost
            context["recruitment_posts"] = RecruitmentPost.objects.filter(
                team=team, status=RecruitmentPost.Status.ACTIVE
            )[:5]
        except Exception:
            context["recruitment_posts"] = []
        try:
            from marketing.models import Sponsorship
            context["sponsors"] = Sponsorship.objects.filter(
                sponsored_object_type="team", sponsored_object_id=team.pk,
                status=Sponsorship.Status.ACTIVE,
            ).select_related("sponsor")[:10]
        except Exception:
            context["sponsors"] = []
        if self.request.user.is_authenticated:
            context["my_membership"] = team.memberships.filter(user=self.request.user).first()
            from connections.models import Follow
            from connections.services import follow_target, unfollow_target
            from django.contrib.contenttypes.models import ContentType
            ct = ContentType.objects.get_for_model(Team)
            context["is_following"] = Follow.objects.filter(
                user=self.request.user, content_type=ct, object_id=team.pk
            ).exists()
            context["follower_count"] = Follow.objects.filter(
                content_type=ct, object_id=team.pk
            ).count()
            try:
                from verification.models import VerificationRequest
                context["is_verified"] = VerificationRequest.objects.filter(
                    user=team.manager, status="approved"
                ).exists()
            except Exception:
                context["is_verified"] = False
        else:
            context["my_membership"] = None
            context["is_following"] = False
            context["follower_count"] = 0
            context["is_verified"] = False
        return context


@login_required
def team_follow(request, slug):
    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    from connections.services import follow_target
    follow_target(request.user, team)
    messages.success(request, f"You are now following {team.name}.")
    return redirect(team.get_absolute_url())


@login_required
def team_unfollow(request, slug):
    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    from connections.services import unfollow_target
    unfollow_target(request.user, team)
    messages.success(request, f"You unfollowed {team.name}.")
    return redirect(team.get_absolute_url())


class TeamCreateView(LoginRequiredMixin, CreateView):
    model = Team
    form_class = TeamForm

    def form_valid(self, form):
        form.instance.manager = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Team created.")
        return response


class TeamUpdateView(_TeamManagerRequiredMixin, UpdateView):
    model = Team
    form_class = TeamForm
    context_object_name = "team"

    def get_queryset(self):
        return Team.objects.select_related("organization", "sport")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Team updated.")
        return response


class TeamDeleteView(_TeamManagerRequiredMixin, DeleteView):
    model = Team
    context_object_name = "team"
    success_url = reverse_lazy("teams:team_list")

    def get_queryset(self):
        return Team.objects.all()

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Team deleted.")
        return response


@login_required
@require_POST
def team_join(request, slug):
    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    join_team(request.user, team)
    messages.success(request, "Team membership updated.")
    return redirect(team.get_absolute_url())


@login_required
@require_POST
def team_leave(request, slug):
    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    leave_team(request.user, team)
    messages.success(request, "You left the team.")
    return redirect(team.get_absolute_url())


@login_required
def team_manage(request, slug):
    """Team manager console: roster, fixtures, sessions, content, recruitment."""
    from django.utils import timezone

    from recruitment.models import RecruitmentApplication, RecruitmentPost

    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:team_detail", slug=slug)

    now = timezone.now()
    memberships = team.memberships.select_related("user")
    active_members = memberships.filter(status=TeamMembership.Status.ACTIVE)
    pending_members = memberships.filter(status=TeamMembership.Status.PENDING)
    fixtures = (
        Fixture.objects.filter(Q(home_team=team) | Q(away_team=team))
        .select_related("home_team", "away_team", "venue")
        .order_by("starts_at")[:8]
    )
    upcoming_fixtures = fixtures.filter(starts_at__gte=now)
    sessions = (
        team.training_sessions.select_related("venue", "coach")
        .order_by("-starts_at")[:8]
    )
    upcoming_sessions = [s for s in sessions if s.starts_at >= now]
    announcements = team.announcements.select_related("author").order_by(
        "-published_at", "-created_at"
    )[:6]
    documents = team.documents.order_by("position", "title")[:8]
    posts = (
        RecruitmentPost.objects.filter(team=team)
        .annotate(app_count=Count("applications"))
        .order_by("-created_at")[:6]
    )
    pending_applications = RecruitmentApplication.objects.filter(
        post__team=team, status=RecruitmentApplication.Status.SUBMITTED
    ).count()
    from .services import get_or_create_team_conversation

    conversation = get_or_create_team_conversation(team)
    return render(
        request,
        "teams/team_manage.html",
        {
            "team": team,
            "member_counts": {
                status: memberships.filter(status=status).count()
                for status, _ in TeamMembership.Status.choices
            },
            "active_members": active_members[:10],
            "active_member_count": active_members.count(),
            "pending_member_count": pending_members.count(),
            "fixtures": fixtures,
            "upcoming_fixtures": upcoming_fixtures,
            "upcoming_sessions": upcoming_sessions,
            "past_sessions": [s for s in sessions if s.starts_at < now][:4],
            "announcements": announcements,
            "documents": documents,
            "recruitment_posts": posts,
            "pending_applications": pending_applications,
            "team_conversation": conversation,
        },
    )


@login_required
def team_roster(request, slug):
    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    memberships = team.memberships.select_related("user").order_by("status", "user__username")
    can_manage = _can_manage(team, request.user)
    form = TeamMembershipForm()
    if request.method == "POST":
        if not can_manage:
            messages.error(request, "You do not have permission to manage this team.")
            return redirect("teams:team_roster", slug=slug)
        form = TeamMembershipForm(request.POST)
        if form.is_valid():
            membership = form.save(commit=False)
            membership.team = team
            membership.save()
            if membership.status == TeamMembership.Status.ACTIVE:
                Team.objects.filter(pk=team.pk).update(
                    member_count=team.memberships.filter(status=TeamMembership.Status.ACTIVE).count()
                )
            messages.success(request, "Membership saved.")
            return redirect("teams:team_roster", slug=slug)
    return render(
        request,
        "teams/team_roster.html",
        {"team": team, "memberships": memberships, "form": form, "can_manage": can_manage},
    )


@login_required
@require_POST
def team_membership_update(request, slug, pk):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:team_roster", slug=slug)
    membership = get_object_or_404(TeamMembership, pk=pk, team=team)
    action = request.POST.get("action")
    if action == "remove":
        remove_member(membership, actor=request.user)
        Team.objects.filter(pk=team.pk).update(
            member_count=team.memberships.filter(status=TeamMembership.Status.ACTIVE).count()
        )
        messages.success(request, "Member removed.")
    elif action == "activate":
        membership.status = TeamMembership.Status.ACTIVE
        if not membership.joined_on:
            from django.utils import timezone

            membership.joined_on = timezone.localdate()
        membership.save(update_fields=["status", "joined_on", "updated_at"])
        Team.objects.filter(pk=team.pk).update(
            member_count=team.memberships.filter(status=TeamMembership.Status.ACTIVE).count()
        )
        messages.success(request, "Member activated.")
    return redirect("teams:team_roster", slug=slug)


@login_required
def fixture_list(request, slug):
    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    base_qs = Fixture.objects.filter(Q(home_team=team) | Q(away_team=team)).select_related(
        "home_team", "away_team", "venue", "season"
    )
    fixtures = apply_search(
        base_qs, request, ["home_team__name", "away_team__name", "venue__name"]
    )
    status = request.GET.get("status", "")
    if status in Fixture.Status.values:
        fixtures = fixtures.filter(status=status)
    return render(
        request,
        "teams/fixture_list.html",
        {
            "team": team,
            "fixture_list": fixtures,
            "can_manage": _can_manage(team, request.user),
            **status_tab_context(base_qs, status, Fixture.Status.choices),
        },
    )


@login_required
def fixture_create(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:fixture_list", slug=slug)
    if request.method == "POST":
        form = FixtureForm(request.POST)
        if form.is_valid():
            fixture = form.save()
            messages.success(request, "Fixture saved.")
            return redirect("teams:fixture_list", slug=slug)
    else:
        form = FixtureForm(initial={"home_team": team})
    return render(request, "teams/fixture_form.html", {"team": team, "form": form})


@login_required
def fixture_update(request, slug, pk):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:fixture_list", slug=slug)
    fixture = get_object_or_404(Fixture.objects.filter(Q(home_team=team) | Q(away_team=team)), pk=pk)
    if request.method == "POST":
        form = FixtureForm(request.POST, instance=fixture)
        if form.is_valid():
            form.save()
            messages.success(request, "Fixture updated.")
            return redirect("teams:fixture_list", slug=slug)
    else:
        form = FixtureForm(instance=fixture)
    return render(request, "teams/fixture_form.html", {"team": team, "form": form, "fixture": fixture})


class TeamFixtureDeleteView(LoginRequiredMixin, ObjectPermissionMixin, DeleteView):
    model = Fixture
    template_name = "teams/fixture_confirm_delete.html"
    context_object_name = "fixture"

    def get_queryset(self):
        return Fixture.objects.filter(
            Q(home_team__slug=self.kwargs["slug"])
            | Q(away_team__slug=self.kwargs["slug"])
        ).select_related("home_team", "away_team")

    def check_object_permission(self, obj):
        team = get_object_or_404(Team, slug=self.kwargs["slug"])
        return _can_manage(team, self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["team"] = get_object_or_404(Team, slug=self.kwargs["slug"])
        return context

    def get_success_url(self):
        return reverse("teams:fixture_list", kwargs={"slug": self.kwargs["slug"]})

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Fixture deleted.")
        return response


# ── Seasons ──────────────────────────────────────────────────────────────────

@login_required
def season_list(request, slug):
    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    seasons = team.seasons.all()
    return render(
        request,
        "teams/season_list.html",
        {"team": team, "season_list": seasons, "can_manage": _can_manage(team, request.user)},
    )


@login_required
def season_create(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:season_list", slug=slug)
    if request.method == "POST":
        form = SeasonForm(request.POST)
        if form.is_valid():
            season = form.save(commit=False)
            season.team = team
            if season.is_current:
                team.seasons.update(is_current=False)
            season.save()
            messages.success(request, "Season saved.")
            return redirect("teams:season_list", slug=slug)
    else:
        form = SeasonForm()
    return render(request, "teams/season_form.html", {"team": team, "form": form})


@login_required
def season_update(request, slug, pk):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:season_list", slug=slug)
    season = get_object_or_404(Season, pk=pk, team=team)
    if request.method == "POST":
        form = SeasonForm(request.POST, instance=season)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.is_current:
                team.seasons.exclude(pk=updated.pk).update(is_current=False)
            updated.save()
            messages.success(request, "Season updated.")
            return redirect("teams:season_list", slug=slug)
    else:
        form = SeasonForm(instance=season)
    return render(request, "teams/season_form.html", {"team": team, "form": form, "season": season})


@login_required
@require_POST
def season_delete(request, slug, pk):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:season_list", slug=slug)
    season = get_object_or_404(Season, pk=pk, team=team)
    season.delete()
    messages.success(request, "Season deleted.")
    return redirect("teams:season_list", slug=slug)


@login_required
def session_list(request, slug):
    team = get_object_or_404(Team.objects.visible_to(request.user), slug=slug)
    sessions = apply_search(
        team.training_sessions.select_related("venue", "coach"),
        request,
        ["title", "notes", "venue__name"],
    )
    return render(
        request,
        "teams/session_list.html",
        {"team": team, "session_list": sessions, "can_manage": _can_manage(team, request.user)},
    )


@login_required
def session_create(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:session_list", slug=slug)
    if request.method == "POST":
        form = TeamTrainingSessionForm(request.POST)
        if form.is_valid():
            session = form.save(commit=False)
            session.team = team
            if session.coach_id is None and request.user.is_authenticated:
                session.coach = request.user
            session.save()
            messages.success(request, "Training session created.")
            return redirect("teams:session_list", slug=slug)
    else:
        form = TeamTrainingSessionForm()
    return render(request, "teams/session_form.html", {"team": team, "form": form})


class TeamTrainingSessionUpdateView(_TeamTrainingSessionManagerRequiredMixin, UpdateView):
    model = TeamTrainingSession
    form_class = TeamTrainingSessionForm
    template_name = "teams/session_form.html"
    context_object_name = "session"
    pk_url_kwarg = "session_id"

    def get_queryset(self):
        return TeamTrainingSession.objects.filter(
            team__slug=self.kwargs["slug"]
        ).select_related("team", "venue", "coach")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["team"] = self.object.team
        return context

    def get_success_url(self):
        return reverse_lazy(
            "teams:session_list", kwargs={"slug": self.object.team.slug}
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Training session updated.")
        return response


class TeamTrainingSessionDeleteView(_TeamTrainingSessionManagerRequiredMixin, DeleteView):
    model = TeamTrainingSession
    template_name = "teams/session_confirm_delete.html"
    context_object_name = "session"
    pk_url_kwarg = "session_id"

    def get_queryset(self):
        return TeamTrainingSession.objects.filter(
            team__slug=self.kwargs["slug"]
        ).select_related("team")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["team"] = self.object.team
        return context

    def get_success_url(self):
        return reverse_lazy(
            "teams:session_list", kwargs={"slug": self.object.team.slug}
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Training session deleted.")
        return response


@login_required
def attendance_view(request, slug, session_id):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect("teams:session_list", slug=slug)
    session = get_object_or_404(TeamTrainingSession, pk=session_id, team=team)
    members = team.memberships.filter(status=TeamMembership.Status.ACTIVE).select_related("user")
    existing = {r.user_id: r for r in session.attendance_records.all()}
    if request.method == "POST":
        for membership in members:
            status = request.POST.get(f"status_{membership.user_id}")
            if status in AttendanceRecord.Status.values:
                record_attendance(session, membership.user, status)
        messages.success(request, "Attendance saved.")
        return redirect("teams:attendance_view", slug=slug, session_id=session.pk)
    rows = []
    for membership in members:
        record = existing.get(membership.user_id)
        rows.append({"membership": membership, "record": record})
    return render(
        request,
        "teams/attendance_form.html",
        {"team": team, "session": session, "rows": rows, "statuses": AttendanceRecord.Status.choices},
    )


@login_required
@require_POST
def team_announcement_create(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect(team.get_absolute_url())
    form = TeamAnnouncementForm(request.POST)
    if form.is_valid():
        announcement = form.save(commit=False)
        announcement.team = team
        announcement.author = request.user
        if announcement.published_at is None:
            from django.utils import timezone
            announcement.published_at = timezone.now()
        announcement.save()
        messages.success(request, "Team announcement posted.")
    else:
        messages.error(request, "Please correct the announcement.")
    return redirect(team.get_absolute_url())


@login_required
@require_POST
def team_document_create(request, slug):
    team = get_object_or_404(Team, slug=slug)
    if not _can_manage(team, request.user):
        messages.error(request, "Permission denied.")
        return redirect(team.get_absolute_url())
    form = TeamDocumentForm(request.POST, request.FILES)
    if form.is_valid():
        from media.models import MediaAsset
        upload = form.cleaned_data["upload"]
        asset = MediaAsset.objects.create(
            owner=request.user,
            file=upload,
            alt_text=form.cleaned_data["title"],
            mime_type=getattr(upload, "content_type", "") or "",
        )
        TeamDocument.objects.create(
            team=team,
            title=form.cleaned_data["title"],
            document=asset,
            category=form.cleaned_data["category"],
            position=form.cleaned_data["position"] or 0,
        )
        messages.success(request, "Team document uploaded.")
    else:
        messages.error(request, "Please select a file and title.")
    return redirect(team.get_absolute_url())


class _TeamChildManagerMixin(LoginRequiredMixin, ObjectPermissionMixin):
    """Gate child-object management on team manager rights (or authorship)."""

    def _team(self):
        if not hasattr(self, "_team_obj"):
            self._team_obj = get_object_or_404(Team, slug=self.kwargs["slug"])
        return self._team_obj

    def check_object_permission(self, obj):
        if _can_manage(self._team(), self.request.user):
            return True
        return bool(obj and getattr(obj, "author", None) == self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["team"] = self._team()
        return context

    def get_success_url(self):
        return self._team().get_absolute_url()


class TeamAnnouncementUpdateView(_TeamChildManagerMixin, UpdateView):
    model = TeamAnnouncement
    form_class = TeamAnnouncementForm
    template_name = "teams/teamannouncement_form.html"
    context_object_name = "announcement"

    def get_queryset(self):
        return TeamAnnouncement.objects.filter(team__slug=self.kwargs["slug"])

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Announcement updated.")
        return response


class TeamAnnouncementDeleteView(_TeamChildManagerMixin, DeleteView):
    model = TeamAnnouncement
    template_name = "teams/teamannouncement_confirm_delete.html"
    context_object_name = "announcement"

    def get_queryset(self):
        return TeamAnnouncement.objects.filter(team__slug=self.kwargs["slug"])

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Announcement deleted.")
        return response


class TeamDocumentUpdateView(_TeamChildManagerMixin, UpdateView):
    model = TeamDocument
    form_class = TeamDocumentUpdateForm
    template_name = "teams/teamdocument_form.html"
    context_object_name = "document"

    def get_queryset(self):
        return TeamDocument.objects.filter(team__slug=self.kwargs["slug"])

    def check_object_permission(self, obj):
        return _can_manage(self._team(), self.request.user)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Document updated.")
        return response


class TeamDocumentDeleteView(_TeamChildManagerMixin, DeleteView):
    model = TeamDocument
    template_name = "teams/teamdocument_confirm_delete.html"
    context_object_name = "document"

    def get_queryset(self):
        return TeamDocument.objects.filter(team__slug=self.kwargs["slug"])

    def check_object_permission(self, obj):
        return _can_manage(self._team(), self.request.user)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Document deleted.")
        return response


team_list = TeamListView.as_view()
team_detail = TeamDetailView.as_view()
team_create = TeamCreateView.as_view()
team_update = TeamUpdateView.as_view()
team_delete = TeamDeleteView.as_view()
session_update = TeamTrainingSessionUpdateView.as_view()
session_delete = TeamTrainingSessionDeleteView.as_view()
fixture_delete = TeamFixtureDeleteView.as_view()
