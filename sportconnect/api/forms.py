from django import forms

from .models import WebhookEndpoint
from .services import validate_webhook_url


EVENT_TYPE_CHOICES = [
    ("post.created", "Post created"),
    ("post.published", "Post published"),
    ("event.published", "Event published"),
]


class WebhookEndpointForm(forms.ModelForm):
    subscribed_events = forms.MultipleChoiceField(
        choices=EVENT_TYPE_CHOICES,
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "sc-input", "size": 5}),
        help_text="Event types to deliver, or leave blank for all.",
    )

    class Meta:
        model = WebhookEndpoint
        fields = ["url", "description", "is_active"]

    def clean_url(self):
        url = self.cleaned_data["url"]
        validate_webhook_url(url)
        return url

    def clean_subscribed_events(self):
        return list(self.cleaned_data.get("subscribed_events") or [])
