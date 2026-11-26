from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from athletes.models import (
    BodyMeasurement,
    CompetitionEntry,
    Goal,
    GoalMilestone,
    PerformanceMetricType,
    PersonalRecord,
    TrainingLoadSnapshot,
)
from events.models import Event
from profiles.models import Profile

User = get_user_model()


class AthletesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="athlete9", password="pw")
        self.profile = Profile.objects.get(user=self.user)
        self.metric_type = PerformanceMetricType.objects.create(
            name="5K Time", unit="seconds"
        )

    def test_body_measurement_records_value_and_unit(self):
        m = BodyMeasurement.objects.create(
            profile=self.profile,
            kind="weight",
            measured_on=date(2026, 1, 1),
            value=Decimal("72.50"),
            unit="kilograms",
        )
        self.assertEqual(m.value, Decimal("72.50"))

    def test_personal_record_unique_per_metric(self):
        PersonalRecord.objects.create(
            profile=self.profile,
            metric_type=self.metric_type,
            achieved_on=date(2026, 1, 1),
            value="1500",
            unit="seconds",
        )
        with self.assertRaises(Exception):
            PersonalRecord.objects.create(
                profile=self.profile,
                metric_type=self.metric_type,
                achieved_on=date(2026, 2, 1),
                value="1400",
                unit="seconds",
            )

    def test_goal_milestone_mark_completed(self):
        goal = Goal.objects.create(profile=self.profile, title="Run 10K")
        milestone = GoalMilestone.objects.create(goal=goal, title="5K base")
        milestone.mark_completed()
        self.assertIsNotNone(milestone.completed_on)

    def test_competition_entry_links_event(self):
        organizer = User.objects.create_user(username="org2", password="pw")
        event = Event.objects.create(
            title="Race",
            event_type="race",
            organizer=organizer,
            starts_at=timezone.now(),
        )
        entry = CompetitionEntry.objects.create(profile=self.profile, event=event)
        self.assertEqual(entry.event, event)

    def test_training_load_snapshot_unique_per_day(self):
        TrainingLoadSnapshot.objects.create(
            profile=self.profile, recorded_on=date(2026, 1, 1), value="42"
        )
        with self.assertRaises(Exception):
            TrainingLoadSnapshot.objects.create(
                profile=self.profile, recorded_on=date(2026, 1, 1), value="50"
            )
