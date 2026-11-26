"""
Athletes services module.

Business logic for athlete-related operations.
"""

from django.db import transaction
from django.utils import timezone

from athletes.models import (
    CompetitionChecklistItem,
    CompetitionEntry,
    CompetitionReflection,
    Goal,
    GoalMilestone,
    TrainingLoadSnapshot,
)


@transaction.atomic
def create_goal(
    profile,
    title: str,
    description: str = "",
    target_value=None,
    target_unit: str = "",
    starts_on=None,
    ends_on=None,
) -> Goal:
    """Create a new goal for a profile."""
    return Goal.objects.create(
        profile=profile,
        title=title,
        description=description,
        target_value=target_value,
        target_unit=target_unit,
        starts_on=starts_on,
        ends_on=ends_on,
    )


@transaction.atomic
def update_goal(goal: Goal, **kwargs) -> Goal:
    """Update an existing goal."""
    for field, value in kwargs.items():
        if hasattr(goal, field):
            setattr(goal, field, value)
    goal.save()
    return goal


@transaction.atomic
def complete_goal(goal: Goal) -> Goal:
    """Mark a goal as completed."""
    goal.status = Goal.Status.COMPLETED
    goal.save(update_fields=["status", "updated_at"])
    return goal


@transaction.atomic
def abandon_goal(goal: Goal) -> Goal:
    """Mark a goal as abandoned."""
    goal.status = Goal.Status.ABANDONED
    goal.save(update_fields=["status", "updated_at"])
    return goal


@transaction.atomic
def create_goal_milestone(
    goal: Goal,
    title: str,
    target_value=None,
) -> GoalMilestone:
    """Create a milestone for a goal."""
    return GoalMilestone.objects.create(
        goal=goal,
        title=title,
        target_value=target_value,
    )


@transaction.atomic
def complete_milestone(milestone: GoalMilestone, on=None) -> GoalMilestone:
    """Mark a goal milestone as completed."""
    milestone.mark_completed(on=on)
    return milestone


@transaction.atomic
def create_competition_entry(
    profile,
    event,
    bib_number: str = "",
    result_notes: str = "",
) -> CompetitionEntry:
    """Create a new competition entry for an event."""
    return CompetitionEntry.objects.create(
        profile=profile,
        event=event,
        bib_number=bib_number,
        result_notes=result_notes,
    )


@transaction.atomic
def update_competition_entry(entry: CompetitionEntry, **kwargs) -> CompetitionEntry:
    """Update an existing competition entry."""
    for field, value in kwargs.items():
        if hasattr(entry, field):
            setattr(entry, field, value)
    entry.save()
    return entry


@transaction.atomic
def confirm_competition_entry(entry: CompetitionEntry) -> CompetitionEntry:
    """Move a registered entry to confirmed."""
    if entry.status != CompetitionEntry.Status.REGISTERED:
        raise ValueError("Only registered entries can be confirmed.")
    entry.status = CompetitionEntry.Status.CONFIRMED
    entry.save(update_fields=["status", "updated_at"])
    return entry


@transaction.atomic
def complete_competition_entry(
    entry: CompetitionEntry, placement=None, result_notes: str = ""
) -> CompetitionEntry:
    """Mark a competition entry as completed with optional placement."""
    entry.status = CompetitionEntry.Status.COMPLETED
    if placement is not None:
        entry.placement = placement
    if result_notes:
        entry.result_notes = result_notes
    entry.save()
    return entry


@transaction.atomic
def withdraw_competition_entry(entry: CompetitionEntry) -> CompetitionEntry:
    """Withdraw a competition entry."""
    if entry.status in (
        CompetitionEntry.Status.COMPLETED,
        CompetitionEntry.Status.WITHDRAWN,
        CompetitionEntry.Status.CANCELLED,
    ):
        raise ValueError("This entry can no longer be withdrawn.")
    entry.status = CompetitionEntry.Status.WITHDRAWN
    entry.save(update_fields=["status", "updated_at"])
    return entry


@transaction.atomic
def add_checklist_item(
    entry: CompetitionEntry,
    title: str,
    position: int = 0,
) -> CompetitionChecklistItem:
    """Add a checklist item to a competition entry."""
    return CompetitionChecklistItem.objects.create(
        entry=entry,
        title=title,
        position=position,
    )


@transaction.atomic
def complete_checklist_item(item: CompetitionChecklistItem) -> CompetitionChecklistItem:
    """Mark a checklist item as completed."""
    item.is_completed = True
    item.save(update_fields=["is_completed", "updated_at"])
    return item


@transaction.atomic
def create_competition_reflection(
    entry: CompetitionEntry,
    body: str,
    rating: int = None,
) -> CompetitionReflection:
    """Create or update the reflection for a competition entry."""
    reflection, _ = CompetitionReflection.objects.update_or_create(
        entry=entry,
        defaults={"body": body, "rating": rating},
    )
    return reflection


@transaction.atomic
def record_training_load_snapshot(
    profile,
    value,
    unit: str = "",
    source: str = "",
    recorded_on=None,
) -> TrainingLoadSnapshot:
    """Create or update a training load snapshot for a profile and date."""
    snapshot, _ = TrainingLoadSnapshot.objects.update_or_create(
        profile=profile,
        recorded_on=recorded_on or timezone.localdate(),
        defaults={"value": value, "unit": unit, "source": source},
    )
    return snapshot


@transaction.atomic
def bulk_create_checklist_items(
    entry: CompetitionEntry,
    tasks: list,
) -> list:
    """Create multiple checklist items for a competition entry."""
    items = []
    for idx, task_data in enumerate(tasks):
        title = task_data.get("title") or task_data.get("task", "")
        position = task_data.get("position", task_data.get("order", idx))
        items.append(
            CompetitionChecklistItem(
                entry=entry, title=title, position=position
            )
        )
    return CompetitionChecklistItem.objects.bulk_create(items)
