from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from wearables.models import ImportedActivity, WearableConnection
from wearables.providers.strava import simplify_activity_streams
from wearables.services import _record_activity_metrics

User = get_user_model()


def _streams(latlng_n=10):
    return {
        "latlng": {
            "data": [[-33.9 + i * 0.001, 18.4 + i * 0.001] for i in range(latlng_n)],
            "type": "latlng",
            "series_type": "distance",
            "original_size": latlng_n,
        },
        "heartrate": {
            "data": [120 + i for i in range(latlng_n)],
            "type": "heartrate",
            "series_type": "distance",
            "original_size": latlng_n,
        },
        "time": {
            "data": [i * 10 for i in range(latlng_n)],
            "type": "time",
            "series_type": "time",
            "original_size": latlng_n,
        },
    }


class StreamSimplifyTests(TestCase):
    def test_extracts_route_and_hr(self):
        out = simplify_activity_streams(_streams(10))
        self.assertEqual(len(out["route"]), 10)
        self.assertEqual(out["route"][0], [-33.9, 18.4])
        self.assertEqual(len(out["heartrate"]), 10)
        self.assertEqual(out["sample_count"], 10)

    def test_empty_payload_returns_empty(self):
        self.assertEqual(simplify_activity_streams({}), {})
        self.assertEqual(simplify_activity_streams({"time": {"data": [1]}}), {})

    def test_downsamples_large_streams(self):
        out = simplify_activity_streams(_streams(2000), max_points=100)
        self.assertLessEqual(len(out["route"]), 100)


class ActivityMetricTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("runner", password="pw")

    def test_records_pace_and_distance(self):
        from athletes.models import PerformanceMetric, PerformanceMetricType

        connection = WearableConnection.objects.create(
            user=self.user,
            provider=WearableConnection.Provider.STRAVA,
            external_id="strava-1",
            status=WearableConnection.Status.CONNECTED,
            access_token="stub-x",
        )
        activity = ImportedActivity.objects.create(
            connection=connection,
            external_id="act-1",
            activity_type="Run",
            started_at=timezone.now() - timedelta(days=1),
            duration_seconds=1800,
            distance_m=Decimal("5000"),
        )
        _record_activity_metrics(self.user, activity)
        pace = PerformanceMetric.objects.get(
            metric_type__name="avg_pace", recorded_on=activity.started_at.date()
        )
        # 5000m in 1800s -> 360 s/km
        self.assertEqual(float(pace.value), 360.0)
        self.assertTrue(
            PerformanceMetricType.objects.filter(name="distance").exists()
        )

    def test_skips_activity_without_distance(self):
        connection = WearableConnection.objects.create(
            user=self.user,
            provider=WearableConnection.Provider.STRAVA,
            external_id="strava-2",
            status=WearableConnection.Status.CONNECTED,
        )
        activity = ImportedActivity.objects.create(
            connection=connection,
            external_id="act-2",
            activity_type="Ride",
            started_at=timezone.now(),
            duration_seconds=3600,
        )
        _record_activity_metrics(self.user, activity)
        from athletes.models import PerformanceMetric

        self.assertEqual(PerformanceMetric.objects.count(), 0)


class ImportedActivityDetailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("viewer", password="pw")
        self.other = User.objects.create_user("other", password="pw")
        self.connection = WearableConnection.objects.create(
            user=self.user,
            provider=WearableConnection.Provider.STRAVA,
            external_id="strava-3",
            status=WearableConnection.Status.CONNECTED,
        )
        self.activity = ImportedActivity.objects.create(
            connection=self.connection,
            external_id="act-3",
            name="Track Session",
            activity_type="Run",
            started_at=timezone.now(),
            duration_seconds=1500,
            distance_m=Decimal("4000"),
            gps_route=simplify_activity_streams(_streams(10)),
        )

    def test_owner_sees_route(self):
        self.client.force_login(self.user)
        response = self.client.get(
            f"/wearables/activities/{self.activity.pk}/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "polyline")

    def test_other_user_denied(self):
        self.client.force_login(self.other)
        response = self.client.get(
            f"/wearables/activities/{self.activity.pk}/"
        )
        self.assertEqual(response.status_code, 404)
