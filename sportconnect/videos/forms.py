from django import forms

from .models import LiveStream, Reel, StreamChatMessage, StreamPoll, StreamPollOption, Video, VideoCaption, VideoChapter, VideoPlaylist


class VideoUploadForm(forms.ModelForm):
    video_file = forms.FileField(required=False)
    thumbnail_file = forms.ImageField(required=False)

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
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class VideoPlaylistForm(forms.ModelForm):
    class Meta:
        model = VideoPlaylist
        fields = ["name", "description", "visibility"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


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
            "description": forms.Textarea(attrs={"rows": 3}),
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }


class ReelForm(forms.ModelForm):
    video_file = forms.FileField(required=False)

    class Meta:
        model = Reel
        fields = ["caption", "sport", "hashtags", "visibility"]
        widgets = {
            "caption": forms.Textarea(attrs={"rows": 3, "placeholder": "Write a caption…"}),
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
        widgets = {"body": forms.Textarea(attrs={"rows": 2})}


class StreamPollForm(forms.ModelForm):
    class Meta:
        model = StreamPoll
        fields = ["question"]


class StreamPollOptionForm(forms.ModelForm):
    class Meta:
        model = StreamPollOption
        fields = ["text"]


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
