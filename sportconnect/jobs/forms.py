from django import forms

from .models import InterviewSchedule, JobAlert, JobApplication, JobListing, ReferenceRequest


class JobListingForm(forms.ModelForm):
    work_arrangement = forms.ChoiceField(
        choices=JobListing.WorkArrangement.choices,
        required=False,
        initial=JobListing.WorkArrangement.IN_PERSON,
    )
    experience_level = forms.ChoiceField(
        choices=JobListing.ExperienceLevel.choices,
        required=False,
        initial=JobListing.ExperienceLevel.ENTRY,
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
            "description": forms.Textarea(attrs={"rows": 5}),
            "requirements": forms.Textarea(attrs={"rows": 3}),
            "closes_on": forms.DateInput(attrs={"type": "date"}),
            "qualifications": forms.Textarea(attrs={"rows": 3}),
            "certifications_required": forms.Textarea(attrs={"rows": 3}),
            "benefits": forms.Textarea(attrs={"rows": 3}),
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
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "feedback": forms.Textarea(attrs={"rows": 3}),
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
        widgets = {"reference_text": forms.Textarea(attrs={"rows": 3})}
