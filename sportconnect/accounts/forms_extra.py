from django import forms

from core.validators import normalize_phone_number, validate_phone_number

from .models import PhoneVerificationCode, TwoFactorDevice


class PhoneVerificationRequestForm(forms.Form):
    phone = forms.CharField(max_length=30)

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        validate_phone_number(phone)
        return normalize_phone_number(phone) or phone


class PhoneVerificationConfirmForm(forms.Form):
    phone = forms.CharField(max_length=30)
    code = forms.CharField(max_length=6, min_length=4)

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        validate_phone_number(phone)
        return normalize_phone_number(phone) or phone


class TwoFactorSetupForm(forms.Form):
    name = forms.CharField(max_length=100, initial="Authenticator")


class TwoFactorConfirmForm(forms.Form):
    code = forms.CharField(max_length=6, min_length=6)
