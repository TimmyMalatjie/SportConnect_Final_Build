from django import forms

from .models import (
    EvaluationForm,
    RecruitmentApplication,
    RecruitmentPost,
    TrialInvitation,
    TrialSession,
)


class RecruitmentPostForm(forms.ModelForm):
    required_skills_text = forms.CharField(
        required=False,
        label="Required skills",
        help_text="Comma-separated skills",
        widget=forms.TextInput(attrs={"class": "sc-input"}),
    )
    experience_level = forms.ChoiceField(
        choices=RecruitmentPost.ExperienceLevel.choices,
        required=False,
        initial=RecruitmentPost.ExperienceLevel.ANY,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    class Meta:
        model = RecruitmentPost
        fields = [
            "title",
            "post_kind",
            "description",
            "requirements",
            "positions",
            "age_min",
            "age_max",
            "deadline_on",
            "trial_on",
            "trial_venue",
            "team",
            "visibility",
            "status",
            "availability",
            "experience_level",
            "goal_alignment",
            "personality_fit",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5, "class": "sc-input"}),
            "requirements": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "deadline_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "trial_on": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "positions": forms.NumberInput(attrs={"class": "sc-input"}),
            "age_min": forms.NumberInput(attrs={"class": "sc-input"}),
            "age_max": forms.NumberInput(attrs={"class": "sc-input"}),
            "post_kind": forms.Select(attrs={"class": "sc-input"}),
            "trial_venue": forms.Select(attrs={"class": "sc-input"}),
            "team": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["required_skills_text"].initial = ", ".join(
                self.instance.required_skills or []
            )

    def save(self, commit=True):
        post = super().save(commit=False)
        post.required_skills = [
            skill.strip()
            for skill in self.cleaned_data.get("required_skills_text", "").split(",")
            if skill.strip()
        ]
        if commit:
            post.save()
        return post


class RecruitmentApplicationForm(forms.ModelForm):
    class Meta:
        model = RecruitmentApplication
        fields = ["message", "position"]
        widgets = {
            "message": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "position": forms.TextInput(attrs={"class": "sc-input"}),
        }


class TrialSessionForm(forms.ModelForm):
    class Meta:
        model = TrialSession
        fields = ["title", "starts_at", "ends_at", "venue", "capacity", "status"]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "venue": forms.Select(attrs={"class": "sc-input"}),
            "capacity": forms.NumberInput(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class TrialInvitationForm(forms.ModelForm):
    class Meta:
        model = TrialInvitation
        fields = ["application", "trial_session", "status"]
        widgets = {
            "application": forms.Select(attrs={"class": "sc-input"}),
            "trial_session": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, post=None, **kwargs):
        super().__init__(*args, **kwargs)
        if post is not None:
            self.fields["application"].queryset = post.applications.all()
            self.fields["trial_session"].queryset = post.trial_sessions.all()


class EvaluationFormForm(forms.ModelForm):
    criteria_text = forms.CharField(
        required=False,
        label="Criteria",
        help_text="One per line: name | weight | description",
        widget=forms.Textarea(attrs={"rows": 5}),
    )

    class Meta:
        model = EvaluationForm
        fields = ["name", "instructions"]
        widgets = {
            "instructions": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["criteria_text"].initial = "\n".join(
                f"{c.name} | {c.weight} | {c.description}"
                for c in self.instance.criteria.all()
            )

    def save(self, commit=True):
        form = super().save(commit=False)
        if commit:
            form.save()
            self._save_criteria(form)
        return form

    def _save_criteria(self, form):
        form.criteria.all().delete()
        for position, line in enumerate(
            self.cleaned_data.get("criteria_text", "").splitlines()
        ):
            line = line.strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split("|")]
            name = parts[0]
            if not name:
                continue
            try:
                weight = parts[1] if len(parts) > 1 and parts[1] else "1"
                from decimal import Decimal, InvalidOperation
                weight = Decimal(weight)
            except (InvalidOperation, ValueError):
                weight = Decimal("1")
            description = parts[2] if len(parts) > 2 else ""
            from .models import EvaluationCriterion
            EvaluationCriterion.objects.create(
                form=form,
                name=name[:200],
                description=description,
                weight=weight,
                position=position,
            )
