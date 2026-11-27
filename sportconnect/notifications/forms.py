from django import forms

from .models import Notification, NotificationPreference

# Human-readable labels for each mutable kind
_KIND_LABELS = {
    Notification.Kind.MENTION: "Mentions",
    Notification.Kind.FOLLOW: "New followers",
    Notification.Kind.CONNECTION: "Connection requests",
    Notification.Kind.TRAINING_PARTNER: "Training partner requests",
    Notification.Kind.MESSAGE: "Direct messages",
    Notification.Kind.REACTION: "Reactions (likes etc.)",
    Notification.Kind.COMMENT: "Comments",
    Notification.Kind.SHARE: "Shares",
    Notification.Kind.BOOKING: "Booking updates",
    Notification.Kind.EVENT: "Event reminders",
    Notification.Kind.TOPIC: "Topic notifications",
    Notification.Kind.CHALLENGE: "Challenge invites & updates",
    Notification.Kind.TEAM: "Team updates",
    Notification.Kind.ACHIEVEMENT: "Achievement milestones",
    Notification.Kind.COMMUNITY_ANNOUNCEMENT: "Community announcements",
    Notification.Kind.LIVESTREAM: "Livestream notifications",
    Notification.Kind.MODERATION: "Moderation updates",
    Notification.Kind.MENTORSHIP: "Mentorship requests",
    Notification.Kind.ENCOURAGEMENT: "Encouragement messages",
    Notification.Kind.SYSTEM: "System notifications",
}


class NotificationPreferenceForm(forms.ModelForm):
    class Meta:
        model = NotificationPreference
        fields = [
            "email_enabled",
            "push_enabled",
            "in_app_enabled",
            "quiet_hours_start",
            "quiet_hours_end",
            "digest_enabled",
            "digest_frequency",
        ]
        widgets = {
            "quiet_hours_start": forms.TimeInput(attrs={"type": "time", "class": "sc-input"}),
            "quiet_hours_end": forms.TimeInput(attrs={"type": "time", "class": "sc-input"}),
            "digest_frequency": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        muted = set(self.instance.muted_kinds or [])
        for kind, label in _KIND_LABELS.items():
            self.fields[f"kind_{kind}"] = forms.BooleanField(
                label=label,
                required=False,
                initial=kind not in muted,
            )

    def kind_fields(self):
        """Yield (field, label) pairs for template rendering."""
        for kind in _KIND_LABELS:
            yield self[f"kind_{kind}"]

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.muted_kinds = [
            kind for kind in _KIND_LABELS
            if not self.cleaned_data.get(f"kind_{kind}", True)
        ]
        if commit:
            instance.save()
        return instance
