from django import forms

from locations.models import Venue


class ProfileSearchForm(forms.Form):
    """Search form for the profile directory."""

    q = forms.CharField(
        required=False,
        label="Search",
        widget=forms.TextInput(attrs={
            "class": "sc-input sc-flex-1 sc-min-w-md",
            "placeholder": "Search by name or location…",
        }),
    )
from media.models import MediaAsset

from .models import (
    Achievement,
    AthleteProfile,
    Profile,
    ProfessionalProfile,
    Qualification,
    Specialization,
)


class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "First name"}),
    )
    last_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "Last name"}),
    )
    avatar_upload = forms.ImageField(
        required=False,
        label="Profile picture",
        help_text="Square image works best. JPG, PNG or WebP.",
        widget=forms.ClearableFileInput(attrs={"class": "sc-input", "accept": "image/*"}),
    )
    cover_upload = forms.ImageField(
        required=False,
        label="Cover photo",
        help_text="Wide banner image shown at the top of your profile.",
        widget=forms.ClearableFileInput(attrs={"class": "sc-input", "accept": "image/*"}),
    )
    training_facilities = forms.ModelMultipleChoiceField(
        queryset=Venue.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Training facilities",
        help_text="Select the venues or facilities you train at.",
    )

    class Meta:
        model = Profile
        fields = [
            "bio",
            "gender",
            "location",
            "birth_date",
            "availability",
            "goal_alignment_summary",
            "personality_fit",
            "meta_title",
            "meta_description",
        ]
        labels = {
            "bio": "About you",
            "location": "Location",
            "birth_date": "Date of birth",
            "meta_title": "Search title",
            "meta_description": "Search description",
        }
        help_texts = {
            "bio": "Share a short introduction with other members.",
            "location": "Add a city or region; avoid sharing a precise address.",
            "meta_title": "Optional title shown in search and link previews.",
            "meta_description": "Optional summary shown in search and link previews.",
        }
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4, "class": "sc-input", "placeholder": "Tell people about yourself…"}),
            "gender": forms.Select(attrs={"class": "sc-input"}),
            "location": forms.TextInput(attrs={"class": "sc-input", "placeholder": "City, Province"}),
            "birth_date": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "availability": forms.TextInput(attrs={"class": "sc-input", "placeholder": "e.g. Weekends, evenings"}),
            "goal_alignment_summary": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "personality_fit": forms.TextInput(attrs={"class": "sc-input", "placeholder": "e.g. supportive, competitive"}),
            "meta_title": forms.TextInput(attrs={"class": "sc-input", "maxlength": 200}),
            "meta_description": forms.Textarea(attrs={"class": "sc-input", "rows": 3, "maxlength": 300}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            user = self.instance.user
            self.fields["first_name"].initial = user.first_name
            self.fields["last_name"].initial = user.last_name
            self.fields["training_facilities"].initial = self.instance.training_facilities.all()

    def _make_asset(self, upload, kind):
        asset = MediaAsset(owner=self.user, alt_text=f"{kind} for {self.user.username}")
        asset.file = upload
        asset.mime_type = upload.content_type or ""
        asset.save()
        return asset

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        self.user = user
        user.first_name = self.cleaned_data.get("first_name", "")
        user.last_name = self.cleaned_data.get("last_name", "")
        avatar_upload = self.cleaned_data.get("avatar_upload")
        if avatar_upload:
            profile.avatar = self._make_asset(avatar_upload, "Profile picture")
        cover_upload = self.cleaned_data.get("cover_upload")
        if cover_upload:
            profile.cover_image = self._make_asset(cover_upload, "Cover photo")
        if commit:
            profile.save()
            user.save(update_fields=["first_name", "last_name"])
            profile.training_facilities.set(self.cleaned_data["training_facilities"])
        return profile


class AthleteProfileForm(forms.ModelForm):
    class Meta:
        model = AthleteProfile
        fields = [
            "sport", "height_cm", "weight_kg", "body_fat_percent",
            "reach_cm", "wingspan_cm", "dominant_side", "training_focus",
        ]
        widgets = {
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "height_cm": forms.NumberInput(attrs={"class": "sc-input", "step": "0.1"}),
            "weight_kg": forms.NumberInput(attrs={"class": "sc-input", "step": "0.1"}),
            "body_fat_percent": forms.NumberInput(attrs={"class": "sc-input", "step": "0.1"}),
            "reach_cm": forms.NumberInput(attrs={"class": "sc-input", "step": "0.1"}),
            "wingspan_cm": forms.NumberInput(attrs={"class": "sc-input", "step": "0.1"}),
            "dominant_side": forms.Select(attrs={"class": "sc-input"}),
            "training_focus": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }


class ProfessionalProfileForm(forms.ModelForm):
    consultation_modes = forms.MultipleChoiceField(
        choices=[("in_person", "In person"), ("online", "Online"), ("hybrid", "Hybrid")],
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Consultation modes",
    )
    dietary_specializations = forms.MultipleChoiceField(
        choices=[
            ("sports_nutrition", "Sports nutrition"),
            ("weight_management", "Weight management"),
            ("plant_based", "Plant-based nutrition"),
            ("clinical_nutrition", "Clinical nutrition"),
            ("performance_fueling", "Performance fueling"),
        ],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    nutrition_offerings = forms.MultipleChoiceField(
        choices=[
            ("meal_planning", "Meal planning"),
            ("nutrition_coaching", "Nutrition coaching"),
            ("supplement_guidance", "Supplement guidance"),
            ("body_composition", "Body composition analysis"),
            ("hydration_planning", "Hydration planning"),
        ],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    treatment_modalities = forms.MultipleChoiceField(
        choices=[
            ("manual_therapy", "Manual therapy"),
            ("rehabilitation", "Rehabilitation"),
            ("exercise_therapy", "Exercise therapy"),
            ("dry_needling", "Dry needling"),
            ("taping", "Taping"),
            ("telemedicine", "Telemedicine"),
        ],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    service_specializations = forms.MultipleChoiceField(
        choices=[
            ("sports_injury", "Sports injuries"),
            ("rehabilitation", "Rehabilitation"),
            ("running_analysis", "Running analysis"),
            ("postoperative_recovery", "Postoperative recovery"),
            ("chronic_pain", "Chronic pain"),
        ],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = ProfessionalProfile
        fields = [
            "professional_type", "headline", "years_experience",
            "languages", "consultation_modes", "is_bookable",
            "dietary_specializations", "nutrition_offerings",
            "treatment_modalities", "service_specializations",
            "clinic_name", "clinic_address", "clinic_phone", "clinic_email",
            "insurance_information",
        ]
        widgets = {
            "professional_type": forms.Select(attrs={"class": "sc-input"}),
            "headline": forms.TextInput(attrs={"class": "sc-input", "placeholder": "e.g. Strength & conditioning coach"}),
            "years_experience": forms.NumberInput(attrs={"class": "sc-input", "min": 0}),
            "languages": forms.TextInput(attrs={"class": "sc-input", "placeholder": "English, Afrikaans…"}),
            "clinic_name": forms.TextInput(attrs={"class": "sc-input"}),
            "clinic_address": forms.TextInput(attrs={"class": "sc-input"}),
            "clinic_phone": forms.TextInput(attrs={"class": "sc-input"}),
            "clinic_email": forms.EmailInput(attrs={"class": "sc-input"}),
            "insurance_information": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["consultation_modes"].initial = self.instance.consultation_modes or []
            for field_name in (
                "dietary_specializations",
                "nutrition_offerings",
                "treatment_modalities",
                "service_specializations",
            ):
                self.fields[field_name].initial = getattr(self.instance, field_name, []) or []

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.consultation_modes = list(self.cleaned_data.get("consultation_modes") or [])
        for field_name in (
            "dietary_specializations",
            "nutrition_offerings",
            "treatment_modalities",
            "service_specializations",
        ):
            setattr(obj, field_name, list(self.cleaned_data.get(field_name) or []))
        if commit:
            obj.save()
        return obj

    def clean_clinic_phone(self):
        from core.validators import normalize_phone_number, validate_phone_number

        phone = self.cleaned_data.get("clinic_phone", "")
        if phone:
            validate_phone_number(phone)
            return normalize_phone_number(phone) or phone
        return phone

    def clean_clinic_email(self):
        from core.validators import validate_email_address

        email = self.cleaned_data.get("clinic_email", "")
        if email:
            validate_email_address(email)
        return email


class AchievementForm(forms.ModelForm):
    highlight_upload = forms.FileField(
        required=False,
        label="Highlight photo or video",
        widget=forms.ClearableFileInput(attrs={"class": "sc-input"}),
    )
    celebration_post = forms.BooleanField(
        required=False,
        initial=True,
        label="Publish a milestone celebration post",
    )

    class Meta:
        model = Achievement
        fields = [
            "title",
            "description",
            "achieved_on",
            "is_featured",
            "external_video_url",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "achieved_on": forms.DateInput(attrs={"class": "sc-input", "type": "date"}),
            "is_featured": forms.CheckboxInput(),
            "external_video_url": forms.URLInput(
                attrs={"class": "sc-input", "placeholder": "YouTube or video highlight URL"}
            ),
        }


class QualificationForm(forms.ModelForm):
    certificate_upload = forms.FileField(
        required=False,
        label="Certificate or qualification document",
        widget=forms.ClearableFileInput(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = Qualification
        fields = ["name", "issuer", "year_obtained"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "issuer": forms.TextInput(attrs={"class": "sc-input"}),
            "year_obtained": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class SpecializationForm(forms.ModelForm):
    class Meta:
        model = Specialization
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "description": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
        }
