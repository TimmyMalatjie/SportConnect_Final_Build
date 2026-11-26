from django import forms
from django.contrib.auth import get_user_model
from django.forms import inlineformset_factory

from .models import (
    CarpoolOffer,
    Event,
    EventGalleryItem,
    EventRegistration,
    EventResult,
    EventSeries,
    EventUpdate,
    ResultCertificate,
    VolunteerShift,
    VolunteerSignup,
)

User = get_user_model()


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = [
            "title",
            "event_type",
            "summary",
            "description",
            "visibility",
            "starts_at",
            "ends_at",
            "team",
            "venue",
            "interests",
            "place_name",
            "latitude",
            "longitude",
            "capacity",
            "registration_url",
            "registration_deadline",
            "entry_fee",
            "fee_currency_code",
            "expected_participants",
            "rules",
            "parking_info",
            "logistics",
            "course_profile_url",
            "status",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "summary": forms.Textarea(attrs={"rows": 2}),
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "registration_deadline": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "rules": forms.Textarea(attrs={"rows": 4}),
            "parking_info": forms.Textarea(attrs={"rows": 3}),
            "logistics": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_status(self):
        status = self.cleaned_data["status"]
        current = self.instance.status or Event.Status.DRAFT
        allowed = Event._ALLOWED_TRANSITIONS.get(current, set())
        if status not in allowed:
            raise forms.ValidationError(
                f"Cannot change status from {current} to {status}."
            )
        return status


class EventUpdateForm(forms.ModelForm):
    class Meta:
        model = EventUpdate
        fields = ["body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 3})}


class EventGalleryItemForm(forms.ModelForm):
    image = forms.ImageField(required=True)

    class Meta:
        model = EventGalleryItem
        fields = ["caption", "position"]


class EventGalleryItemUpdateForm(forms.ModelForm):
    class Meta:
        model = EventGalleryItem
        fields = ["caption", "position"]


class EventResultForm(forms.ModelForm):
    user = forms.ModelChoiceField(queryset=User.objects.all())

    class Meta:
        model = EventResult
        fields = ["user", "position", "finish_time", "is_personal_best"]


class ResultCertificateForm(forms.ModelForm):
    user = forms.ModelChoiceField(queryset=User.objects.all())

    class Meta:
        model = ResultCertificate
        fields = ["user", "certificate_number", "issued_on", "file"]
        widgets = {"issued_on": forms.DateInput(attrs={"type": "date"})}


class VolunteerShiftForm(forms.ModelForm):
    class Meta:
        model = VolunteerShift
        fields = ["title", "starts_at", "ends_at", "slots"]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }


class CarpoolOfferForm(forms.ModelForm):
    class Meta:
        model = CarpoolOffer
        fields = ["leaves_at", "leaves_from", "seats_available", "notes"]
        widgets = {
            "leaves_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }


class VolunteerSignupForm(forms.Form):
    shift_id = forms.IntegerField(widget=forms.HiddenInput)


class EventSeriesForm(forms.ModelForm):
    class Meta:
        model = EventSeries
        fields = ["title", "description"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
        }


class EventSeriesEventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ["title", "event_type", "starts_at", "venue"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "event_type": forms.Select(attrs={"class": "sc-input"}),
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "venue": forms.Select(attrs={"class": "sc-input"}),
        }


EventInlineFormSet = inlineformset_factory(
    EventSeries,
    Event,
    form=EventSeriesEventForm,
    extra=3,
    can_delete=False,
)
