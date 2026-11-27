from django import forms

from .models import (
    DailyActivitySummary,
    NutritionLogEntry,
    RecoveryMetric,
    SleepRecord,
    WearableConnection,
)


class WearableConnectForm(forms.Form):
    provider = forms.ChoiceField(
        choices=WearableConnection.Provider.choices,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )


class SleepRecordForm(forms.ModelForm):
    class Meta:
        model = SleepRecord
        fields = ["recorded_on", "duration_minutes", "quality"]
        widgets = {
            "recorded_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "duration_minutes": forms.NumberInput(attrs={"class": "sc-input"}),
            "quality": forms.NumberInput(attrs={"class": "sc-input", "min": 1, "max": 5}),
        }


class RecoveryMetricForm(forms.ModelForm):
    class Meta:
        model = RecoveryMetric
        fields = ["metric", "recorded_on", "value", "unit"]
        widgets = {
            "metric": forms.Select(attrs={"class": "sc-input"}),
            "unit": forms.Select(attrs={"class": "sc-input"}),
            "recorded_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "value": forms.NumberInput(attrs={"class": "sc-input", "step": "any"}),
        }


class NutritionLogEntryForm(forms.ModelForm):
    class Meta:
        model = NutritionLogEntry
        fields = [
            "logged_on", "meal_type", "description", "calories",
            "protein_g", "carbohydrate_g", "fat_g",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 2, "class": "sc-input"}),
            "logged_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "meal_type": forms.Select(attrs={"class": "sc-input"}),
        }


class DailyActivitySummaryForm(forms.ModelForm):
    class Meta:
        model = DailyActivitySummary
        fields = ["date", "steps", "distance_m", "calories", "active_minutes"]
