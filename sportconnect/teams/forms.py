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
            "description": forms.Textarea(attrs={"rows": 4}),
            "home_venue": forms.Select(attrs={"class": "sc-input"}),
        }


class TeamJoinForm(forms.Form):
    pass


class TeamMembershipForm(forms.ModelForm):
    user = forms.ModelChoiceField(queryset=User.objects.all())

    class Meta:
        model = TeamMembership
        fields = ["user", "role", "status", "jersey_number", "joined_on"]
        widgets = {"joined_on": forms.DateInput(attrs={"type": "date"})}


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
        widgets = {"starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"})}


class TeamTrainingSessionForm(forms.ModelForm):
    class Meta:
        model = TeamTrainingSession
        fields = ["title", "starts_at", "ends_at", "venue", "coach", "notes"]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }


class AttendanceRecordForm(forms.ModelForm):
    class Meta:
        model = AttendanceRecord
        fields = ["user", "status"]


class SeasonForm(forms.ModelForm):
    class Meta:
        model = Season
        fields = ["name", "starts_on", "ends_on", "is_current"]
        widgets = {
            "starts_on": forms.DateInput(attrs={"type": "date"}),
            "ends_on": forms.DateInput(attrs={"type": "date"}),
        }


class TeamAnnouncementForm(forms.ModelForm):
    class Meta:
        model = TeamAnnouncement
        fields = ["title", "body", "published_at"]
        widgets = {
            "body": forms.Textarea(attrs={"rows": 4}),
            "published_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }


class TeamDocumentForm(forms.ModelForm):
    upload = forms.FileField()
    title = forms.CharField(max_length=200)
    category = forms.CharField(max_length=50, required=False)
    position = forms.IntegerField(required=False, min_value=0, initial=0)


class TeamDocumentUpdateForm(forms.ModelForm):
    class Meta:
        model = TeamDocument
        fields = ["title", "category", "position"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "category": forms.TextInput(attrs={"class": "sc-input"}),
            "position": forms.NumberInput(attrs={"class": "sc-input", "min": 0}),
        }

