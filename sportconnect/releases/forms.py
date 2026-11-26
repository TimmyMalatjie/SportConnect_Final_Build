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
        }


class ReleaseNotePublishForm(forms.Form):
    pass
