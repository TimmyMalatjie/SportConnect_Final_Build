"""
Locations forms module.

Forms for Province, City, Suburb, Venue, Route, and related location models.
"""

from django import forms
from django.db import models

from locations.models import (
    Province, City, Suburb, Venue, VenueCheckIn,
    Route, SafetyRating, WeatherSnapshot
)


class ProvinceForm(forms.ModelForm):
    """Form for creating and updating Province objects."""
    
    class Meta:
        model = Province
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Province name",
                "maxlength": "100",
            }),
        }


class CityForm(forms.ModelForm):
    """Form for creating and updating City objects."""
    
    class Meta:
        model = City
        fields = ["name", "province"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "City name",
                "maxlength": "100",
            }),
            "province": forms.Select(attrs={
                "class": "sc-input",
            }),
        }


class CityFilterForm(forms.Form):
    """Form for filtering cities by province."""
    
    province = forms.ModelChoiceField(
        queryset=Province.objects.all(),
        required=False,
        widget=forms.Select(attrs={
            "class": "sc-input",
        })
    )


class SuburbForm(forms.ModelForm):
    """Form for creating and updating Suburb objects."""
    
    class Meta:
        model = Suburb
        fields = ["name", "city"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Suburb name",
                "maxlength": "100",
            }),
            "city": forms.Select(attrs={
                "class": "sc-input",
            }),
        }


class SuburbFilterForm(forms.Form):
    """Form for filtering suburbs by city."""
    
    city = forms.ModelChoiceField(
        queryset=City.objects.all(),
        required=False,
        widget=forms.Select(attrs={
            "class": "sc-input",
        })
    )


class VenueForm(forms.ModelForm):
    """Form for creating and updating Venue objects."""
    
    class Meta:
        model = Venue
        fields = ["name", "venue_type", "suburb", "address", "latitude", "longitude", "place_name"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Venue name",
                "maxlength": "200",
            }),
            "venue_type": forms.Select(attrs={
                "class": "sc-input",
            }),
            "suburb": forms.Select(attrs={
                "class": "sc-input",
            }),
            "address": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Street address",
                "maxlength": "255",
            }),
            "latitude": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "-25.123456",
                "step": "0.000001",
            }),
            "longitude": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "28.123456",
                "step": "0.000001",
            }),
            "place_name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Display name for location",
                "maxlength": "255",
            }),
        }


class VenueFilterForm(forms.Form):
    """Form for filtering venues."""
    
    suburb = forms.ModelChoiceField(
        queryset=Suburb.objects.all(),
        required=False,
        widget=forms.Select(attrs={
            "class": "sc-input",
        })
    )
    venue_type = forms.ChoiceField(
        required=False,
        choices=[("", "All facility types")] + list(Venue.VenueType.choices),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "Search venues...",
        })
    )
    location = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "City or neighborhood",
        }),
    )


class RouteForm(forms.ModelForm):
    """Form for creating and updating Route objects."""

    route_path_text = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "class": "sc-input",
            "rows": 5,
            "placeholder": "-26.1076, 28.0567\n-26.1100, 28.0600",
        }),
        label="Route path",
        help_text=(
            "Optional. Enter one latitude, longitude pair per line, in order, "
            "to draw the route on the map."
        ),
    )

    class Meta:
        model = Route
        fields = ["name", "description", "latitude", "longitude", "place_name", "distance_km"]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Route name",
                "maxlength": "200",
            }),
            "description": forms.Textarea(attrs={
                "class": "sc-input",
                "placeholder": "Route description",
                "rows": 4,
            }),
            "latitude": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Starting latitude",
                "step": "0.000001",
            }),
            "longitude": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Starting longitude",
                "step": "0.000001",
            }),
            "place_name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Display location name",
                "maxlength": "255",
            }),
            "distance_km": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Distance in kilometers",
                "step": "0.01",
                "min": "0",
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["distance_km"].required = False
        if self.instance and self.instance.pk and self.instance.path_points:
            self.fields["route_path_text"].initial = "\n".join(
                f"{point['latitude']}, {point['longitude']}"
                for point in self.instance.path_points
                if "latitude" in point and "longitude" in point
            )

    def clean_route_path_text(self):
        text = self.cleaned_data.get("route_path_text") or ""
        points = []
        for line_number, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            parts = [part.strip() for part in line.replace(";", ",").split(",")]
            if len(parts) != 2:
                raise forms.ValidationError(
                    f"Line {line_number}: enter one 'latitude, longitude' pair per line."
                )
            try:
                latitude = float(parts[0])
                longitude = float(parts[1])
            except ValueError:
                raise forms.ValidationError(
                    f"Line {line_number}: latitude and longitude must be numbers."
                )
            if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                raise forms.ValidationError(
                    f"Line {line_number}: coordinates out of range."
                )
            points.append({"latitude": latitude, "longitude": longitude})
        return points

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.path_points = self.cleaned_data.get("route_path_text") or []
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class RouteFilterForm(forms.Form):
    """Form for filtering routes."""
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "Search routes...",
        })
    )
    location = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "sc-input",
            "placeholder": "City or neighborhood",
        }),
    )


_SAFETY_RATING_CHOICES = [
    (1, "1 - Very Unsafe"),
    (2, "2 - Unsafe"),
    (3, "3 - Neutral"),
    (4, "4 - Safe"),
    (5, "5 - Very Safe"),
]


class SafetyRatingForm(forms.ModelForm):
    """Form for creating or updating a safety rating on a Suburb or Route."""

    class Meta:
        model = SafetyRating
        fields = ["rating", "comment"]
        widgets = {
            "rating": forms.RadioSelect(choices=_SAFETY_RATING_CHOICES, attrs={
                "class": "sc-input",
            }),
            "comment": forms.Textarea(attrs={
                "class": "sc-input",
                "placeholder": "Share your experience (optional)",
                "rows": 3,
            }),
        }


class LocationMapFilterForm(forms.Form):
    class Kind(models.TextChoices):
        ALL = "all", "All locations"
        POSTS = "posts", "Posts"
        EVENTS = "events", "Events"
        VENUES = "venues", "Facilities"
        ROUTES = "routes", "Training routes"

    location = forms.ModelChoiceField(
        queryset=Suburb.objects.select_related("city").order_by("name"),
        required=False,
        empty_label="Any area",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    city = forms.ModelChoiceField(
        queryset=City.objects.select_related("province").order_by("name"),
        required=False,
        empty_label="All cities",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    suburb = forms.ModelChoiceField(
        queryset=Suburb.objects.select_related("city").order_by("name"),
        required=False,
        empty_label="All neighborhoods",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    latitude = forms.DecimalField(
        required=False,
        min_value=-90,
        max_value=90,
        max_digits=9,
        decimal_places=6,
        widget=forms.NumberInput(attrs={"class": "sc-input", "step": "any", "placeholder": "Latitude"}),
    )
    longitude = forms.DecimalField(
        required=False,
        min_value=-180,
        max_value=180,
        max_digits=9,
        decimal_places=6,
        widget=forms.NumberInput(attrs={"class": "sc-input", "step": "any", "placeholder": "Longitude"}),
    )
    radius_km = forms.DecimalField(
        required=False,
        min_value=1,
        max_value=100,
        initial=10,
        max_digits=5,
        decimal_places=1,
        widget=forms.NumberInput(attrs={"class": "sc-input", "min": "1", "max": "100", "step": "0.5"}),
    )
    kind = forms.ChoiceField(
        required=False,
        choices=Kind.choices,
        initial=Kind.ALL,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    facility_type = forms.ChoiceField(
        required=False,
        choices=[("", "All facility types")] + list(Venue.VenueType.choices),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        latitude = cleaned_data.get("latitude")
        longitude = cleaned_data.get("longitude")
        if (latitude is None) != (longitude is None):
            raise forms.ValidationError(
                "Enter both latitude and longitude to search by radius."
            )
        return cleaned_data


class WeatherSnapshotForm(forms.ModelForm):
    """Form for creating weather snapshots (admin use)."""
    
    class Meta:
        model = WeatherSnapshot
        fields = ["venue", "recorded_at", "temperature_c", "condition", "latitude", "longitude", "place_name"]
        widgets = {
            "venue": forms.Select(attrs={
                "class": "sc-input",
            }),
            "recorded_at": forms.DateTimeInput(attrs={
                "class": "sc-input",
                "type": "datetime-local",
            }),
            "temperature_c": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Temperature in Celsius",
                "step": "0.1",
            }),
            "condition": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Weather condition (e.g., Sunny, Cloudy)",
                "maxlength": "100",
            }),
            "latitude": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Latitude",
                "step": "0.000001",
            }),
            "longitude": forms.NumberInput(attrs={
                "class": "sc-input",
                "placeholder": "Longitude",
                "step": "0.000001",
            }),
            "place_name": forms.TextInput(attrs={
                "class": "sc-input",
                "placeholder": "Place name",
                "maxlength": "255",
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["venue"].required = False
