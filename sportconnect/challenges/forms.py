from django import forms

from .models import Challenge, ChallengeEntry, ChallengeFundraiser, ChallengeTeam


class FundraiserDonationForm(forms.Form):
    amount = forms.DecimalField(
        max_digits=12, decimal_places=2, min_value=0.01,
        widget=forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "class": "sc-input"}),
    )
    message = forms.CharField(
        required=False, max_length=300,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Optional message"}),
    )


class ChallengeForm(forms.ModelForm):
    class Meta:
        model = Challenge
        fields = [
            "title",
            "sport",
            "challenge_type",
            "join_policy",
            "description",
            "visibility",
            "status",
            "starts_on",
            "ends_on",
            "goal_value",
            "goal_unit",
            "gps_verification_required",
            "flexible_completion",
            "global_participation",
            "local_impact_description",
            "medal_available",
            "swag_available",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "challenge_type": forms.Select(attrs={"class": "sc-input"}),
            "join_policy": forms.Select(attrs={"class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "starts_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "ends_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "goal_value": forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "sc-input"}),
            "goal_unit": forms.Select(attrs={"class": "sc-input"}),
            "local_impact_description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        starts_on = cleaned_data.get("starts_on")
        ends_on = cleaned_data.get("ends_on")
        if starts_on and ends_on and ends_on <= starts_on:
            self.add_error("ends_on", "End date must be after the start date.")
        goal_value = cleaned_data.get("goal_value")
        if goal_value is not None and goal_value <= 0:
            self.add_error("goal_value", "Goal value must be greater than zero.")
        return cleaned_data


class ChallengeFilterForm(forms.Form):
    q = forms.CharField(
        required=False, label="",
        widget=forms.TextInput(attrs={"placeholder": "Search challenges…", "class": "sc-input"}),
    )
    challenge_type = forms.ChoiceField(
        required=False,
        choices=[("", "All types")] + list(Challenge.ChallengeType.choices),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses")] + list(Challenge.Status.choices),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )


class ChallengeEntryForm(forms.ModelForm):
    class Meta:
        model = ChallengeEntry
        fields = ["value", "unit", "logged_on", "note", "attachment"]
        widgets = {
            "logged_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "value": forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "sc-input"}),
            "unit": forms.TextInput(attrs={"class": "sc-input", "placeholder": "e.g. km, workouts"}),
            "note": forms.Textarea(attrs={"rows": 2, "class": "sc-input"}),
            "attachment": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, user=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from media.models import MediaAsset
        if user is not None and user.is_authenticated:
            self.fields["attachment"].queryset = MediaAsset.objects.filter(
                owner=user
            ).order_by("-created_at")[:100]
        else:
            self.fields["attachment"].queryset = MediaAsset.objects.none()


class ChallengeTeamForm(forms.ModelForm):
    class Meta:
        model = ChallengeTeam
        fields = ["team"]
        widgets = {
            "team": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from teams.models import Team
        self.fields["team"].queryset = Team.objects.order_by("name")


class ChallengeFundraiserForm(forms.ModelForm):
    class Meta:
        model = ChallengeFundraiser
        fields = ["title", "description", "goal_amount", "raised_amount", "currency_code"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "goal_amount": forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "sc-input"}),
            "raised_amount": forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "sc-input"}),
            "currency_code": forms.TextInput(attrs={"class": "sc-input", "maxlength": 3}),
        }
