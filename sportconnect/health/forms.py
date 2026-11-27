from django import forms
from django.contrib.auth import get_user_model

from .models import (
    Allergy,
    EmergencyContact,
    HealthDataShare,
    InjuryRecord,
    InsuranceDetail,
    MedicalClearance,
    MedicalProfile,
    Medication,
    PhysioSessionNote,
    RehabilitationLog,
    RehabilitationProgram,
    Vaccination,
)

User = get_user_model()


class MedicalProfileForm(forms.ModelForm):
    class Meta:
        model = MedicalProfile
        fields = ["blood_type", "notes"]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "blood_type": forms.Select(attrs={"class": "sc-input"}),
        }


class InjuryRecordForm(forms.ModelForm):
    class Meta:
        model = InjuryRecord
        fields = ["title", "body_part", "description", "severity", "occurred_on", "recovered_on"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "occurred_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "recovered_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "body_part": forms.Select(attrs={"class": "sc-input"}),
            "severity": forms.Select(attrs={"class": "sc-input"}),
        }


_SCOPE_KEYS = (
    "profile",
    "injuries",
    "medications",
    "allergies",
    "vaccinations",
    "clearances",
    "emergency",
    "physio_notes",
    "rehabilitation",
)


class HealthDataShareForm(forms.ModelForm):
    recipient = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    consent_confirmed = forms.BooleanField(
        required=True,
        label="I consent to sharing my health data with this person for the stated purpose.",
    )
    scope_profile = forms.BooleanField(required=False, initial=True)
    scope_injuries = forms.BooleanField(required=False)
    scope_medications = forms.BooleanField(required=False)
    scope_allergies = forms.BooleanField(required=False)
    scope_vaccinations = forms.BooleanField(required=False)
    scope_clearances = forms.BooleanField(required=False)
    scope_emergency = forms.BooleanField(required=False)
    scope_physio_notes = forms.BooleanField(required=False)
    scope_rehabilitation = forms.BooleanField(required=False)
    access_level = forms.ChoiceField(
        choices=HealthDataShare.AccessLevel.choices,
        required=False,
        initial=HealthDataShare.AccessLevel.VIEW,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = HealthDataShare
        fields = [
            "recipient",
            "purpose",
            "granted_on",
            "expires_on",
            "access_level",
            "emergency_access",
        ]
        widgets = {
            "granted_on": forms.DateInput(attrs={"type": "date"}),
            "expires_on": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, exclude_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._exclude_user = exclude_user
        self.fields["recipient"].queryset = (
            User.objects.filter(is_active=True)
            .exclude(pk=exclude_user.pk if exclude_user else 0)
            .order_by("username")
        )
        scope = (self.instance.data_scope if self.instance.pk else {}) or {}
        for key in _SCOPE_KEYS:
            if key in scope:
                self.fields[f"scope_{key}"].initial = bool(scope[key])

    def clean_recipient(self):
        recipient = self.cleaned_data["recipient"]
        if self._exclude_user and recipient.pk == self._exclude_user.pk:
            raise forms.ValidationError("You cannot share health data with yourself.")
        return recipient

    def scope_dict(self):
        return {
            key: bool(self.cleaned_data.get(f"scope_{key}", False))
            for key in _SCOPE_KEYS
        }

    def save(self, commit=True):
        share = super().save(commit=False)
        share.data_scope = self.scope_dict()
        share.access_level = (
            self.cleaned_data.get("access_level")
            or HealthDataShare.AccessLevel.VIEW
        )
        if commit:
            share.save()
        return share


class AllergyForm(forms.ModelForm):
    class Meta:
        model = Allergy
        fields = ["substance", "severity", "notes"]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 2, "class": "sc-input"}),
            "substance": forms.TextInput(attrs={"class": "sc-input"}),
            "severity": forms.Select(attrs={"class": "sc-input"}),
        }


class MedicationForm(forms.ModelForm):
    class Meta:
        model = Medication
        fields = ["name", "dosage", "frequency", "started_on", "ended_on", "is_current"]
        widgets = {
            "started_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "ended_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "dosage": forms.TextInput(attrs={"class": "sc-input"}),
            "frequency": forms.Select(attrs={"class": "sc-input"}),
        }


class VaccinationForm(forms.ModelForm):
    class Meta:
        model = Vaccination
        fields = ["name", "administered_on", "next_due_on"]
        widgets = {
            "administered_on": forms.DateInput(attrs={"type": "date"}),
            "next_due_on": forms.DateInput(attrs={"type": "date"}),
        }


class EmergencyContactForm(forms.ModelForm):
    class Meta:
        model = EmergencyContact
        fields = ["name", "relationship", "phone"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "relationship": forms.Select(attrs={"class": "sc-input"}),
            "phone": forms.TextInput(attrs={"class": "sc-input"}),
        }

    def clean_phone(self):
        from core.validators import normalize_phone_number, validate_phone_number

        phone = self.cleaned_data.get("phone", "")
        validate_phone_number(phone)
        return normalize_phone_number(phone) or phone


class InsuranceDetailForm(forms.ModelForm):
    class Meta:
        model = InsuranceDetail
        fields = ["provider_name", "medical_scheme", "policy_number", "member_number"]


class MedicalClearanceForm(forms.ModelForm):
    class Meta:
        model = MedicalClearance
        fields = ["cleared_for", "issued_on", "expires_on", "practitioner", "notes"]
        widgets = {
            "issued_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "expires_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "notes": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "cleared_for": forms.TextInput(attrs={"class": "sc-input"}),
            "practitioner": forms.Select(attrs={"class": "sc-input"}),
        }


class PhysioSessionNoteForm(forms.ModelForm):
    class Meta:
        model = PhysioSessionNote
        fields = ["session_on", "notes"]
        widgets = {
            "session_on": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }


class RehabilitationProgramForm(forms.ModelForm):
    class Meta:
        model = RehabilitationProgram
        fields = ["name", "goal", "starts_on", "ends_on", "status"]
        widgets = {
            "goal": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "starts_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "ends_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class RehabilitationLogForm(forms.ModelForm):
    class Meta:
        model = RehabilitationLog
        fields = ["program", "logged_on", "exercises_done", "notes"]
        widgets = {
            "logged_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "exercises_done": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "notes": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "program": forms.Select(attrs={"class": "sc-input"}),
        }
