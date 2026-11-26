from django import forms

from .models import AdPlacement, Referral, RevenueShare, Sponsor


class SponsorForm(forms.ModelForm):
    class Meta:
        model = Sponsor
        fields = ["name", "website_url", "logo_asset", "contact_email", "is_active"]


class ReferralGenerateForm(forms.Form):
    pass


class ReferralAttributeForm(forms.Form):
    code = forms.CharField(max_length=50)


class AdPlacementForm(forms.ModelForm):
    class Meta:
        model = AdPlacement
        fields = [
            "sponsor", "kind", "slot", "status", "title", "body",
            "target_url", "image_asset", "sponsored_object_type",
            "sponsored_object_id", "target_sports", "target_interests",
            "target_province", "starts_at", "ends_at", "is_active",
        ]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "body": forms.Textarea(attrs={"rows": 3}),
        }


class AdPlacementSubmitForm(forms.ModelForm):
    class Meta:
        model = AdPlacement
        fields = [
            "sponsor", "kind", "slot", "title", "body",
            "target_url", "starts_at", "ends_at",
        ]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "body": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sponsor"].queryset = Sponsor.objects.filter(is_active=True)


class RevenueShareForm(forms.ModelForm):
    class Meta:
        model = RevenueShare
        fields = [
            "owner", "period_start", "period_end", "gross_amount",
            "rate_percent", "amount", "currency_code", "status",
            "paid_at", "notes",
        ]
        widgets = {
            "period_start": forms.DateInput(attrs={"type": "date"}),
            "period_end": forms.DateInput(attrs={"type": "date"}),
            "paid_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }
