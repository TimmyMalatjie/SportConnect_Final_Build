from django import forms
from django.contrib.contenttypes.models import ContentType

from .models import Appeal, ModerationAction, Report, Suspension


class ReportForm(forms.Form):
    """
    User-facing report form. content_type and object_id are passed as GET
    params and rendered as hidden fields; the user only picks reason + details.
    """
    content_type_str = forms.CharField(widget=forms.HiddenInput())  # "app.model"
    object_id = forms.IntegerField(widget=forms.HiddenInput())
    reason = forms.ChoiceField(
        choices=Report.Reason.choices,
        label="Reason for report",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    details = forms.CharField(
        required=False,
        label="Additional details (optional)",
        widget=forms.Textarea(attrs={"rows": 3, "class": "sc-input",
                                     "placeholder": "Describe the issue…"}),
    )

    def clean_content_type_str(self):
        value = self.cleaned_data["content_type_str"]
        try:
            app_label, model = value.split(".", 1)
            return ContentType.objects.get(app_label=app_label, model=model.lower())
        except (ValueError, ContentType.DoesNotExist) as exc:
            raise forms.ValidationError("Unknown content type.") from exc


class ModerationCaseActionForm(forms.Form):
    action = forms.ChoiceField(
        choices=ModerationAction.Action.choices,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    reason = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3, "class": "sc-input"})
    )


class AppealForm(forms.ModelForm):
    class Meta:
        model = Appeal
        fields = ["body"]
        labels = {"body": "Your appeal"}
        widgets = {"body": forms.Textarea(attrs={"rows": 4, "class": "sc-input",
                                                 "placeholder": "Explain why you believe this decision should be reviewed…"})}


class SuspensionCreateForm(forms.Form):
    username = forms.ModelChoiceField(
        queryset=None,
        label="User",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    reason = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3, "class": "sc-input"})
    )
    ends_at = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
        help_text="Leave blank for a permanent suspension.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model

        User = get_user_model()
        self.fields["username"].queryset = User.objects.order_by(
            "username"
        )
