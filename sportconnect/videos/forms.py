from django import forms

from .models import LiveStream, Reel, StreamChatMessage, StreamPoll, StreamPollOption, Video, VideoCaption, VideoChapter, VideoPlaylist


class VideoUploadForm(forms.ModelForm):
    video_file = forms.FileField(required=False)
    thumbnail_file = forms.ImageField(required=False)
    topic = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = Video
        fields = [
            "title",
            "description",
            "sport",
            "topic",
            "skill_level",
            "expert_verified",
            "visibility",
            "status",
            "duration_seconds",
            "tags",
            "seo_description",
            "embed_enabled",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "skill_level": forms.Select(attrs={"class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "seo_description": forms.TextInput(attrs={"class": "sc-input", "maxlength": 300}),
            "duration_seconds": forms.NumberInput(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from taxonomy.models import Interest

        self.fields["topic"].choices = [("", "—")] + [
            (interest.name, interest.name)
            for interest in Interest.objects.order_by("name")
        ]
        if self.instance and self.instance.pk:
            self.fields["topic"].initial = self.instance.topic


class VideoPlaylistForm(forms.ModelForm):
    class Meta:
        model = VideoPlaylist
        fields = ["name", "description", "visibility"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
        }


class AddVideoToPlaylistForm(forms.Form):
    video_id = forms.IntegerField(min_value=1)


class LiveStreamForm(forms.ModelForm):
    class Meta:
        model = LiveStream
        fields = [
            "title",
            "description",
            "stream_type",
            "status",
            "visibility",
            "scheduled_at",
            "stream_url",
            "provider",
            "recording_enabled",
            "auto_archive",
            "quality",
            "allow_mobile_streaming",
            "allow_screen_sharing",
            "sport",
            "venue",
            "linked_event",
            "league",
            "level",
            "home_team",
            "home_score",
            "away_team",
            "away_score",
            "tags",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "stream_type": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "provider": forms.Select(attrs={"class": "sc-input"}),
            "quality": forms.Select(attrs={"class": "sc-input"}),
            "level": forms.Select(attrs={"class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "venue": forms.Select(attrs={"class": "sc-input"}),
            "linked_event": forms.Select(attrs={"class": "sc-input"}),
            "tags": forms.SelectMultiple(attrs={"class": "sc-input", "size": 5}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "stream_url": forms.URLInput(attrs={"class": "sc-input"}),
            "league": forms.TextInput(attrs={"class": "sc-input"}),
            "home_team": forms.TextInput(attrs={"class": "sc-input"}),
            "away_team": forms.TextInput(attrs={"class": "sc-input"}),
            "home_score": forms.NumberInput(attrs={"class": "sc-input"}),
            "away_score": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class ReelForm(forms.ModelForm):
    video_file = forms.FileField(required=False)

    class Meta:
        model = Reel
        fields = ["caption", "sport", "hashtags", "visibility"]
        widgets = {
            "caption": forms.Textarea(attrs={"rows": 3, "class": "sc-input", "placeholder": "Write a caption…"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "hashtags": forms.SelectMultiple(attrs={"class": "sc-input", "size": 5}),
        }


class VideoChapterForm(forms.ModelForm):
    class Meta:
        model = VideoChapter
        fields = ["title", "starts_at_seconds", "position"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "starts_at_seconds": forms.NumberInput(attrs={"class": "sc-input", "min": 0}),
            "position": forms.NumberInput(attrs={"class": "sc-input", "min": 0}),
        }

    def clean_starts_at_seconds(self):
        seconds = self.cleaned_data["starts_at_seconds"]
        video = self.instance.video if self.instance.pk else getattr(self, "video", None)
        if video and video.duration_seconds and seconds > video.duration_seconds:
            raise forms.ValidationError(
                f"Chapter cannot start after the video ends ({video.duration_seconds}s)."
            )
        return seconds


class StreamChatForm(forms.ModelForm):
    class Meta:
        model = StreamChatMessage
        fields = ["body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 2, "class": "sc-input"})}


class StreamPollForm(forms.ModelForm):
    class Meta:
        model = StreamPoll
        fields = ["question"]
        widgets = {"question": forms.TextInput(attrs={"class": "sc-input"})}


class StreamPollOptionForm(forms.ModelForm):
    class Meta:
        model = StreamPollOption
        fields = ["text"]
        widgets = {"text": forms.TextInput(attrs={"class": "sc-input"})}


class VideoCaptionForm(forms.Form):
    language = forms.ChoiceField(
        choices=VideoCaption.Language.choices,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    vtt_file = forms.FileField(
        widget=forms.FileInput(attrs={
            "class": "sc-input",
            "accept": ".vtt,.srt,text/vtt",
        })
    )
    is_default = forms.BooleanField(required=False)


class StreamPollCreateForm(forms.Form):
    question = forms.CharField(max_length=300, widget=forms.TextInput(attrs={"class": "sc-input"}))
    options = forms.CharField(
        widget=forms.Textarea(attrs={"class": "sc-input", "rows": 4, "placeholder": "One option per line (minimum 2)"}),
        help_text="Enter one poll option per line.",
    )
    closes_at = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={"class": "sc-input", "type": "datetime-local"}),
    )

    def clean_options(self):
        lines = [line.strip() for line in self.cleaned_data["options"].splitlines() if line.strip()]
        if len(lines) < 2:
            raise forms.ValidationError("Provide at least two options, one per line.")
        return lines
