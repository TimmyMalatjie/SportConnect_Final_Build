"""Analytics forms module."""
from django import forms


class AnalyticsFilterForm(forms.Form):
    """Form for filtering analytics data."""
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    metric_type = forms.ChoiceField(
        choices=[
            ("views", "Views"),
            ("impressions", "Impressions"),
            ("conversions", "Conversions"),
        ],
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    range = forms.ChoiceField(
        choices=[
            ("", "All time"),
            ("7d", "Last 7 days"),
            ("30d", "Last 30 days"),
            ("90d", "Last 90 days"),
            ("365d", "Last year"),
        ],
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError(
                "The start date must be on or before the end date."
            )
        return cleaned_data


class DailyMetricFilterForm(forms.Form):
    """Form for filtering daily metrics."""
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    metric_name = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "e.g. new_users"}),
    )
