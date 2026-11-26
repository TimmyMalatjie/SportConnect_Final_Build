from django import forms

from .models import WebhookEndpoint
from .services import validate_webhook_url


class WebhookEndpointForm(forms.ModelForm):
    subscribed_events = forms.CharField(
        required=False,
        help_text="Comma-separated event types, or leave blank for all.",
    )

    class Meta:
        model = WebhookEndpoint
        fields = ["url", "description", "is_active"]

    def clean_url(self):
        url = self.cleaned_data["url"]
        validate_webhook_url(url)
        return url

    def clean_subscribed_events(self):
        raw = self.cleaned_data.get("subscribed_events", "")
        if isinstance(raw, list):
            return raw
        items = [x.strip() for x in str(raw).split(",") if x.strip()]
        return items
