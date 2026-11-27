"""Gamification forms module."""
from django import forms
from django.utils.text import slugify
from gamification.models import Badge, Leaderboard, LevelDefinition


class BadgeForm(forms.ModelForm):
    class Meta:
        model = Badge
        fields = ["name", "description", "icon_asset", "criterion", "points_value"]
        labels = {
            "name": "Badge name",
            "description": "Description",
            "icon_asset": "Badge icon",
            "criterion": "Award criterion",
            "points_value": "Points",
        }
        help_texts = {
            "criterion": "Explain what a member must do to earn this badge.",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 2}),
            "criterion": forms.TextInput(attrs={"class": "sc-input"}),
            "icon_asset": forms.Select(attrs={"class": "sc-input"}),
            "points_value": forms.NumberInput(attrs={"class": "sc-input", "min": 0}),
        }

    def save(self, commit=True):
        badge = super().save(commit=False)
        if not badge.slug:
            base_slug = slugify(badge.name) or "badge"
            slug = base_slug
            suffix = 2
            while Badge.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{suffix}"
                suffix += 1
            badge.slug = slug
        if commit:
            badge.save()
            self.save_m2m()
        return badge


class LevelDefinitionForm(forms.ModelForm):
    """Form for creating level definitions."""
    class Meta:
        model = LevelDefinition
        fields = ["level", "name", "min_points", "max_points"]
        widgets = {
            "level": forms.NumberInput(attrs={"class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "min_points": forms.NumberInput(attrs={"class": "sc-input"}),
            "max_points": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class LeaderboardForm(forms.ModelForm):
    scope_object_type = forms.ChoiceField(
        choices=[
            ("", "—"),
            ("team", "Team"),
            ("community", "Community"),
            ("sport", "Sport"),
            ("organization", "Organization"),
            ("event", "Event"),
            ("challenge", "Challenge"),
        ],
        required=False,
        label="Scoped object type",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = Leaderboard
        fields = [
            "name",
            "scope",
            "scope_object_type",
            "scope_object_id",
            "period",
        ]
        labels = {
            "name": "Leaderboard name",
            "scope": "Scope",
            "scope_object_type": "Scoped object type",
            "scope_object_id": "Scoped object ID",
            "period": "Time period",
        }
        help_texts = {
            "scope_object_type": "Optional model label, such as team or community.",
            "scope_object_id": "Optional ID for the scoped team, community or other object.",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "scope": forms.Select(attrs={"class": "sc-input"}),
            "scope_object_type": forms.Select(attrs={"class": "sc-input"}),
            "scope_object_id": forms.NumberInput(attrs={"class": "sc-input"}),
            "period": forms.Select(attrs={"class": "sc-input"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        scope_object_type = cleaned_data.get("scope_object_type", "").strip()
        scope_object_id = cleaned_data.get("scope_object_id")
        scope = cleaned_data.get("scope")

        if bool(scope_object_type) != bool(scope_object_id):
            raise forms.ValidationError(
                "Provide both the scoped object type and ID, or leave both blank."
            )
        if scope == Leaderboard.Scope.GLOBAL and (
            scope_object_type or scope_object_id
        ):
            raise forms.ValidationError(
                "Global leaderboards cannot target a specific object."
            )
        return cleaned_data

    def save(self, commit=True):
        leaderboard = super().save(commit=False)
        if not leaderboard.slug:
            base_slug = slugify(leaderboard.name) or "leaderboard"
            slug = base_slug
            suffix = 2
            while Leaderboard.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{suffix}"
                suffix += 1
            leaderboard.slug = slug
        if commit:
            leaderboard.save()
            self.save_m2m()
        return leaderboard
