"""
Training services module.

Business logic for training-related operations.
"""

from django.db import transaction
from django.utils import timezone

from profiles.models import Profile
from training.models import (
    Exercise,
    PlannedSession,
    TrainingPhase,
    TrainingPlan,
    WorkoutEntry,
    WorkoutPartner,
    WorkoutSession,
)


@transaction.atomic
def create_training_plan(
    profile: Profile,
    name: str,
    description: str = "",
    start_date=None,
    end_date=None,
) -> TrainingPlan:
    """Create a new training plan for a profile."""
    return TrainingPlan.objects.create(
        profile=profile,
        title=name,
        description=description,
        starts_on=start_date,
        ends_on=end_date,
        status=TrainingPlan.Status.DRAFT,
    )


@transaction.atomic
def activate_training_plan(plan: TrainingPlan) -> TrainingPlan:
    plan.status = TrainingPlan.Status.ACTIVE
    plan.save(update_fields=["status", "updated_at"])
    return plan


@transaction.atomic
def complete_training_plan(plan: TrainingPlan) -> TrainingPlan:
    plan.status = TrainingPlan.Status.COMPLETED
    plan.save(update_fields=["status", "updated_at"])
    return plan


@transaction.atomic
def cancel_training_plan(plan: TrainingPlan) -> TrainingPlan:
    plan.status = TrainingPlan.Status.ARCHIVED
    plan.save(update_fields=["status", "updated_at"])
    return plan


@transaction.atomic
def create_training_phase(
    plan: TrainingPlan,
    name: str,
    position: int = 0,
    focus: str = "",
    starts_on=None,
    ends_on=None,
) -> TrainingPhase:
    """Create a training phase within a plan."""
    return TrainingPhase.objects.create(
        plan=plan,
        name=name,
        position=position,
        focus=focus,
        starts_on=starts_on,
        ends_on=ends_on,
    )


@transaction.atomic
def create_planned_session(
    plan: TrainingPlan,
    title: str,
    phase: TrainingPhase = None,
    scheduled_on=None,
    duration_minutes: int = None,
    notes: str = "",
    position: int = 0,
) -> PlannedSession:
    """Create a planned session within a plan (optionally a phase)."""
    if phase is not None and phase.plan_id != plan.pk:
        raise ValueError("Phase does not belong to the given plan.")
    return PlannedSession.objects.create(
        plan=plan,
        phase=phase,
        title=title,
        scheduled_on=scheduled_on,
        duration_minutes=duration_minutes,
        notes=notes,
        position=position,
    )


@transaction.atomic
def create_workout_session(
    profile: Profile,
    title: str = "",
    started_at=None,
    planned_session: PlannedSession = None,
    notes: str = "",
) -> WorkoutSession:
    """Create a workout session for a profile."""
    if planned_session is not None and planned_session.plan.profile_id != profile.pk:
        raise ValueError("Planned session does not belong to the given profile.")
    return WorkoutSession.objects.create(
        profile=profile,
        planned_session=planned_session,
        title=title,
        started_at=started_at or timezone.now(),
        notes=notes,
    )


@transaction.atomic
def add_workout_entry(
    session: WorkoutSession,
    exercise: Exercise,
    set_number: int = 1,
    reps: int = None,
    weight=None,
    unit: str = "",
    duration_seconds: int = None,
    notes: str = "",
) -> WorkoutEntry:
    """Add an exercise entry to a workout session."""
    return WorkoutEntry.objects.create(
        session=session,
        exercise=exercise,
        set_number=set_number,
        reps=reps,
        weight=weight,
        unit=unit,
        duration_seconds=duration_seconds,
        notes=notes,
    )


@transaction.atomic
def add_workout_partner(session: WorkoutSession, user) -> WorkoutPartner:
    """Add a user as a partner on a workout session."""
    partner, _ = WorkoutPartner.objects.get_or_create(
        session=session, user=user
    )
    return partner


@transaction.atomic
def remove_workout_partner(partner: WorkoutPartner) -> None:
    partner.delete()


@transaction.atomic
def bulk_add_workout_entries(
    session: WorkoutSession,
    entries_data: list,
) -> list:
    """Add multiple workout entries to a session at once."""
    entries = []
    for idx, entry_data in enumerate(entries_data):
        entries.append(
            WorkoutEntry(
                session=session,
                exercise=entry_data["exercise"],
                set_number=entry_data.get("set_number", idx + 1),
                reps=entry_data.get("reps"),
                weight=entry_data.get("weight"),
                unit=entry_data.get("unit", ""),
                duration_seconds=entry_data.get("duration_seconds"),
                notes=entry_data.get("notes", ""),
            )
        )
    return WorkoutEntry.objects.bulk_create(entries)
