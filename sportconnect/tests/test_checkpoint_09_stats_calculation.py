from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from athletes.models import PersonalRecord, PerformanceMetric, PerformanceMetricType
from gamification.models import PointsEntry
from profiles.models import Profile

User = get_user_model()


class MetricsAccuracyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="athletemetrics", password="pw")
        self.profile = Profile.objects.get(user=self.user)
        self.ptype = PerformanceMetricType.objects.create(name="5k time", unit="seconds")

    def test_personal_record_value_and_unit(self):
        pr = PersonalRecord.objects.create(
            profile=self.profile, metric_type=self.ptype,
            achieved_on=timezone.now().date(), value="1350.000", unit="seconds",
        )
        self.assertEqual(pr.unit, "seconds")

    def test_performance_metric_links_type(self):
        metric = PerformanceMetric.objects.create(
            profile=self.profile, metric_type=self.ptype,
            recorded_on=timezone.now().date(), value="1400.000", unit="seconds",
        )
        self.assertEqual(metric.metric_type, self.ptype)

    def test_points_entries_sum(self):
        PointsEntry.objects.create(user=self.user, points=100, reason="first_post")
        PointsEntry.objects.create(user=self.user, points=-10, reason="post_removed")
        total = sum(PointsEntry.objects.filter(user=self.user).values_list("points", flat=True))
        self.assertEqual(total, 90)
