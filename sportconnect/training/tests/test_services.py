from django.contrib.auth import get_user_model
from django.test import TestCase

from training.models import (
    Exercise,
    PlannedSession,
    TrainingPhase,
    TrainingPlan,
    WorkoutEntry,
    WorkoutPartner,
    WorkoutSession,
)
from training.services import (
    activate_training_plan,
    add_workout_entry,
    add_workout_partner,
    bulk_add_workout_entries,
    cancel_training_plan,
    complete_training_plan,
    create_planned_session,
    create_training_phase,
    create_training_plan,
    create_workout_session,
)

User = get_user_model()


class TrainingServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="train_user", password="x")
        self.profile = self.user.profile
        self.exercise = Exercise.objects.create(name="Squat")

    def test_plan_lifecycle(self):
        plan = create_training_plan(self.profile, "Pre-season")
        self.assertEqual(plan.status, TrainingPlan.Status.DRAFT)
        activate_training_plan(plan)
        self.assertEqual(plan.status, TrainingPlan.Status.ACTIVE)
        complete_training_plan(plan)
        self.assertEqual(plan.status, TrainingPlan.Status.COMPLETED)

    def test_cancel_archives_plan(self):
        plan = create_training_plan(self.profile, "Old plan")
        cancel_training_plan(plan)
        plan.refresh_from_db()
        self.assertEqual(plan.status, TrainingPlan.Status.ARCHIVED)

    def test_phase_and_planned_session(self):
        plan = create_training_plan(self.profile, "Plan")
        phase = create_training_phase(plan, "Base", position=1, focus="volume")
        self.assertEqual(phase.plan, plan)
        session = create_planned_session(
            plan, "Day 1", phase=phase, duration_minutes=60
        )
        self.assertEqual(session.phase, phase)
        self.assertEqual(session.plan, plan)

    def test_planned_session_rejects_foreign_phase(self):
        plan_a = create_training_plan(self.profile, "A")
        plan_b = create_training_plan(self.profile, "B")
        phase_b = create_training_phase(plan_b, "B phase")
        with self.assertRaises(ValueError):
            create_planned_session(plan_a, "Bad", phase=phase_b)

    def test_workout_session_and_entries(self):
        session = create_workout_session(self.profile, title="Leg day")
        entry = add_workout_entry(
            session, self.exercise, set_number=1, reps=10, weight="60.00"
        )
        self.assertEqual(entry.session, session)
        self.assertEqual(entry.set_number, 1)

    def test_bulk_add_entries(self):
        session = create_workout_session(self.profile)
        entries = bulk_add_workout_entries(
            session,
            [
                {"exercise": self.exercise, "set_number": 1, "reps": 8},
                {"exercise": self.exercise, "set_number": 2, "reps": 8},
            ],
        )
        self.assertEqual(len(entries), 2)
        self.assertEqual(session.entries.count(), 2)

    def test_workout_partner_add_remove(self):
        other = User.objects.create_user(username="partner", password="x")
        session = create_workout_session(self.profile)
        partner = add_workout_partner(session, other)
        self.assertEqual(partner.user, other)
        # idempotent
        again = add_workout_partner(session, other)
        self.assertEqual(again.pk, partner.pk)
        self.assertEqual(session.partners.count(), 1)
        partner.delete()
        self.assertEqual(WorkoutPartner.objects.count(), 0)
