from django import forms

from .models import (
    DailyActivitySummary,
    NutritionLogEntry,
    RecoveryMetric,
    SleepRecord,
    WearableConnection,
)


class WearableConnectForm(forms.Form):
    provider = forms.ChoiceField(choices=WearableConnection.Provider.choices)


class SleepRecordForm(forms.ModelForm):
    class Meta:
        model = SleepRecord
        fields = ["recorded_on", "duration_minutes", "quality"]


class RecoveryMetricForm(forms.ModelForm):
    class Meta:
        model = RecoveryMetric
        fields = ["metric", "recorded_on", "value", "unit"]


class NutritionLogEntryForm(forms.ModelForm):
    class Meta:
        model = NutritionLogEntry
        fields = [
            "logged_on", "meal_type", "description", "calories",
            "protein_g", "carbohydrate_g", "fat_g",
        ]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}


class DailyActivitySummaryForm(forms.ModelForm):
    class Meta:
        model = DailyActivitySummary
        fields = ["date", "steps", "distance_m", "calories", "active_minutes"]
