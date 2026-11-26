from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView

from core.permissions import is_staff_or_owner
from core.view_mixins import apply_search, status_tab_context

from .filters import CoachingRelationshipFilterSet
from .forms import ClientMilestoneForm, ClientNoteForm, CoachingRelationshipForm, TrainingPlanAssignmentForm
from .models import ClientMilestone, ClientNote, CoachingRelationship, TrainingPlanAssignment
from .services import add_client_milestone, add_client_note, assign_plan, end_relationship, pause_relationship, resume_relationship, start_relationship


class CoachingRelationshipListView(LoginRequiredMixin, ListView):
    model = CoachingRelationship
    paginate_by = 20
    context_object_name = "coachingrelationship_list"

    def get_queryset(self):
        scope = self.request.GET.get("scope", "")
        if scope == "clients":
            queryset = CoachingRelationship.objects.filter(
                coach=self.request.user
            ).select_related("coach", "client")
        elif scope == "as_client":
            queryset = CoachingRelationship.objects.filter(
                client=self.request.user
            ).select_related("coach", "client")
        else:
            queryset = CoachingRelationship.objects.filter(
                Q(coach=self.request.user) | Q(client=self.request.user)
            ).select_related("coach", "client")
        self._base_qs = queryset
        self.filterset = CoachingRelationshipFilterSet(
            self.request.GET or None, queryset=queryset
        )
        return apply_search(
            self.filterset.qs.order_by("-created_at"),
            self.request,
            ["coach__username", "client__username", "goals"],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filterset"] = self.filterset
        context.update(
            status_tab_context(
                self._base_qs,
                self.request.GET.get("status", ""),
                CoachingRelationship.Status.choices,
            )
        )
        context["status_choices"] = CoachingRelationship.Status.choices
        context["focus_choices"] = CoachingRelationship.Focus.choices
        return context


class CoachingRelationshipDetailView(LoginRequiredMixin, DetailView):
    model = CoachingRelationship
    context_object_name = "relationship"

    def get_queryset(self):
        return CoachingRelationship.objects.filter(
            Q(coach=self.request.user) | Q(client=self.request.user)
        ).select_related("coach", "client")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        rel = self.object
        context["notes"] = rel.client_notes.select_related("author")[:20]
        context["milestones"] = rel.milestones.all()[:20]
        context["plan_assignments"] = rel.plan_assignments.select_related("plan")[:20]
        context["can_manage"] = is_staff_or_owner(self.request.user, rel, "coach")
        context["note_form"] = ClientNoteForm()
        context["milestone_form"] = ClientMilestoneForm()
        context["assignment_form"] = TrainingPlanAssignmentForm()
        try:
            profile = rel.client.profile
        except Exception:
            profile = None
        if profile:
            context["client_profile"] = profile
            context["client_metrics"] = profile.performance_metrics.select_related(
                "metric_type"
            ).order_by("-recorded_on")[:12]
            context["client_load"] = profile.training_load_snapshots.order_by(
                "-recorded_on"
            )[:12]
            context["client_records"] = profile.personal_records.select_related(
                "metric_type"
            ).order_by("-achieved_on")[:12]
        return context


@login_required
def coachingrelationship_create(request):
    if request.method == "POST":
        form = CoachingRelationshipForm(request.POST)
        if form.is_valid():
            rel = form.save(commit=False)
            rel.coach = request.user
            if not rel.started_on:
                from django.utils import timezone
                rel.started_on = timezone.localdate()
            rel.save()
            messages.success(request, "Coaching relationship created.")
            return redirect("coaching:coachingrelationship_detail", pk=rel.pk)
    else:
        form = CoachingRelationshipForm()
    return render(request, "coaching/coachingrelationship_form.html", {"form": form})


@login_required
def professional_dashboard(request):
    from django.contrib.contenttypes.models import ContentType
    from django.db.models import Avg, Count

    from analytics.models import ContentImpression, ProfileViewEvent, TrafficSource
    from connections.models import Follow
    relationships = CoachingRelationship.objects.filter(
        Q(coach=request.user) | Q(client=request.user)
    ).select_related("coach", "client").order_by("-updated_at")
    managed = relationships.filter(coach=request.user)
    active_clients = managed.filter(status=CoachingRelationship.Status.ACTIVE)

    client_status = request.GET.get("client_status", "")
    if client_status in CoachingRelationship.Status.values:
        managed = managed.filter(status=client_status)

    from bookings.models import Booking
    from education.models import Article
    from payments.models import Payment
    from profiles.models import Profile
    from reputation.models import Endorsement, Review, Testimonial
    from posts.models import Post
    from training.models import TrainingPlan
    from videos.models import LiveStream, Video

    client_ids = managed.values_list("client_id", flat=True).distinct()
    client_profiles = Profile.objects.filter(user_id__in=client_ids).select_related(
        "user"
    )
    upcoming_sessions = Booking.objects.filter(
        Q(service__owner=request.user) | Q(owner=request.user),
        starts_at__gte=timezone.now(),
    ).select_related("service", "owner").order_by("starts_at")[:12]
    assignments = TrainingPlanAssignment.objects.filter(
        relationship__coach=request.user
    ).select_related("relationship", "plan").order_by("-created_at")[:12]
    payments = Payment.objects.filter(payee=request.user).order_by("-created_at")[:12]
    from django.db.models import Sum

    from marketing.models import RevenueShare
    from payments.models import Payout

    earnings_totals = Payment.objects.filter(
        payee=request.user, status=Payment.Status.PAID
    ).aggregate(total=Sum("amount"))["total"] or 0
    payout_pending = Payout.objects.filter(
        payee=request.user, status=Payout.Status.PENDING
    ).aggregate(total=Sum("amount"))["total"] or 0
    payout_paid = Payout.objects.filter(
        payee=request.user, status=Payout.Status.PAID
    ).aggregate(total=Sum("amount"))["total"] or 0
    revenue_shares_total = RevenueShare.objects.filter(
        owner=request.user
    ).exclude(status=RevenueShare.Status.CANCELLED).aggregate(
        total=Sum("amount")
    )["total"] or 0
    articles = Article.objects.filter(author=request.user).order_by("-created_at")[:12]
    videos = Video.objects.filter(uploader=request.user).order_by("-created_at")[:12]
    livestreams = LiveStream.objects.filter(host=request.user).order_by("-scheduled_at")[:12]
    testimonials = Testimonial.objects.filter(subject=request.user).select_related("author")[:12]
    endorsements = Endorsement.objects.filter(endorsee=request.user).select_related("endorser")[:12]
    templates = TrainingPlan.objects.filter(
        profile__user=request.user,
        is_template=True,
    ).order_by("-updated_at")[:12]
    user_type = ContentType.objects.get_for_model(request.user)
    follower_rows = Follow.objects.filter(
        content_type=user_type, object_id=request.user.pk
    ).select_related("user").order_by("-created_at")
    reviews = Review.objects.filter(reviewee=request.user).select_related(
        "reviewer", "response"
    ).order_by("-created_at")
    review_summary = reviews.filter(is_published=True).aggregate(
        average=Avg("rating"), count=Count("pk")
    )
    profile = Profile.objects.filter(user=request.user).first()
    search_profile_views = (
        ProfileViewEvent.objects.filter(
            profile=profile, source=TrafficSource.SEARCH
        ).count()
        if profile
        else 0
    )
    search_content_impressions = ContentImpression.objects.filter(
        owner=request.user, source=TrafficSource.SEARCH
    ).count()
    public_posts = Post.objects.filter(
        author=request.user,
        status=Post.Status.PUBLISHED,
        visibility=Post.Visibility.PUBLIC,
    )
    seo_optimized_posts = public_posts.filter(
        meta_title__gt="", meta_description__gt=""
    ).count()
    profile_seo_complete = bool(
        profile
        and (profile.meta_title or request.user.get_full_name() or request.user.username)
        and (profile.meta_description or profile.bio)
    )

    import json
    from datetime import timedelta

    from django.core.serializers.json import DjangoJSONEncoder
    from django.db.models.functions import TruncWeek

    provider_bookings = Booking.objects.filter(service__owner=request.user)
    booking_status_labels = dict(Booking.Status.choices)
    booking_status = [
        {
            "status": row["status"],
            "label": booking_status_labels.get(row["status"], row["status"]),
            "total": row["total"],
        }
        for row in provider_bookings.values("status")
        .annotate(total=Count("pk"))
        .order_by("-total")
    ]
    week_start = (timezone.now() - timedelta(weeks=7)).date()
    week_start = week_start - timedelta(days=week_start.weekday())
    weekly_counts = {
        row["week"].date(): row["total"]
        for row in provider_bookings.filter(
            starts_at__gte=timezone.now() - timedelta(weeks=8)
        )
        .annotate(week=TruncWeek("starts_at"))
        .values("week")
        .annotate(total=Count("pk"))
    }
    weekly_bookings = [
        {
            "week": (week_start + timedelta(weeks=i)).isoformat(),
            "total": weekly_counts.get(week_start + timedelta(weeks=i), 0),
        }
        for i in range(8)
    ]
    chart_data = json.dumps(
        {
            "booking_status": booking_status,
            "weekly_bookings": weekly_bookings,
        },
        cls=DjangoJSONEncoder,
    )

    return render(
        request,
        "coaching/professional_dashboard.html",
        {
            "relationships": relationships,
            "managed": managed,
            "active_clients": active_clients,
            "client_profiles": client_profiles,
            "upcoming_sessions": upcoming_sessions,
            "assignments": assignments,
            "payments": payments,
            "client_status": client_status,
            "client_status_choices": CoachingRelationship.Status.choices,
            "earnings_totals": earnings_totals,
            "payout_pending": payout_pending,
            "payout_paid": payout_paid,
            "revenue_shares_total": revenue_shares_total,
            "articles": articles,
            "videos": videos,
            "livestreams": livestreams,
            "templates": templates,
            "testimonials": testimonials,
            "endorsements": endorsements,
            "followers": follower_rows[:12],
            "follower_count": follower_rows.count(),
            "reviews": reviews[:12],
            "review_summary": review_summary,
            "search_profile_views": search_profile_views,
            "search_content_impressions": search_content_impressions,
            "seo_optimized_posts": seo_optimized_posts,
            "public_post_count": public_posts.count(),
            "profile_seo_complete": profile_seo_complete,
            "chart_data": chart_data,
        },
    )


@login_required
def coachingrelationship_update(request, pk):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    if not is_staff_or_owner(request.user, rel, "coach"):
        messages.error(request, "Permission denied.")
        return redirect("coaching:coachingrelationship_detail", pk=pk)
    if request.method == "POST":
        form = CoachingRelationshipForm(request.POST, instance=rel)
        if form.is_valid():
            form.save()
            messages.success(request, "Relationship updated.")
            return redirect("coaching:coachingrelationship_detail", pk=pk)
    else:
        form = CoachingRelationshipForm(instance=rel)
    return render(request, "coaching/coachingrelationship_form.html", {"form": form, "relationship": rel})


@login_required
def coachingrelationship_pause(request, pk):
    rel = get_object_or_404(CoachingRelationship, pk=pk, coach=request.user)
    if request.method == "POST":
        pause_relationship(rel)
        messages.success(request, "Relationship paused.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


@login_required
def coachingrelationship_resume(request, pk):
    rel = get_object_or_404(CoachingRelationship, pk=pk, coach=request.user)
    if request.method == "POST":
        resume_relationship(rel)
        messages.success(request, "Relationship resumed.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


@login_required
def coachingrelationship_end(request, pk):
    rel = get_object_or_404(CoachingRelationship, pk=pk, coach=request.user)
    if request.method == "POST":
        end_relationship(rel)
        messages.success(request, "Relationship ended.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


@login_required
def clientnote_create(request, pk):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    if not is_staff_or_owner(request.user, rel, "coach"):
        messages.error(request, "Permission denied.")
        return redirect("coaching:coachingrelationship_detail", pk=pk)
    if request.method == "POST":
        form = ClientNoteForm(request.POST)
        if form.is_valid():
            add_client_note(rel, request.user, form.cleaned_data["body"], form.cleaned_data.get("is_private", True))
            messages.success(request, "Note added.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


@login_required
def clientmilestone_create(request, pk):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    if not is_staff_or_owner(request.user, rel, "coach"):
        messages.error(request, "Permission denied.")
        return redirect("coaching:coachingrelationship_detail", pk=pk)
    if request.method == "POST":
        form = ClientMilestoneForm(request.POST)
        if form.is_valid():
            m = form.save(commit=False)
            m.relationship = rel
            m.save()
            if m.achieved:
                from posts.models import Post
                Post.objects.create(
                    author=request.user,
                    body=f"Celebrating {rel.client.get_full_name() or rel.client.username}: {m.title}",
                    post_type=Post.PostType.ACHIEVEMENT,
                    status=Post.Status.PUBLISHED,
                    published_at=timezone.now(),
                    visibility="public",
                )
            messages.success(request, "Milestone added.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


@login_required
def trainingplanassignment_create(request, pk):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    if not is_staff_or_owner(request.user, rel, "coach"):
        messages.error(request, "Permission denied.")
        return redirect("coaching:coachingrelationship_detail", pk=pk)
    if request.method == "POST":
        form = TrainingPlanAssignmentForm(request.POST)
        if form.is_valid():
            assign_plan(rel, form.cleaned_data["plan"], due_on=form.cleaned_data.get("due_on"))
            messages.success(request, "Training plan assigned.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


def _can_manage_relationship(request, rel):
    return is_staff_or_owner(request.user, rel, "coach")


def _get_note(request, rel, note_id):
    note = get_object_or_404(ClientNote, pk=note_id, relationship=rel)
    if not (_can_manage_relationship(request, rel) or note.author == request.user):
        messages.error(request, "Permission denied.")
        return None
    return note


@login_required
def clientnote_update(request, pk, note_id):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    note = _get_note(request, rel, note_id)
    if note is None:
        return redirect("coaching:coachingrelationship_detail", pk=pk)
    if request.method == "POST":
        form = ClientNoteForm(request.POST, instance=note)
        if form.is_valid():
            form.save()
            messages.success(request, "Note updated.")
            return redirect("coaching:coachingrelationship_detail", pk=pk)
    else:
        form = ClientNoteForm(instance=note)
    return render(
        request,
        "coaching/clientnote_form.html",
        {"form": form, "relationship": rel, "note": note},
    )


@login_required
@require_POST
def clientnote_delete(request, pk, note_id):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    note = _get_note(request, rel, note_id)
    if note is not None:
        note.delete()
        messages.success(request, "Note deleted.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


def _get_milestone(request, rel, mid_id):
    milestone = get_object_or_404(ClientMilestone, pk=mid_id, relationship=rel)
    if not _can_manage_relationship(request, rel):
        messages.error(request, "Permission denied.")
        return None
    return milestone


@login_required
def clientmilestone_update(request, pk, mid_id):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    milestone = _get_milestone(request, rel, mid_id)
    if milestone is None:
        return redirect("coaching:coachingrelationship_detail", pk=pk)
    if request.method == "POST":
        form = ClientMilestoneForm(request.POST, instance=milestone)
        if form.is_valid():
            form.save()
            messages.success(request, "Milestone updated.")
            return redirect("coaching:coachingrelationship_detail", pk=pk)
    else:
        form = ClientMilestoneForm(instance=milestone)
    return render(
        request,
        "coaching/clientmilestone_form.html",
        {"form": form, "relationship": rel, "milestone": milestone},
    )


@login_required
@require_POST
def clientmilestone_delete(request, pk, mid_id):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    milestone = _get_milestone(request, rel, mid_id)
    if milestone is not None:
        milestone.delete()
        messages.success(request, "Milestone deleted.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


@login_required
@require_POST
def clientmilestone_toggle(request, pk, mid_id):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    milestone = _get_milestone(request, rel, mid_id)
    if milestone is not None:
        if milestone.achieved:
            milestone.achieved = False
            milestone.achieved_on = None
            milestone.save(update_fields=["achieved", "achieved_on", "updated_at"])
        else:
            milestone.achieved = True
            milestone.achieved_on = milestone.achieved_on or timezone.localdate()
            milestone.save(update_fields=["achieved", "achieved_on", "updated_at"])
    return redirect("coaching:coachingrelationship_detail", pk=pk)


def _get_assignment(request, rel, aid_id):
    assignment = get_object_or_404(
        TrainingPlanAssignment, pk=aid_id, relationship=rel
    )
    if not _can_manage_relationship(request, rel):
        messages.error(request, "Permission denied.")
        return None
    return assignment


@login_required
def trainingplanassignment_update(request, pk, aid_id):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    assignment = _get_assignment(request, rel, aid_id)
    if assignment is None:
        return redirect("coaching:coachingrelationship_detail", pk=pk)
    if request.method == "POST":
        form = TrainingPlanAssignmentForm(request.POST, instance=assignment)
        if form.is_valid():
            form.save()
            messages.success(request, "Assignment updated.")
            return redirect("coaching:coachingrelationship_detail", pk=pk)
    else:
        form = TrainingPlanAssignmentForm(instance=assignment)
    return render(
        request,
        "coaching/trainingplanassignment_form.html",
        {"form": form, "relationship": rel, "assignment": assignment},
    )


@login_required
@require_POST
def trainingplanassignment_remove(request, pk, aid_id):
    rel = get_object_or_404(CoachingRelationship, pk=pk)
    assignment = _get_assignment(request, rel, aid_id)
    if assignment is not None:
        assignment.delete()
        messages.success(request, "Plan assignment removed.")
    return redirect("coaching:coachingrelationship_detail", pk=pk)


@login_required
def client_roster_export(request):
    """Export the coach's client roster as CSV/XLSX/JSON."""
    from core.exports import export_response

    relationships = CoachingRelationshipFilterSet(
        request.GET or None,
        queryset=CoachingRelationship.objects.filter(coach=request.user)
        .select_related("client"),
    ).qs.order_by("client__username")
    header = [
        "client", "email", "status", "focus", "started_on", "ended_on",
        "rate_amount", "currency",
    ]
    rows = [
        [
            rel.client.get_full_name() or rel.client.username,
            rel.client.email,
            rel.get_status_display(),
            rel.get_focus_display(),
            rel.started_on.isoformat() if rel.started_on else "",
            rel.ended_on.isoformat() if rel.ended_on else "",
            rel.rate_amount if rel.rate_amount is not None else "",
            rel.rate_currency_code,
        ]
        for rel in relationships
    ]
    fmt = request.GET.get("format", "csv")
    if fmt not in ("csv", "xlsx", "json"):
        fmt = "csv"
    return export_response(
        f"client-roster.{fmt}", header, rows, fmt=fmt
    )


coachingrelationship_list = CoachingRelationshipListView.as_view()
coachingrelationship_detail = CoachingRelationshipDetailView.as_view()
