"""Payments forms module."""
from django import forms
from payments.models import (
    Invoice, InvoiceLine, Payment, PaymentMethod, PayoutDetail, Refund,
)


class InvoiceForm(forms.ModelForm):
    """Form for creating invoices."""
    class Meta:
        model = Invoice
        fields = ["invoice_number", "due_on", "status"]
        widgets = {
            "invoice_number": forms.TextInput(attrs={"class": "sc-input"}),
            "due_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
        }


class InvoiceLineForm(forms.ModelForm):
    """Form for adding invoice lines."""
    class Meta:
        model = InvoiceLine
        fields = ["description", "quantity", "unit_amount"]
        widgets = {
            "description": forms.TextInput(attrs={"class": "sc-input"}),
            "quantity": forms.NumberInput(attrs={"class": "sc-input"}),
            "unit_amount": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01"}),
        }


class PaymentFilterForm(forms.Form):
    """Form for filtering payments."""
    status = forms.ChoiceField(
        choices=[("", "All statuses"), *Payment.Status.choices],
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )


class RefundRequestForm(forms.ModelForm):
    """Form for requesting a refund on a paid payment."""
    class Meta:
        model = Refund
        fields = ["amount", "reason"]
        widgets = {
            "amount": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01", "min": "0.01"}),
            "reason": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }


class PaymentMethodForm(forms.ModelForm):
    """Form for registering a tokenized payment method.

    In production the provider token comes from the provider's checkout /
    tokenization callback; the form also allows manual entry for the stub
    provider and sandbox testing.
    """

    class Meta:
        model = PaymentMethod
        fields = [
            "provider", "provider_token", "card_brand", "card_last4",
            "expiry_month", "expiry_year",
        ]
        widgets = {
            "provider": forms.Select(
                attrs={"class": "sc-input"},
                choices=PaymentMethod.Provider.choices,
            ),
            "provider_token": forms.TextInput(attrs={"class": "sc-input"}),
            "card_brand": forms.Select(
                attrs={"class": "sc-input"},
                choices=[("", "—")] + list(PaymentMethod.CardBrand.choices),
            ),
            "card_last4": forms.TextInput(attrs={"class": "sc-input", "maxlength": 4}),
            "expiry_month": forms.NumberInput(
                attrs={"class": "sc-input", "min": 1, "max": 12}
            ),
            "expiry_year": forms.NumberInput(
                attrs={"class": "sc-input", "min": 2024, "max": 2100}
            ),
        }


class PayoutDetailForm(forms.ModelForm):
    """Form for a payee's bank details used for manual EFT payouts."""

    class Meta:
        model = PayoutDetail
        fields = [
            "bank_name", "account_holder", "account_number", "branch_code",
            "account_type", "reference",
        ]
        widgets = {
            "bank_name": forms.TextInput(attrs={"class": "sc-input"}),
            "account_holder": forms.TextInput(attrs={"class": "sc-input"}),
            "account_number": forms.TextInput(attrs={"class": "sc-input"}),
            "branch_code": forms.TextInput(attrs={"class": "sc-input"}),
            "account_type": forms.Select(attrs={"class": "sc-input"}),
            "reference": forms.TextInput(attrs={"class": "sc-input"}),
        }
