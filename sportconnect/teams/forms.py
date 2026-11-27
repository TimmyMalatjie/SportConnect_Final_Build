from django import forms
from django.contrib.auth import get_user_model

from .models import (
    AttendanceRecord,
    Fixture,
    Season,
    Team,
    TeamAnnouncement,
    TeamDocument,
    TeamMembership,
    TeamTrainingSession,
)

User = get_user_model()


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = [
            "name",
            "organization",
            "sport",
            "description",
            "home_venue",
            "visibility",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "home_venue": forms.Select(attrs={"class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "organization": forms.Select(attrs={"class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
        }


class TeamJoinForm(forms.Form):
    pass


class TeamMembershipForm(forms.ModelForm):
    user = forms.ModelChoiceField(
        queryset=User.objects.all(),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = TeamMembership
        fields = ["user", "role", "status", "jersey_number", "joined_on"]
        widgets = {
            "joined_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "role": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "jersey_number": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class FixtureForm(forms.ModelForm):
    class Meta:
        model = Fixture
        fields = [
            "season",
            "home_team",
            "away_team",
            "starts_at",
            "venue",
            "status",
            "home_score",
            "away_score",
        ]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "season": forms.Select(attrs={"class": "sc-input"}),
            "home_team": forms.Select(attrs={"class": "sc-input"}),
            "away_team": forms.Select(attrs={"class": "sc-input"}),
            "venue": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "home_score": forms.NumberInput(attrs={"class": "sc-input"}),
            "away_score": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class TeamTrainingSessionForm(forms.ModelForm):
    class Meta:
        model = TeamTrainingSession
        fields = ["title", "starts_at", "ends_at", "venue", "coach", "notes"]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "notes": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "venue": forms.Select(attrs={"class": "sc-input"}),
            "coach": forms.Select(attrs={"class": "sc-input"}),
        }


class AttendanceRecordForm(forms.ModelForm):
    class Meta:
        model = AttendanceRecord
        fields = ["user", "status"]
        widgets = {
            "user": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class SeasonForm(forms.ModelForm):
    class Meta:
        model = Season
        fields = ["name", "starts_on", "ends_on", "is_current"]
        widgets = {
            "starts_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "ends_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
        }


class TeamAnnouncementForm(forms.ModelForm):
    class Meta:
        model = TeamAnnouncement
        fields = ["title", "body", "published_at"]
        widgets = {
            "body": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "published_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
        }


class TeamDocumentForm(forms.ModelForm):
    upload = forms.FileField(widget=forms.FileInput(attrs={"class": "sc-input"}))
    title = forms.CharField(max_length=200, widget=forms.TextInput(attrs={"class": "sc-input"}))
    category = forms.ChoiceField(
        choices=[("", "—")] + list(TeamDocument.Category.choices),
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    position = forms.IntegerField(
        required=False,
        min_value=0,
        initial=0,
        widget=forms.NumberInput(attrs={"class": "sc-input", "min": 0}),
    )


class TeamDocumentUpdateForm(forms.ModelForm):
    class Meta:
        model = TeamDocument
        fields = ["title", "category", "position"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "category": forms.Select(attrs={"class": "sc-input"}),
            "position": forms.NumberInput(attrs={"class": "sc-input", "min": 0}),
        }

