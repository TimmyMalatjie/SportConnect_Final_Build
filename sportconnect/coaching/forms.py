from django import forms
from django.contrib.auth import get_user_model

from .models import ClientMilestone, ClientNote, CoachingRelationship, TrainingPlanAssignment

User = get_user_model()


class CoachingRelationshipForm(forms.ModelForm):
    client = forms.ModelChoiceField(
        queryset=User.objects.all(),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = CoachingRelationship
        fields = ["client", "focus", "status", "started_on", "ended_on", "goals", "rate_amount", "rate_currency_code"]
        widgets = {
            "started_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "ended_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "goals": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "focus": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "rate_amount": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "rate_currency_code": forms.TextInput(attrs={"class": "sc-input", "maxlength": 3}),
        }


class ClientNoteForm(forms.ModelForm):
    class Meta:
        model = ClientNote
        fields = ["body", "is_private"]
        widgets = {"body": forms.Textarea(attrs={"rows": 3, "class": "sc-input"})}


class TrainingPlanAssignmentForm(forms.ModelForm):
    class Meta:
        model = TrainingPlanAssignment
        fields = ["plan", "assigned_on", "due_on", "status"]
        widgets = {
            "assigned_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "due_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "plan": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class ClientMilestoneForm(forms.ModelForm):
    class Meta:
        model = ClientMilestone
        fields = ["title", "description", "achieved_on", "achieved"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "achieved_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
        }
