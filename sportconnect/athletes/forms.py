"""
Athletes forms module.

ModelForms and FilterForms for athlete-related models.
"""

from django import forms
from django.conf import settings

from athletes.models import (
    BodyMeasurement,
    PerformanceMetric,
    PerformanceMetricType,
    PersonalRecord,
    Goal,
    GoalMilestone,
    TrainingLoadSnapshot,
    CompetitionEntry,
    CompetitionChecklistItem,
    CompetitionReflection,
)


# BodyMeasurement Forms
class BodyMeasurementForm(forms.ModelForm):
    """Form for creating and updating body measurements."""

    class Meta:
        model = BodyMeasurement
        fields = ["kind", "measured_on", "value", "unit"]
        widgets = {
            "kind": forms.Select(attrs={"class": "sc-input"}),
            "measured_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "unit": forms.Select(attrs={"class": "sc-input"}),
        }


class BodyMeasurementFilterForm(forms.Form):
    """Form for filtering body measurements."""

    kind = forms.MultipleChoiceField(
        choices=BodyMeasurement.Kind.choices,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )


# PerformanceMetric Forms
class PerformanceMetricForm(forms.ModelForm):
    """Form for creating and updating performance metrics."""

    class Meta:
        model = PerformanceMetric
        fields = ["metric_type", "recorded_on", "value", "source"]
        widgets = {
            "metric_type": forms.Select(attrs={"class": "sc-input"}),
            "recorded_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "source": forms.Select(attrs={"class": "sc-input"}),
        }


class PerformanceMetricFilterForm(forms.Form):
    """Form for filtering performance metrics."""

    metric_type = forms.ModelChoiceField(
        queryset=None,
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from athletes.models import PerformanceMetricType
        self.fields["metric_type"].queryset = PerformanceMetricType.objects.all()


# PersonalRecord Forms
class PersonalRecordForm(forms.ModelForm):
    """Form for creating and updating personal records."""

    class Meta:
        model = PersonalRecord
        fields = [
            "metric_type",
            "achieved_on",
            "value",
            "unit",
            "official_result_url",
            "timing_chip_id",
        ]
        widgets = {
            "metric_type": forms.Select(attrs={"class": "sc-input"}),
            "achieved_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "unit": forms.Select(attrs={"class": "sc-input"}),
            "official_result_url": forms.URLInput(attrs={"class": "sc-input"}),
            "timing_chip_id": forms.TextInput(attrs={"class": "sc-input"}),
        }


class PersonalRecordFilterForm(forms.Form):
    """Form for filtering personal records."""

    category = forms.ChoiceField(
        choices=[("", "All categories")]
        + list(PerformanceMetricType.Category.choices),
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )


# Goal Forms
class GoalForm(forms.ModelForm):
    """Form for creating and updating goals."""

    class Meta:
        model = Goal
        fields = ["title", "description", "target_value", "target_unit", "ends_on", "status"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 4}),
            "target_value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "target_unit": forms.Select(attrs={"class": "sc-input"}),
            "ends_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class GoalCreateForm(forms.ModelForm):
    """Form for creating new goals."""

    class Meta:
        model = Goal
        fields = ["title", "description", "target_value", "target_unit", "ends_on"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input", "placeholder": "Goal title"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 4, "placeholder": "Describe your goal"}),
            "target_value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "target_unit": forms.Select(attrs={"class": "sc-input"}),
            "ends_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
        }


class GoalUpdateForm(forms.ModelForm):
    """Form for updating goals."""

    class Meta:
        model = Goal
        fields = ["title", "description", "target_value", "target_unit", "ends_on", "status"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 4}),
            "target_value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "target_unit": forms.Select(attrs={"class": "sc-input"}),
            "ends_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class GoalFilterForm(forms.Form):
    """Form for filtering goals."""

    status = forms.MultipleChoiceField(
        choices=Goal.Status.choices,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    category = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Filter by category"}),
    )


# GoalMilestone Forms
class GoalMilestoneForm(forms.ModelForm):
    """Form for creating and updating goal milestones."""

    class Meta:
        model = GoalMilestone
        fields = ["title", "target_value", "completed_on"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "target_value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "completed_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
        }


class GoalMilestoneCreateForm(forms.ModelForm):
    """Form for creating new goal milestones."""

    class Meta:
        model = GoalMilestone
        fields = ["title", "target_value", "completed_on"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input", "placeholder": "Milestone title"}),
            "target_value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "completed_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
        }


# TrainingLoadSnapshot Forms
class TrainingLoadSnapshotForm(forms.ModelForm):
    """Form for creating training load snapshots."""

    class Meta:
        model = TrainingLoadSnapshot
        fields = ["recorded_on", "value", "unit", "source"]
        widgets = {
            "recorded_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "value": forms.NumberInput(attrs={"class": "sc-input", "step": "0.1"}),
            "unit": forms.Select(attrs={"class": "sc-input"}),
            "source": forms.Select(attrs={"class": "sc-input"}),
        }


# CompetitionEntry Forms
class CompetitionEntryForm(forms.ModelForm):
    """Form for creating and updating competition entries."""

    class Meta:
        model = CompetitionEntry
        fields = ["event", "status", "bib_number", "placement", "result_notes"]
        widgets = {
            "event": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "bib_number": forms.TextInput(attrs={"class": "sc-input"}),
            "placement": forms.NumberInput(attrs={"class": "sc-input", "min": "1"}),
            "result_notes": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }


class CompetitionEntryCreateForm(forms.ModelForm):
    """Form for creating new competition entries."""

    class Meta:
        model = CompetitionEntry
        fields = ["event", "bib_number"]
        widgets = {
            "event": forms.Select(attrs={"class": "sc-input", "placeholder": "Competition"}),
            "bib_number": forms.TextInput(attrs={"class": "sc-input", "placeholder": "Bib number"}),
        }


class CompetitionEntryFilterForm(forms.Form):
    """Form for filtering competition entries."""

    status = forms.MultipleChoiceField(
        choices=[
            ("planned", "Planned"),
            ("in_progress", "In Progress"),
            ("completed", "Completed"),
            ("cancelled", "Cancelled"),
        ],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )


# CompetitionChecklistItem Forms
class CompetitionChecklistItemForm(forms.ModelForm):
    """Form for creating and updating competition checklist items."""

    class Meta:
        model = CompetitionChecklistItem
        fields = ["title", "position", "is_completed"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input", "placeholder": "Task to complete"}),
            "position": forms.NumberInput(attrs={"class": "sc-input"}),
            "is_completed": forms.CheckboxInput(attrs={"class": "sc-input"}),
        }


# CompetitionReflection Forms
class CompetitionReflectionForm(forms.ModelForm):
    """Form for creating and updating competition reflections."""

    class Meta:
        model = CompetitionReflection
        fields = ["body", "rating"]
        widgets = {
            "body": forms.Textarea(attrs={"class": "sc-input", "rows": 4, "placeholder": "Reflect on the competition"}),
            "rating": forms.NumberInput(attrs={"class": "sc-input", "min": "1", "max": "5"}),
        }


class CompetitionReflectionCreateForm(forms.ModelForm):
    """Form for creating new competition reflections."""

    class Meta:
        model = CompetitionReflection
        fields = ["body", "rating"]
        widgets = {
            "body": forms.Textarea(attrs={"class": "sc-input", "rows": 3, "placeholder": "Reflect on the competition"}),
            "rating": forms.RadioSelect(
                choices=[(i, f"{i} stars") for i in range(1, 6)],
                attrs={"class": "sc-input"},
            ),
        }
