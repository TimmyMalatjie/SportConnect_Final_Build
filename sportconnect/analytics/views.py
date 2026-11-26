import json
from datetime import timedelta

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Sum
from django.utils import timezone
from django.views.generic import ListView, TemplateView

from .forms import AnalyticsFilterForm, DailyMetricFilterForm
from .insights import build_analytics_insights
from .models import DailyMetric

_RANGE_DAYS = {"7d": 7, "30d": 30, "90d": 90, "365d": 365}


class AnalyticsDashboardView(LoginRequiredMixin, TemplateView):
    template_name = "analytics/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filter_form = AnalyticsFilterForm(self.request.GET or None)
        start_date = end_date = None
        if filter_form.is_valid():
            start_date = filter_form.cleaned_data["start_date"]
            end_date = filter_form.cleaned_data["end_date"]
            range_key = filter_form.cleaned_data.get("range") or ""
            if range_key and not start_date:
                start_date = timezone.localdate() - timedelta(days=_RANGE_DAYS[range_key])
            if range_key and not end_date:
                end_date = timezone.localdate()
        metric_type = (
            filter_form.cleaned_data["metric_type"]
            if filter_form.is_valid()
            else ""
        )
        context["filter_form"] = filter_form
        context["show_profile_views"] = not metric_type or metric_type == "views"
        context["show_impressions"] = not metric_type or metric_type == "impressions"
        context["show_conversions"] = not metric_type or metric_type == "conversions"
        context.update(
            build_analytics_insights(
                self.request.user,
                start_date=start_date,
                end_date=end_date,
            )
        )
        context["profile_views"] = context["profile_view_trend"]
        context["profile_views_spark"] = [
            row["views"] for row in context["profile_view_trend"]
        ]

        chart_json = {
            "profile_views": context["profile_view_trend"],
            "follower_growth": context["follower_growth"],
            "impressions": context["impression_trend"],
            "conversions": context["conversion_trend"],
            "engagement": context["post_engagement"].get("engagement_trend"),
            "reaction_breakdown": context["post_engagement"].get(
                "reaction_breakdown"
            ),
            "top_posts": [
                {
                    "label": item["post"].body[:48],
                    "engagement": item["engagement"],
                    "impressions": item["impressions"],
                }
                for item in context["post_engagement"].get("popular_content", [])
            ],
        }
        if context["is_athlete"]:
            chart_json["athlete"] = {
                "training_minutes": context["athlete_insights"].get(
                    "training_minutes_trend"
                )
            }
        if context["is_professional"]:
            pro = context["professional_insights"]
            chart_json["professional"] = {
                "hourly_profile_views": pro.get("hourly_profile_views"),
                "audience_roles": pro.get("audience_roles"),
                "booking_status": pro.get("booking_status"),
                "booking_trend": pro.get("booking_trend"),
            }
        chart_json["teams"] = [
            {
                "name": team_metrics["team"].name,
                "applications": team_metrics.get("application_statuses"),
                "member_activity": team_metrics.get("member_activity"),
                "event_attendance": [
                    {"title": event.title, "count": event.attendance_count}
                    for event in team_metrics.get("events", [])
                ],
            }
            for team_metrics in context["teams"]
        ]
        context["chart_json"] = chart_json
        return context


dashboard = AnalyticsDashboardView.as_view()


class DailyMetricListView(LoginRequiredMixin, ListView):
    """Staff-only browser for platform DailyMetric aggregates."""

    model = DailyMetric
    template_name = "analytics/dailymetric_list.html"
    context_object_name = "dailymetric_list"
    paginate_by = 50

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        queryset = DailyMetric.objects.all()
        form = DailyMetricFilterForm(self.request.GET or None)
        if form.is_valid():
            start_date = form.cleaned_data.get("start_date")
            end_date = form.cleaned_data.get("end_date")
            if start_date:
                queryset = queryset.filter(metric_date__gte=start_date)
            if end_date:
                queryset = queryset.filter(metric_date__lte=end_date)
        metric_name = self.request.GET.get("metric_name", "").strip()
        if metric_name:
            queryset = queryset.filter(metric_name__icontains=metric_name)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = DailyMetricFilterForm(self.request.GET or None)
        context["metric_name"] = self.request.GET.get("metric_name", "")
        daily_totals = (
            self.get_queryset()
            .values("metric_date")
            .annotate(total=Sum("value"))
            .order_by("metric_date")
        )
        context["chart_data"] = json.dumps(
            {
                "labels": [row["metric_date"].isoformat() for row in daily_totals],
                "values": [float(row["total"]) for row in daily_totals],
            },
            cls=DjangoJSONEncoder,
        )
        return context


dailymetric_list = DailyMetricListView.as_view()


class CreatorHubView(LoginRequiredMixin, TemplateView):
    """Creator hub: aggregate the user's content with engagement stats."""

    template_name = "analytics/creator_hub.html"

    def get_context_data(self, **kwargs):
        from django.db.models import Count, Sum

        from posts.models import Post
        from videos.models import LiveStream, Reel, Video

        context = super().get_context_data(**kwargs)
        user = self.request.user

        posts = Post.objects.filter(author=user).order_by("-created_at")[:20]
        videos = Video.objects.filter(uploader=user).order_by("-created_at")[:20]
        reels = Reel.objects.filter(uploader=user).order_by("-created_at")[:20]
        streams = LiveStream.objects.filter(host=user).order_by("-created_at")[:20]

        context.update(
            {
                "posts": posts,
                "videos": videos,
                "reels": reels,
                "streams": streams,
                "stats": {
                    "posts": Post.objects.filter(author=user).count(),
                    "post_reactions": Post.objects.filter(author=user).aggregate(
                        t=Sum("reaction_count")
                    )["t"] or 0,
                    "post_comments": Post.objects.filter(author=user).aggregate(
                        t=Sum("comment_count")
                    )["t"] or 0,
                    "videos": Video.objects.filter(uploader=user).count(),
                    "video_views": Video.objects.filter(uploader=user).aggregate(
                        t=Sum("view_count")
                    )["t"] or 0,
                    "reels": Reel.objects.filter(uploader=user).count(),
                    "reel_views": Reel.objects.filter(uploader=user).aggregate(
                        t=Sum("view_count")
                    )["t"] or 0,
                    "streams": LiveStream.objects.filter(host=user).count(),
                },
            }
        )
        return context


creator_hub = CreatorHubView.as_view()
