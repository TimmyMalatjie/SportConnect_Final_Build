from django import forms

from media.models import MediaAsset
from taxonomy.models import Sport
from .models import Connection, MutedKeyword, Mute, TrainingCircle


class TrainingCircleForm(forms.ModelForm):
    avatar_upload = forms.ImageField(
        required=False,
        label="Circle avatar",
        help_text="Square image works best. JPG, PNG or WebP.",
        widget=forms.ClearableFileInput(attrs={"class": "sc-input", "accept": "image/*"}),
    )
    cover_upload = forms.ImageField(
        required=False,
        label="Cover photo",
        help_text="Wide banner image shown at the top of the circle.",
        widget=forms.ClearableFileInput(attrs={"class": "sc-input", "accept": "image/*"}),
    )

    class Meta:
        model = TrainingCircle
        fields = [
            "name",
            "sport",
            "description",
            "focus_area",
            "target_goal",
            "visibility",
            "join_policy",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "focus_area": forms.TextInput(attrs={"class": "sc-input", "maxlength": 120}),
            "target_goal": forms.TextInput(attrs={"class": "sc-input", "maxlength": 200}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "join_policy": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if name != name.title():
            raise forms.ValidationError("Use title case for the circle name.")
        return name

    def _make_asset(self, upload, kind):
        asset = MediaAsset(
            owner=self.user or self.instance.owner,
            alt_text=f"{kind} for {self.instance.name or 'training circle'}",
        )
        asset.file = upload
        asset.mime_type = upload.content_type or ""
        asset.save()
        return asset

    def save(self, commit=True):
        circle = super().save(commit=False)
        avatar_upload = self.cleaned_data.get("avatar_upload")
        if avatar_upload:
            circle.avatar = self._make_asset(avatar_upload, "Circle avatar")
        cover_upload = self.cleaned_data.get("cover_upload")
        if cover_upload:
            circle.cover_image = self._make_asset(cover_upload, "Circle cover")
        if commit:
            circle.save()
        return circle


class TrainingCircleFilterForm(forms.Form):
    search = forms.CharField(required=False, widget=forms.TextInput(attrs={"placeholder": "Search circles"}))


class ConnectionFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "type": "search",
            "placeholder": "Search connections…",
            "autocomplete": "off",
        }),
    )
    sport = forms.ModelChoiceField(
        queryset=Sport.objects.none(),
        required=False,
        empty_label="All sports",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    location = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label="All areas",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from locations.models import Suburb

        self.fields["sport"].queryset = Sport.objects.order_by("name")
        self.fields["location"].queryset = (
            Suburb.objects.select_related("city").order_by("name")
        )


class MuteForm(forms.ModelForm):
    class Meta:
        model = Mute
        fields = ["muted"]
        widgets = {"muted": forms.Select(attrs={"class": "sc-input"})}


class MutedKeywordForm(forms.ModelForm):
    class Meta:
        model = MutedKeyword
        fields = ["keyword"]
        widgets = {
            "keyword": forms.TextInput(
                attrs={
                    "class": "sc-input",
                    "placeholder": "Word or phrase to hide…",
                    "maxlength": 100,
                }
            )
        }
