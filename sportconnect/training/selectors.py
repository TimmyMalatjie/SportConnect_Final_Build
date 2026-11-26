"""Read-side queries for the training app."""


def group_workout_entries_by_exercise(session):
    """Group a WorkoutSession's entries by exercise, preserving first-seen
    exercise order and sorting sets within each group by set_number."""
    groups = {}
    order = []
    for entry in session.entries.all():
        key = entry.exercise_id
        if key not in groups:
            groups[key] = {"exercise": entry.exercise, "entries": []}
            order.append(key)
        groups[key]["entries"].append(entry)
    for group in groups.values():
        group["entries"].sort(key=lambda e: (e.set_number or 0, e.pk or 0))
    return [groups[key] for key in order]
