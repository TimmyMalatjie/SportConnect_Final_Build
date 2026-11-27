from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q

from .links import MusicLinkError, parse_music_playlist_url
from .models import MusicAccountLink, MusicChallenge, MusicPlaylist, MusicTrackLink


class MusicAccountLinkForm(forms.ModelForm):
    class Meta:
        model = MusicAccountLink
        fields = ["platform", "external_account_id", "display_name"]
        widgets = {
            "platform": forms.Select(attrs={"class": "sc-input"}),
            "external_account_id": forms.TextInput(attrs={"class": "sc-input"}),
            "display_name": forms.TextInput(attrs={"class": "sc-input"}),
        }


class MusicPlaylistForm(forms.ModelForm):
    class Meta:
        model = MusicPlaylist
        fields = [
            "name",
            "description",
            "external_playlist_url",
            "category",
            "bpm",
            "genre",
            "mood",
            "artist",
            "cover_art_url",
            "is_featured",
            "visibility",
            "collaborators",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "bpm": forms.NumberInput(attrs={"min": 1, "max": 300, "class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "external_playlist_url": forms.URLInput(attrs={"class": "sc-input"}),
            "category": forms.Select(attrs={"class": "sc-input"}),
            "genre": forms.Select(attrs={"class": "sc-input"}),
            "mood": forms.Select(attrs={"class": "sc-input"}),
            "artist": forms.TextInput(attrs={"class": "sc-input"}),
            "cover_art_url": forms.URLInput(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "collaborators": forms.SelectMultiple(attrs={"class": "sc-input", "size": 5}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].required = False
        self.fields["category"].required = False
        self.fields["collaborators"].queryset = get_user_model().objects.none()
        if user is not None:
            from connections.models import Connection

            connected_ids = Connection.objects.filter(
                Q(user=user) | Q(partner=user)
            ).values_list("user_id", "partner_id")
            partner_ids = {
                user_id if user_id != user.pk else partner_id
                for user_id, partner_id in connected_ids
            }
            partner_ids.discard(user.pk)
            self.fields["collaborators"].queryset = get_user_model().objects.filter(
                pk__in=partner_ids
            ).order_by("username")

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("category"):
            cleaned["category"] = MusicPlaylist.Category.OTHER
        external_url = cleaned.get("external_playlist_url")
        if external_url:
            try:
                link = parse_music_playlist_url(external_url)
            except MusicLinkError as error:
                self.add_error("external_playlist_url", str(error))
            else:
                cleaned["platform"] = link.platform
                cleaned["external_playlist_id"] = link.playlist_id
        elif not cleaned.get("name"):
            self.add_error("name", "Enter a playlist name or add a supported playlist link.")

        if not cleaned.get("name") and external_url:
            cleaned["name"] = "Imported playlist"
        return cleaned

    def save(self, commit=True):
        playlist = super().save(commit=False)
        playlist.platform = self.cleaned_data.get("platform", "")
        playlist.external_playlist_id = self.cleaned_data.get("external_playlist_id", "")
        if commit:
            playlist.save()
            self.save_m2m()
        return playlist


class MusicPlaylistDiscoveryForm(forms.Form):
    category = forms.ChoiceField(
        choices=[("", "Any workout type"), *MusicPlaylist.Category.choices],
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    genre = forms.ChoiceField(
        choices=[("", "Any genre"), *MusicPlaylist.Genre.choices],
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    mood = forms.ChoiceField(
        choices=[("", "Any mood"), *MusicPlaylist.Mood.choices],
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    artist = forms.CharField(max_length=200, required=False, label="Artist",
                             widget=forms.TextInput(attrs={"class": "sc-input"}))
    bpm_min = forms.IntegerField(min_value=1, max_value=300, required=False, label="Minimum BPM",
                                 widget=forms.NumberInput(attrs={"class": "sc-input"}))
    bpm_max = forms.IntegerField(min_value=1, max_value=300, required=False, label="Maximum BPM",
                                 widget=forms.NumberInput(attrs={"class": "sc-input"}))

    def clean(self):
        cleaned = super().clean()
        bpm_min = cleaned.get("bpm_min")
        bpm_max = cleaned.get("bpm_max")
        if bpm_min and bpm_max and bpm_min > bpm_max:
            raise forms.ValidationError("Minimum BPM must not exceed maximum BPM.")
        return cleaned


class MusicChallengeForm(forms.ModelForm):
    class Meta:
        model = MusicChallenge
        fields = [
            "title",
            "description",
            "community",
            "cadence",
            "starts_on",
            "ends_on",
            "target_count",
            "visibility",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "starts_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "ends_on": forms.DateInput(attrs={"type": "date", "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "cadence": forms.Select(attrs={"class": "sc-input"}),
            "community": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "target_count": forms.NumberInput(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["community"].required = False
        self.fields["community"].queryset = self.fields["community"].queryset.none()
        if user is not None:
            from communities.models import Community

            self.fields["community"].queryset = Community.objects.filter(
                Q(owner=user)
                | Q(
                    memberships__user=user,
                    memberships__status="active",
                    memberships__role__in=["admin", "moderator"],
                )
            ).distinct().order_by("name")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("cadence") == MusicChallenge.Cadence.WEEKLY:
            starts_on = cleaned.get("starts_on")
            ends_on = cleaned.get("ends_on")
            if not starts_on or not ends_on or (ends_on - starts_on).days != 6:
                raise forms.ValidationError(
                    "A weekly challenge must have a seven-day start and end date."
                )
            if not cleaned.get("community"):
                raise forms.ValidationError("Weekly challenges must belong to a community.")
        return cleaned


class MusicTrackLinkForm(forms.ModelForm):
    class Meta:
        model = MusicTrackLink
        fields = ["title", "artist", "external_track_id", "external_url", "position", "duration_seconds"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "artist": forms.TextInput(attrs={"class": "sc-input"}),
            "external_track_id": forms.TextInput(attrs={"class": "sc-input"}),
            "external_url": forms.URLInput(attrs={"class": "sc-input"}),
            "position": forms.NumberInput(attrs={"class": "sc-input"}),
            "duration_seconds": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class MusicChallengeEntryForm(forms.Form):
    track_id = forms.IntegerField(required=False)
    submitted_url = forms.URLField(required=False)

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("track_id") and not cleaned.get("submitted_url"):
            raise forms.ValidationError("Provide a track or a URL.")
        return cleaned
