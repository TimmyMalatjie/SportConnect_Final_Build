from django import forms

from .models import VerificationDocument, VerificationRequest


class VerificationRequestForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        self.fields["witness"].queryset = get_user_model().objects.filter(is_active=True).order_by("username")
        self.fields["timing_chip_data"].widget = forms.Textarea(
            attrs={
                "class": "sc-input",
                "rows": 3,
                "placeholder": '{"chip_id":"...", "official_time":"..."}',
            }
        )
        self.fields["official_result_url"].widget = forms.URLInput(
            attrs={"class": "sc-input", "placeholder": "Official event result URL"}
        )
        self.fields["organizer_confirmed"].widget = forms.CheckboxInput(
            attrs={"class": "sc-input"}
        )

    class Meta:
        model = VerificationRequest
        fields = [
            "kind",
            "official_result_url",
            "witness",
            "timing_chip_data",
            "organizer_confirmed",
        ]
        widgets = {
            "kind": forms.Select(attrs={"class": "sc-input"}),
        }


class VerificationDocumentForm(forms.ModelForm):
    class Meta:
        model = VerificationDocument
        fields = ["file", "document_type"]
        labels = {
            "file": "Evidence file",
            "document_type": "Document type",
        }
        widgets = {
            "file": forms.ClearableFileInput(attrs={"class": "sc-input"}),
            "document_type": forms.TextInput(
                attrs={"class": "sc-input", "placeholder": "e.g. Certificate"}
            ),
        }


class VerificationReviewForm(forms.Form):
    action = forms.ChoiceField(
        choices=[("approve", "Approve"), ("reject", "Reject")],
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    note = forms.CharField(
        required=False,
        label="Review note",
        widget=forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
    )
