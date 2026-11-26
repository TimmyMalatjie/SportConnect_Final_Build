"""Shop forms module."""

from django import forms

from .models import Order, Product


class ProductForm(forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            from media.models import MediaAsset
            self.fields["digital_asset"].queryset = MediaAsset.objects.filter(
                owner=user
            )
            self.fields["digital_asset"].required = False

    class Meta:
        model = Product
        fields = [
            "name", "category", "description", "price_amount", "currency_code",
            "product_type", "digital_asset", "stock_quantity", "product_image",
            "tags", "is_active", "is_featured",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "category": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 4}),
            "price_amount": forms.NumberInput(attrs={"class": "sc-input", "step": "0.01", "min": "0"}),
            "currency_code": forms.TextInput(attrs={"class": "sc-input", "maxlength": 3}),
            "product_type": forms.Select(attrs={"class": "sc-input"}),
            "digital_asset": forms.Select(attrs={"class": "sc-input"}),
            "stock_quantity": forms.NumberInput(attrs={"class": "sc-input", "min": 0}),
            "product_image": forms.FileInput(attrs={"class": "sc-input"}),
            "tags": forms.SelectMultiple(attrs={"class": "sc-input"}),
            "is_active": forms.CheckboxInput(attrs={"class": "sc-input"}),
            "is_featured": forms.CheckboxInput(attrs={"class": "sc-input"}),
        }


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["shipping_address", "notes"]
        widgets = {
            "shipping_address": forms.Textarea(
                attrs={"class": "sc-input", "rows": 3, "placeholder": "Delivery address"}
            ),
            "notes": forms.Textarea(attrs={"class": "sc-input", "rows": 2}),
        }
