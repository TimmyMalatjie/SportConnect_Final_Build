from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import AvailabilityException, AvailabilityRule, Booking, Service, ServicePackage
from .services import has_conflict, is_within_availability


class BookingForm(forms.ModelForm):
    starts_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
    )

    class Meta:
        model = Booking
        fields = ["service", "starts_at", "session_mode", "notes"]
        widgets = {
            "service": forms.Select(attrs={"class": "sc-input"}),
            "starts_at": forms.DateTimeInput(
                attrs={"class": "sc-input", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "session_mode": forms.Select(attrs={"class": "sc-input"}),
            "notes": forms.Textarea(attrs={"class": "sc-input", "rows": 4}),
        }

    def clean_starts_at(self):
        starts_at = self.cleaned_data["starts_at"]
        if starts_at <= timezone.now():
            raise forms.ValidationError("A booking must start in the future.")
        return starts_at

    def clean(self):
        cleaned_data = super().clean()
        service = cleaned_data.get("service")
        starts_at = cleaned_data.get("starts_at")
        if service and starts_at and has_conflict(
            service, starts_at, exclude_booking=self.instance
        ):
            raise forms.ValidationError(
                "This service already has a booking at that time. Choose another time."
            )
        if service and starts_at:
            owner = getattr(self.instance, "owner", None)
            if owner is not None and owner.pk == service.owner_id:
                raise forms.ValidationError(
                    "You cannot book your own service."
                )
            ends_at = starts_at + timedelta(minutes=service.duration_minutes)
            if not is_within_availability(service.owner, starts_at, ends_at):
                raise forms.ValidationError(
                    "The requested time is outside the professional's availability."
                )
        return cleaned_data


class BookingRescheduleForm(forms.ModelForm):
    starts_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
    )

    class Meta:
        model = Booking
        fields = ["starts_at", "session_mode", "notes"]
        widgets = {
            "starts_at": forms.DateTimeInput(
                attrs={"class": "sc-input", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "session_mode": forms.Select(attrs={"class": "sc-input"}),
            "notes": forms.Textarea(attrs={"class": "sc-input", "rows": 4}),
        }

    def clean_starts_at(self):
        starts_at = self.cleaned_data["starts_at"]
        if starts_at <= timezone.now():
            raise forms.ValidationError("A booking must start in the future.")
        return starts_at

    def clean(self):
        cleaned_data = super().clean()
        starts_at = cleaned_data.get("starts_at")
        service = self.instance.service
        if service and starts_at:
            if has_conflict(service, starts_at, exclude_booking=self.instance):
                raise forms.ValidationError(
                    "This service already has a booking at that time. Choose another time."
                )
            ends_at = starts_at + timedelta(minutes=service.duration_minutes)
            if not is_within_availability(service.owner, starts_at, ends_at):
                raise forms.ValidationError(
                    "The requested time is outside the professional's availability."
                )
        return cleaned_data


class ServiceForm(forms.ModelForm):
    cancellation_fee_percent = forms.IntegerField(
        required=False, min_value=0, max_value=100
    )

    def clean_cancellation_fee_percent(self):
        return self.cleaned_data.get("cancellation_fee_percent") or 0

    class Meta:
        model = Service
        fields = [
            "name", "description", "duration_minutes", "rate_amount",
            "rate_currency_code", "cancellation_fee_percent",
            "cancellation_free_hours", "is_active",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "duration_minutes": forms.NumberInput(attrs={"class": "sc-input"}),
            "rate_amount": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "rate_currency_code": forms.TextInput(attrs={"class": "sc-input", "maxlength": 3}),
            "cancellation_fee_percent": forms.NumberInput(attrs={"class": "sc-input"}),
            "cancellation_free_hours": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class ServicePackageForm(forms.ModelForm):
    class Meta:
        model = ServicePackage
        fields = ["service", "name", "session_count", "price_amount", "currency_code", "validity_days", "is_active"]
        widgets = {
            "service": forms.Select(attrs={"class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "session_count": forms.NumberInput(attrs={"class": "sc-input"}),
            "price_amount": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
            "currency_code": forms.TextInput(attrs={"class": "sc-input", "maxlength": 3}),
            "validity_days": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class AvailabilityRuleForm(forms.ModelForm):
    class Meta:
        model = AvailabilityRule
        fields = ["weekday", "start_time", "end_time"]
        widgets = {
            "weekday": forms.Select(attrs={"class": "sc-input"}),
            "start_time": forms.TimeInput(attrs={"class": "sc-input", "type": "time"}),
            "end_time": forms.TimeInput(attrs={"class": "sc-input", "type": "time"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        if start_time and end_time and end_time <= start_time:
            raise forms.ValidationError(
                "End time must be after start time."
            )
        return cleaned_data


class AvailabilityExceptionForm(forms.ModelForm):
    class Meta:
        model = AvailabilityException
        fields = ["kind", "starts_at", "ends_at", "reason"]
        widgets = {
            "kind": forms.Select(attrs={"class": "sc-input"}),
            "starts_at": forms.DateTimeInput(attrs={"class": "sc-input", "type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"class": "sc-input", "type": "datetime-local"}),
            "reason": forms.TextInput(attrs={"class": "sc-input"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        starts_at = cleaned_data.get("starts_at")
        ends_at = cleaned_data.get("ends_at")
        if starts_at and ends_at and ends_at <= starts_at:
            raise forms.ValidationError(
                "End must be after start."
            )
        return cleaned_data
