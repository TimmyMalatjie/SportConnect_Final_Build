from django import forms

from core.models import VisibilityModel
from .models import ConsentRecord, DataDeletionRequest, PrivacySetting

_SELECT = {"class": "sc-input"}


class PrivacySettingForm(forms.ModelForm):
    training_data_visibility = forms.ChoiceField(
        choices=VisibilityModel.Visibility.choices,
        required=False,
        initial=VisibilityModel.Visibility.PRIVATE,
        widget=forms.Select(attrs=_SELECT),
    )
    location_sharing = forms.ChoiceField(
        choices=PrivacySetting.LocationSharing.choices,
        required=False,
        initial=PrivacySetting.LocationSharing.APPROXIMATE,
        widget=forms.Select(attrs=_SELECT),
    )
    share_workouts = forms.BooleanField(required=False, initial=False)
    share_metrics = forms.BooleanField(required=False, initial=False)
    share_nutrition = forms.BooleanField(required=False, initial=False)
    share_sleep = forms.BooleanField(required=False, initial=False)
    share_recovery = forms.BooleanField(required=False, initial=False)
    share_body_composition = forms.BooleanField(required=False, initial=False)
    profile_visibility_posts = forms.ChoiceField(
        choices=PrivacySetting.ContentVisibility.choices,
        required=False,
        initial=PrivacySetting.ContentVisibility.PUBLIC,
        widget=forms.Select(attrs=_SELECT),
    )
    profile_visibility_metrics = forms.ChoiceField(
        choices=PrivacySetting.ContentVisibility.choices,
        required=False,
        initial=PrivacySetting.ContentVisibility.PRIVATE,
        widget=forms.Select(attrs=_SELECT),
    )
    profile_visibility_location = forms.ChoiceField(
        choices=PrivacySetting.ContentVisibility.choices,
        required=False,
        initial=PrivacySetting.ContentVisibility.CONNECTIONS,
        widget=forms.Select(attrs=_SELECT),
    )
    hide_achievements = forms.BooleanField(required=False)
    hide_training_stats = forms.BooleanField(required=False)
    hide_health_info = forms.BooleanField(required=False)
    hide_location = forms.BooleanField(required=False)
    hide_interests = forms.BooleanField(required=False)

    class Meta:
        model = PrivacySetting
        fields = [
            "visibility",
            "allow_messages",
            "show_online_status",
            "allow_health_data_sharing",
            "public_achievement_sharing",
            "training_data_visibility",
            "location_sharing",
        ]
        labels = {
            "visibility": "Profile visibility",
            "allow_messages": "Allow messages",
            "show_online_status": "Show online status",
            "allow_health_data_sharing": "Allow health data sharing",
        }
        help_texts = {
            "visibility": "Choose who can view your profile.",
            "allow_messages": "Let other members send you messages.",
            "show_online_status": "Show other members when you are active.",
            "allow_health_data_sharing": (
                "Allow health information to be shared with authorized "
                "connections. This is off by default."
            ),
            "public_achievement_sharing": "Allow achievements to be shown publicly.",
        }
        widgets = {
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "allow_messages": forms.CheckboxInput(),
            "show_online_status": forms.CheckboxInput(),
            "allow_health_data_sharing": forms.CheckboxInput(),
            "public_achievement_sharing": forms.CheckboxInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        categories = (self.instance.data_sharing_categories if self.instance else {}) or {}
        for category in (
            "workouts",
            "metrics",
            "nutrition",
            "sleep",
            "recovery",
            "body_composition",
        ):
            self.fields[f"share_{category}"].initial = bool(categories.get(category, False))
        if self.instance and self.instance.pk:
            content_visibility = self.instance.content_visibility_categories or {}
            for category in ("posts", "metrics", "location"):
                field_name = f"profile_visibility_{category}"
                if category in content_visibility:
                    self.fields[field_name].initial = content_visibility[category]
            hidden = set(self.instance.hidden_profile_sections or [])
            self.fields["hide_achievements"].initial = "achievements" in hidden
            self.fields["hide_training_stats"].initial = "training_stats" in hidden
            self.fields["hide_health_info"].initial = "health_info" in hidden
            self.fields["hide_location"].initial = "location" in hidden
            self.fields["hide_interests"].initial = "interests" in hidden

    def save(self, commit=True):
        setting = super().save(commit=False)
        setting.data_sharing_categories = {
            category: bool(self.cleaned_data.get(f"share_{category}", False))
            for category in (
                "workouts",
                "metrics",
                "nutrition",
                "sleep",
                "recovery",
                "body_composition",
            )
        }
        setting.content_visibility_categories = {
            "posts": self.cleaned_data.get("profile_visibility_posts", "public"),
            "metrics": self.cleaned_data.get("profile_visibility_metrics", "private"),
            "location": self.cleaned_data.get("profile_visibility_location", "connections"),
        }
        hidden = []
        for section, field_name in (
            ("achievements", "hide_achievements"),
            ("training_stats", "hide_training_stats"),
            ("health_info", "hide_health_info"),
            ("location", "hide_location"),
            ("interests", "hide_interests"),
        ):
            if self.cleaned_data.get(field_name):
                hidden.append(section)
        setting.hidden_profile_sections = hidden
        if commit:
            setting.save()
        return setting


class DataExportRequestForm(forms.Form):
    pass


class DataDeletionRequestForm(forms.ModelForm):
    class Meta:
        model = DataDeletionRequest
        fields = ["reason"]
        widgets = {"reason": forms.Textarea(attrs={"rows": 3})}


class ConsentRecordForm(forms.ModelForm):
    class Meta:
        model = ConsentRecord
        fields = ["consent_type", "is_granted", "version"]
