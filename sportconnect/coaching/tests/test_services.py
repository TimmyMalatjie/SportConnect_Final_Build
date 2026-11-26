from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from coaching.models import (
    ClientMilestone,
    ClientNote,
    CoachingRelationship,
    TrainingPlanAssignment,
)
from coaching.services import (
    add_client_milestone,
    add_client_note,
    assign_plan,
    end_relationship,
    pause_relationship,
    start_relationship,
)
from training.models import TrainingPlan

User = get_user_model()


class CoachingServiceTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user(username="coach_u", password="x")
        self.client_user = User.objects.create_user(username="client_u", password="x")
        self.relationship = start_relationship(
            self.coach, self.client_user, goals="Get faster"
        )

    def test_start_relationship_idempotent_and_active(self):
        again = start_relationship(self.coach, self.client_user)
        self.assertEqual(again.pk, self.relationship.pk)
        self.assertEqual(again.status, CoachingRelationship.Status.ACTIVE)
        self.assertEqual(CoachingRelationship.objects.count(), 1)

    def test_pause_and_end(self):
        pause_relationship(self.relationship)
        self.relationship.refresh_from_db()
        self.assertEqual(self.relationship.status, CoachingRelationship.Status.PAUSED)
        end_relationship(self.relationship)
        self.relationship.refresh_from_db()
        self.assertEqual(self.relationship.status, CoachingRelationship.Status.ENDED)
        self.assertIsNotNone(self.relationship.ended_on)

    def test_assign_plan_and_notes_and_milestone(self):
        plan = TrainingPlan.objects.create(
            profile=self.client_user.profile, title="Speed block"
        )
        assignment = assign_plan(
            self.relationship, plan,
            due_on=timezone.localdate() + timedelta(days=14),
        )
        self.assertEqual(assignment.status, "assigned")
        self.assertEqual(assignment.plan, plan)

        note = add_client_note(
            self.relationship, self.coach, "Focused well today"
        )
        self.assertTrue(note.is_private)
        milestone = add_client_milestone(
            self.relationship, "First 10k", achieved_on=timezone.localdate()
        )
        self.assertTrue(milestone.achieved)
        self.assertEqual(milestone.relationship, self.relationship)
