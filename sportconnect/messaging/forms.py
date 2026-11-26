from django import forms
from django.contrib.auth import get_user_model

from .models import Conversation, Message, MessageRequest

User = get_user_model()


class MessageForm(forms.Form):
    body = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "class": "sc-input", "placeholder": "Type a message…"}),
    )


class MessageEditForm(forms.Form):
    body = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
    )


class ConversationForm(forms.Form):
    recipient = forms.ModelChoiceField(
        queryset=User.objects.all(),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "rows": 2,
            "class": "sc-input",
            "placeholder": "Optional note (sent with your request if they don't know you)",
        }),
    )


class ConversationUpdateForm(forms.ModelForm):
    add_members = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "sc-input", "size": 6}),
    )
    remove_members = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
    )

    class Meta:
        model = Conversation
        fields = ["title"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        active_ids = self.instance.participants.filter(
            left_at__isnull=True
        ).values_list("user_id", flat=True)
        self.fields["add_members"].queryset = (
            User.objects.exclude(pk__in=active_ids)
            .exclude(pk=user.pk)
            .order_by("username")
        )
        self.fields["remove_members"].queryset = (
            User.objects.filter(pk__in=active_ids)
            .exclude(pk=user.pk)
            .order_by("username")
        )


class GroupConversationForm(forms.Form):
    title = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Group name"}),
    )
    participants = forms.ModelMultipleChoiceField(
        queryset=User.objects.all(),
        widget=forms.SelectMultiple(attrs={"class": "sc-input"}),
        help_text="Hold Ctrl / Cmd to select multiple people.",
    )


class DisappearingMessageForm(forms.Form):
    DURATION_CHOICES = [
        (0, "Off"),
        (3600, "1 hour"),
        (86400, "24 hours"),
        (604800, "7 days"),
    ]
    duration = forms.ChoiceField(
        choices=DURATION_CHOICES,
        widget=forms.Select(attrs={"class": "sc-input"}),
        label="Messages disappear after",
    )


class MessageRequestForm(forms.ModelForm):
    class Meta:
        model = MessageRequest
        fields = ["message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 2, "class": "sc-input"})}
