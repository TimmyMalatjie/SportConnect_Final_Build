"""
Training forms module.

ModelForms and FilterForms for training-related models.
"""

from django import forms

from training.models import (
    Exercise,
    TrainingPlan,
    TrainingPhase,
    PlannedSession,
    PlannedSessionExercise,
    WorkoutSession,
    WorkoutEntry,
    WorkoutPartner,
)


# Exercise Forms
class ExerciseForm(forms.ModelForm):
    video_upload = forms.FileField(required=False)
    """Form for creating and updating exercises."""

    class Meta:
        model = Exercise
        fields = ["name", "sport", "muscle_group", "description", "instructions"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "muscle_group": forms.Select(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "instructions": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }


class ExerciseFilterForm(forms.Form):
    """Form for filtering exercises."""

    sport = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label="All sports",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    muscle_group = forms.ChoiceField(
        choices=[("", "All muscle groups")] + list(Exercise.MuscleGroup.choices),
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Search exercises"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from taxonomy.models import Sport

        self.fields["sport"].queryset = Sport.objects.order_by("name")


# TrainingPlan Forms
class TrainingPlanForm(forms.ModelForm):
    """Form for creating and updating training plans."""

    class Meta:
        model = TrainingPlan
        fields = ["title", "description", "sport", "starts_on", "ends_on", "status", "is_template"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "starts_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "ends_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class TrainingPlanCreateForm(forms.ModelForm):
    """Form for creating new training plans."""

    class Meta:
        model = TrainingPlan
        fields = ["title", "description", "sport", "starts_on", "ends_on"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input", "placeholder": "Plan title"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3, "placeholder": "Describe your training plan"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "starts_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "ends_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
        }


class TrainingPlanUpdateForm(forms.ModelForm):
    """Form for updating training plans."""

    class Meta:
        model = TrainingPlan
        fields = ["title", "description", "sport", "starts_on", "ends_on", "status"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "starts_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "ends_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class TrainingPlanFilterForm(forms.Form):
    """Form for filtering training plans."""

    status = forms.MultipleChoiceField(
        choices=TrainingPlan.Status.choices,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Search plans"}),
    )


# TrainingPhase Forms
class TrainingPhaseForm(forms.ModelForm):
    """Form for creating and updating training phases."""

    class Meta:
        model = TrainingPhase
        fields = ["name", "position", "starts_on", "ends_on", "focus"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "position": forms.NumberInput(attrs={"class": "sc-input"}),
            "starts_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "ends_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "focus": forms.Select(attrs={"class": "sc-input"}),
        }


# PlannedSession Forms
class PlannedSessionForm(forms.ModelForm):
    """Form for creating and updating planned sessions."""

    phase = forms.ModelChoiceField(
        queryset=TrainingPhase.objects.none(),
        required=False,
        empty_label="No phase",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = PlannedSession
        fields = ["title", "phase", "scheduled_on", "position", "duration_minutes", "notes"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "scheduled_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "position": forms.NumberInput(attrs={"class": "sc-input"}),
            "duration_minutes": forms.NumberInput(attrs={"class": "sc-input"}),
            "notes": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }

    def __init__(self, *args, plan=None, **kwargs):
        super().__init__(*args, **kwargs)
        if plan is not None:
            self.fields["phase"].queryset = plan.phases.all()


class PlannedSessionExerciseForm(forms.ModelForm):
    """Form for adding exercises to a planned session."""

    class Meta:
        model = PlannedSessionExercise
        fields = [
            "exercise",
            "target_sets",
            "target_reps",
            "target_weight",
            "unit",
            "position",
            "notes",
        ]
        widgets = {
            "exercise": forms.Select(attrs={"class": "sc-input"}),
            "target_sets": forms.NumberInput(attrs={"class": "sc-input"}),
            "target_reps": forms.NumberInput(attrs={"class": "sc-input"}),
            "target_weight": forms.NumberInput(attrs={"class": "sc-input", "step": "0.5"}),
            "unit": forms.Select(attrs={"class": "sc-input"}),
            "position": forms.NumberInput(attrs={"class": "sc-input"}),
            "notes": forms.Textarea(attrs={"class": "sc-input", "rows": 2}),
        }


# WorkoutSession Forms
class WorkoutSessionForm(forms.ModelForm):
    """Form for creating and updating workout sessions."""

    class Meta:
        model = WorkoutSession
        fields = ["title", "started_at", "ended_at", "notes"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "started_at": forms.DateTimeInput(attrs={"class": "sc-input", "type": "datetime-local"}),
            "ended_at": forms.DateTimeInput(attrs={"class": "sc-input", "type": "datetime-local"}),
            "notes": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }


class WorkoutSessionCreateForm(forms.ModelForm):
    """Form for creating new workout sessions."""

    class Meta:
        model = WorkoutSession
        fields = ["title", "started_at", "ended_at"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input", "placeholder": "Session title"}),
            "started_at": forms.DateTimeInput(attrs={"class": "sc-input", "type": "datetime-local"}),
            "ended_at": forms.DateTimeInput(attrs={"class": "sc-input", "type": "datetime-local"}),
        }


class WorkoutSessionFilterForm(forms.Form):
    """Form for filtering workout sessions."""

    title = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Filter by title"}),
    )
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )


# WorkoutEntry Forms
class WorkoutEntryForm(forms.ModelForm):
    """Form for creating and updating workout entries."""

    class Meta:
        model = WorkoutEntry
        fields = ["exercise", "set_number", "reps", "weight", "unit", "duration_seconds", "notes"]
        widgets = {
            "exercise": forms.Select(attrs={"class": "sc-input"}),
            "set_number": forms.NumberInput(attrs={"class": "sc-input"}),
            "reps": forms.NumberInput(attrs={"class": "sc-input"}),
            "weight": forms.NumberInput(attrs={"class": "sc-input", "step": "0.5"}),
            "unit": forms.Select(attrs={"class": "sc-input"}),
            "duration_seconds": forms.NumberInput(attrs={"class": "sc-input"}),
            "notes": forms.Textarea(attrs={"class": "sc-input", "rows": 2}),
        }


class WorkoutEntryCreateForm(forms.ModelForm):
    """Form for creating new workout entries."""

    class Meta:
        model = WorkoutEntry
        fields = ["exercise", "set_number", "reps", "weight", "unit"]
        widgets = {
            "exercise": forms.Select(attrs={"class": "sc-input"}),
            "set_number": forms.NumberInput(attrs={"class": "sc-input"}),
            "reps": forms.NumberInput(attrs={"class": "sc-input"}),
            "weight": forms.NumberInput(attrs={"class": "sc-input", "step": "0.5"}),
            "unit": forms.Select(attrs={"class": "sc-input"}),
        }


# WorkoutPartner Forms
class WorkoutPartnerForm(forms.ModelForm):
    """Form for managing workout partner relationships."""

    class Meta:
        model = WorkoutPartner
        fields = ["user"]
        widgets = {
            "user": forms.Select(attrs={"class": "sc-input"}),
        }


class WorkoutPartnerFilterForm(forms.Form):
    """Form for filtering workout partners."""

    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Search partners"}),
    )
