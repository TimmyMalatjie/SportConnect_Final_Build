from django.utils import timezone

from training.models import TrainingPlan

from .models import ClientMilestone, ClientNote, CoachingRelationship, TrainingPlanAssignment


def start_relationship(coach, client, focus=CoachingRelationship.Focus.GENERAL, goals=""):
    relationship, _ = CoachingRelationship.objects.get_or_create(
        coach=coach,
        client=client,
        defaults={
            "status": CoachingRelationship.Status.ACTIVE,
            "focus": focus,
            "started_on": timezone.localdate(),
            "goals": goals,
        },
    )
    return relationship


def pause_relationship(relationship):
    relationship.status = CoachingRelationship.Status.PAUSED
    relationship.save(update_fields=["status", "updated_at"])
    return relationship


def resume_relationship(relationship):
    relationship.status = CoachingRelationship.Status.ACTIVE
    relationship.save(update_fields=["status", "updated_at"])
    return relationship


def end_relationship(relationship):
    relationship.status = CoachingRelationship.Status.ENDED
    relationship.ended_on = timezone.localdate()
    relationship.save(update_fields=["status", "ended_on", "updated_at"])
    return relationship


def assign_plan(relationship, plan, due_on=None):
    assignment = TrainingPlanAssignment.objects.create(
        relationship=relationship,
        plan=plan,
        assigned_on=timezone.localdate(),
        due_on=due_on,
    )
    return assignment


def add_client_note(relationship, author, body, is_private=True):
    return ClientNote.objects.create(
        relationship=relationship, author=author, body=body, is_private=is_private
    )


def add_client_milestone(relationship, title, description="", achieved_on=None):
    return ClientMilestone.objects.create(
        relationship=relationship,
        title=title,
        description=description,
        achieved_on=achieved_on,
        achieved=achieved_on is not None,
    )
