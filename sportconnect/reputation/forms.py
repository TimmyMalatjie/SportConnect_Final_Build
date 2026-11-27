from django import forms
from django.contrib.auth import get_user_model

from .models import Endorsement, Review, ReviewResponse, Testimonial

User = get_user_model()


class ReviewForm(forms.ModelForm):
    rating = forms.IntegerField(
        min_value=1,
        max_value=5,
        widget=forms.NumberInput(
            attrs={"class": "sc-input", "min": 1, "max": 5}
        ),
    )

    class Meta:
        model = Review
        fields = [
            "reviewee",
            "rating",
            "title",
            "body",
            "is_verified",
            "verification_kind",
        ]
        labels = {
            "reviewee": "Reviewing",
            "rating": "Rating",
            "title": "Title",
            "body": "Review",
        }
        widgets = {
            "reviewee": forms.Select(attrs={"class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "body": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "verification_kind": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields.pop("reviewee")
        else:
            self.fields["reviewee"].queryset = User.objects.exclude(pk=user.pk)
            self.fields["reviewee"].queryset = self.fields[
                "reviewee"
            ].queryset.exclude(reviews_received__reviewer=user).distinct()


class ReviewResponseForm(forms.ModelForm):
    class Meta:
        model = ReviewResponse
        fields = ["body"]
        labels = {"body": "Your response"}
        widgets = {"body": forms.Textarea(attrs={"rows": 3, "class": "sc-input"})}


class EndorsementForm(forms.ModelForm):
    class Meta:
        model = Endorsement
        fields = ["endorsee", "category", "skill", "comment", "mutual_visible"]
        widgets = {
            "comment": forms.Textarea(attrs={"rows": 2, "class": "sc-input"}),
            "endorsee": forms.Select(attrs={"class": "sc-input"}),
            "category": forms.Select(attrs={"class": "sc-input"}),
            "skill": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["endorsee"].queryset = User.objects.all()


class TestimonialForm(forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ["subject", "body", "is_public"]
        widgets = {
            "body": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "subject": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].queryset = User.objects.all()
