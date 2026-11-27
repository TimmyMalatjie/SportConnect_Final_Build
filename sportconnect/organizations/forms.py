"""Organizations forms module - forms for organization models."""

from django import forms
from organizations.models import Organization, OrganizationMembership


class OrganizationForm(forms.ModelForm):
    """Form for creating and updating organizations."""
    class Meta:
        model = Organization
        fields = ["name", "organization_type", "province", "description", "logo", "website"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "organization_type": forms.Select(attrs={"class": "sc-input"}),
            "province": forms.Select(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "logo": forms.FileInput(attrs={"class": "sc-input"}),
            "website": forms.URLInput(attrs={"class": "sc-input"}),
        }


class OrganizationCreateForm(forms.ModelForm):
    """Form for creating new organizations."""
    class Meta:
        model = Organization
        fields = ["name", "organization_type", "province", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input", "placeholder": "Organization name"}),
            "organization_type": forms.Select(attrs={"class": "sc-input"}),
            "province": forms.Select(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }


class OrganizationUpdateForm(forms.ModelForm):
    """Form for updating organizations."""
    class Meta:
        model = Organization
        fields = ["name", "organization_type", "province", "description", "logo", "website"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "organization_type": forms.Select(attrs={"class": "sc-input"}),
            "province": forms.Select(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "logo": forms.FileInput(attrs={"class": "sc-input"}),
            "website": forms.URLInput(attrs={"class": "sc-input"}),
        }
