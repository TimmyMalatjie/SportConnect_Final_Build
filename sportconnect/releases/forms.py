from django import forms

from .models import ReleaseNote


class ReleaseNoteForm(forms.ModelForm):
    class Meta:
        model = ReleaseNote
        fields = [
            "title",
            "summary",
            "body",
            "version",
            "audience",
            "visibility",
        ]
        widgets = {
            "body": forms.Textarea(attrs={"rows": 10}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "summary": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "version": forms.TextInput(attrs={"class": "sc-input"}),
            "audience": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
        }


class ReleaseNotePublishForm(forms.Form):
    pass
