from django.contrib.auth import get_user_model
from django.test import TestCase

from profiles.models import Profile
from taxonomy.models import Sport
from training.models import (
    Exercise,
    PlannedSession,
    TrainingPhase,
    TrainingPlan,
    WorkoutEntry,
    WorkoutPartner,
    WorkoutSession,
)

User = get_user_model()


class TrainingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="trainer1", password="pw")
        self.profile = Profile.objects.get(user=self.user)
        self.sport = Sport.objects.create(name="TestSport")
        self.exercise = Exercise.objects.create(name="Squat", sport=self.sport)
        self.plan = TrainingPlan.objects.create(
            profile=self.profile, title="Base Plan", sport=self.sport
        )

    def test_exercise_slug_generated(self):
        self.assertEqual(self.exercise.slug, "squat")

    def test_plan_default_status_draft(self):
        self.assertEqual(self.plan.status, "draft")

    def test_workout_session_finish(self):
        session = WorkoutSession.objects.create(profile=self.profile)
        session.finish()
        self.assertTrue(session.is_finished)

    def test_workout_entry_links_exercise(self):
        session = WorkoutSession.objects.create(profile=self.profile)
        entry = WorkoutEntry.objects.create(
            session=session,
            exercise=self.exercise,
            set_number=1,
            reps=10,
            weight="80",
        )
        self.assertEqual(entry.exercise, self.exercise)

    def test_workout_partner_unique(self):
        partner = User.objects.create_user(username="partner1", password="pw")
        session = WorkoutSession.objects.create(profile=self.profile)
        WorkoutPartner.objects.create(session=session, user=partner)
        with self.assertRaises(Exception):
            WorkoutPartner.objects.create(session=session, user=partner)

    def test_phase_and_planned_session_link(self):
        phase = TrainingPhase.objects.create(
            plan=self.plan, name="Base", position=1
        )
        planned = PlannedSession.objects.create(
            plan=self.plan, phase=phase, title="Easy Run", position=1
        )
        self.assertEqual(planned.phase, phase)

    def test_group_workout_entries_by_exercise(self):
        from training.selectors import group_workout_entries_by_exercise

        other = Exercise.objects.create(name="Bench Press", sport=self.sport)
        session = WorkoutSession.objects.create(profile=self.profile)
        WorkoutEntry.objects.create(session=session, exercise=other, set_number=2)
        WorkoutEntry.objects.create(session=session, exercise=self.exercise, set_number=2)
        WorkoutEntry.objects.create(session=session, exercise=other, set_number=1)
        WorkoutEntry.objects.create(session=session, exercise=self.exercise, set_number=1)

        groups = group_workout_entries_by_exercise(session)
        self.assertEqual([g["exercise"] for g in groups], [other, self.exercise])
        self.assertEqual(
            [e.set_number for e in groups[0]["entries"]], [1, 2]
        )
        self.assertEqual(
            [e.set_number for e in groups[1]["entries"]], [1, 2]
        )
