from django import forms

from .models import InterviewSchedule, JobAlert, JobApplication, JobListing, ReferenceRequest


class JobListingForm(forms.ModelForm):
    work_arrangement = forms.ChoiceField(
        choices=JobListing.WorkArrangement.choices,
        required=False,
        initial=JobListing.WorkArrangement.IN_PERSON,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    experience_level = forms.ChoiceField(
        choices=JobListing.ExperienceLevel.choices,
        required=False,
        initial=JobListing.ExperienceLevel.ENTRY,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    class Meta:
        model = JobListing
        fields = [
            "title",
            "listing_type",
            "description",
            "requirements",
            "location_text",
            "city",
            "salary_min_amount",
            "salary_max_amount",
            "application_email",
            "application_url",
            "closes_on",
            "work_arrangement",
            "experience_level",
            "compensation_structure",
            "qualifications",
            "certifications_required",
            "benefits",
            "company_size",
            "employer_type",
            "gig_category",
            "visibility",
            "status",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5, "class": "sc-input"}),
            "requirements": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "closes_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "qualifications": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "certifications_required": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "benefits": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "location_text": forms.TextInput(attrs={"class": "sc-input"}),
            "application_email": forms.EmailInput(attrs={"class": "sc-input"}),
            "application_url": forms.URLInput(attrs={"class": "sc-input"}),
            "salary_min_amount": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "salary_max_amount": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "listing_type": forms.Select(attrs={"class": "sc-input"}),
            "city": forms.Select(attrs={"class": "sc-input"}),
            "compensation_structure": forms.Select(attrs={"class": "sc-input"}),
            "company_size": forms.Select(attrs={"class": "sc-input"}),
            "employer_type": forms.Select(attrs={"class": "sc-input"}),
            "gig_category": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class JobApplicationForm(forms.ModelForm):
    resume_file = forms.FileField(required=False)

    class Meta:
        model = JobApplication
        fields = ["cover_letter"]
        widgets = {"cover_letter": forms.Textarea(attrs={"rows": 5})}


class JobAlertForm(forms.ModelForm):
    class Meta:
        model = JobAlert
        fields = [
            "keywords",
            "city",
            "listing_type",
            "work_arrangement",
            "experience_level",
            "is_active",
            "email_enabled",
            "push_enabled",
        ]
        widgets = {
            "keywords": forms.TextInput(attrs={"class": "sc-input"}),
            "city": forms.Select(attrs={"class": "sc-input"}),
            "listing_type": forms.Select(attrs={"class": "sc-input"}),
            "work_arrangement": forms.Select(attrs={"class": "sc-input"}),
            "experience_level": forms.Select(attrs={"class": "sc-input"}),
        }


class InterviewScheduleForm(forms.ModelForm):
    class Meta:
        model = InterviewSchedule
        fields = [
            "interviewer",
            "starts_at",
            "ends_at",
            "location_text",
            "meeting_url",
            "status",
            "feedback",
        ]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "feedback": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "interviewer": forms.Select(attrs={"class": "sc-input"}),
            "location_text": forms.TextInput(attrs={"class": "sc-input"}),
            "meeting_url": forms.URLInput(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class ReferenceRequestForm(forms.ModelForm):
    class Meta:
        model = ReferenceRequest
        fields = [
            "referee_name",
            "referee_email",
            "referee_phone",
            "relationship",
            "status",
            "reference_text",
        ]
        widgets = {
            "reference_text": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "referee_name": forms.TextInput(attrs={"class": "sc-input"}),
            "referee_email": forms.EmailInput(attrs={"class": "sc-input"}),
            "referee_phone": forms.TextInput(attrs={"class": "sc-input"}),
            "relationship": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }
