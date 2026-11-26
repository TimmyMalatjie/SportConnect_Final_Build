"""Payments forms module."""
from django import forms
from payments.models import Invoice, InvoiceLine, Payment, Refund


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
