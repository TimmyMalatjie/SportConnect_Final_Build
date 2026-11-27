from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from core.validators import validate_email_address
from profiles.models import Profile
from taxonomy.models import Interest, Sport, UserInterest
from .models import User


class SignupForm(UserCreationForm):
    signup_role = forms.ChoiceField(
        choices=User.SignupRole.choices,
        initial=User.SignupRole.ATHLETE,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    interests = forms.ModelMultipleChoiceField(
        queryset=Interest.objects.order_by("category", "name"),
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "sc-input", "size": 8}),
        help_text="Choose topics to personalize your feed. You can change these later.",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "first_name", "last_name", "signup_role")

    def clean_email(self):
        email = self.cleaned_data.get("email", "")
        validate_email_address(email)
        return email

    def save_interests(self, user):
        UserInterest.objects.bulk_create(
            [
                UserInterest(user=user, interest=interest)
                for interest in self.cleaned_data.get("interests", [])
            ],
            ignore_conflicts=True,
        )


class SportConnectAuthenticationForm(AuthenticationForm):
    """Login form with remember-me and account-state checks."""

    remember_me = forms.BooleanField(
        required=False,
        label="Remember me for 14 days",
        widget=forms.CheckboxInput(attrs={"class": "sc-input"}),
    )

    error_messages = {
        **AuthenticationForm.error_messages,
        "account_locked": "This account is locked. Contact support if you believe this is a mistake.",
        "account_deleted": "This account has been deleted.",
    }

    def clean(self):
        cleaned_data = super().clean()
        user = self.get_user()
        if user is not None:
            if getattr(user, "deleted_at", None):
                raise ValidationError(
                    self.error_messages["account_deleted"], code="account_deleted"
                )
            if getattr(user, "is_locked", False):
                raise ValidationError(
                    self.error_messages["account_locked"], code="account_locked"
                )
        return cleaned_data


class OnboardingProfileForm(forms.Form):
    """Step 1 of onboarding: names plus public profile basics."""

    first_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "First name"}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Last name"}),
    )
    bio = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "sc-input", "rows": 3, "placeholder": "Tell people about yourself…"}),
        help_text="Share a short introduction with other members.",
    )
    gender = forms.ChoiceField(
        choices=Profile.Gender.choices,
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    birth_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
    )
    location = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "City, Province"}),
        help_text="Add a city or region; avoid sharing a precise address.",
    )
    suburb = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label="Select your suburb (optional)",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from locations.models import Suburb

        self.fields["suburb"].queryset = (
            Suburb.objects.select_related("city").order_by("name")
        )


class OnboardingInterestsForm(forms.Form):
    """Step 2 of onboarding: interests and primary sport."""

    interests = forms.ModelMultipleChoiceField(
        queryset=Interest.objects.order_by("category", "name"),
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "sc-input", "size": 8}),
        help_text="Choose topics to personalize your feed. You can change these later.",
    )
    sport = forms.ModelChoiceField(
        queryset=Sport.objects.order_by("name"),
        required=False,
        empty_label="Select a sport (optional)",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
