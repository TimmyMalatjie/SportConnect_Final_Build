
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from datetime import date

from wearables.models import (
    DailyActivitySummary,
    ImportedActivity,
    NutritionLogEntry,
    SleepRecord,
    WearableConnection,
    WearableSyncRun,
)

User = get_user_model()


class WearablesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="athlete_w", password="pw")
        self.connection = WearableConnection.objects.create(
            user=self.user, provider="strava", external_id="ext-123"
        )

    def test_connection_unique_per_provider_external_id(self):
        with self.assertRaises(Exception):
            WearableConnection.objects.create(
                user=self.user, provider="strava", external_id="ext-123"
            )

    def test_connection_mark_synced(self):
        self.connection.mark_synced()
        self.assertIsNotNone(self.connection.last_synced_at)

    def test_sync_run_lifecycle(self):
        run = WearableSyncRun.objects.create(connection=self.connection)
        run.start()
        self.assertEqual(run.status, "running")
        run.succeed(activities_imported=5)
        self.assertEqual(run.status, "succeeded")
        self.assertEqual(run.activities_imported, 5)

    def test_imported_activity_links_connection(self):
        activity = ImportedActivity.objects.create(
            connection=self.connection,
            external_id="a1",
            activity_type="run",
            started_at=timezone.now(),
            distance_m="10000",
        )
        self.assertEqual(activity.connection, self.connection)

    def test_daily_summary_unique_per_day(self):
        DailyActivitySummary.objects.create(user=self.user, date=date(2026, 1, 1))
        with self.assertRaises(Exception):
            DailyActivitySummary.objects.create(user=self.user, date=date(2026, 1, 1))

    def test_sleep_record(self):
        record = SleepRecord.objects.create(
            user=self.user, recorded_on=date(2026, 1, 1), duration_minutes=420
        )
        self.assertEqual(record.duration_minutes, 420)

    def test_nutrition_entry_meal_type(self):
        entry = NutritionLogEntry.objects.create(
            user=self.user,
            logged_on=date(2026, 1, 1),
            meal_type="breakfast",
            description="Oats",
            calories=350,
        )
        self.assertEqual(entry.meal_type, "breakfast")
