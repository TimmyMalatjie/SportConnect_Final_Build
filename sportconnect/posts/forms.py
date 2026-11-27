import re

from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from music.models import MusicPlaylist
from taxonomy.models import Hashtag, Interest
from training.models import WorkoutSession
from .models import Comment, Post, Reaction

User = get_user_model()


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        kwargs.setdefault("required", False)
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        if not data and initial:
            return initial
        if isinstance(data, (list, tuple)):
            return [super(MultipleFileField, self).clean(d, initial) for d in data]
        single = super().clean(data, initial)
        return [single] if single else []


class PostForm(forms.ModelForm):
    media_files = MultipleFileField(help_text="Upload one or more images or files.")
    media_alt_texts = forms.CharField(
        required=False,
        label="Image alt text",
        help_text=(
            "Add one image description per line, in the same order as the uploaded "
            "images. If omitted, the filename is used."
        ),
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "class": "sc-input",
                "placeholder": "Describe the first image\nDescribe the second image",
            }
        ),
    )
    hashtags_text = forms.CharField(
        required=False,
        label="Hashtags",
        help_text="Separate hashtags with spaces, for example #running #recovery.",
        widget=forms.TextInput(attrs={"class": "sc-input", "placeholder": "#running #recovery"}),
    )
    topic = forms.ChoiceField(
        required=False,
        label="Topic",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    interests = forms.ModelMultipleChoiceField(
        queryset=Interest.objects.order_by("category", "name"),
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "sc-input", "size": 6}),
    )
    music_playlist = forms.ModelChoiceField(
        queryset=MusicPlaylist.objects.none(),
        required=False,
        label="Music recommendation",
        help_text="Optionally attach a playlist you can view.",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    tagged_users = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        required=False,
        widget=forms.SelectMultiple(attrs={"class": "sc-input", "size": 5}),
        help_text="Tag workout buddies or training partners (hold Ctrl/Cmd to select multiple).",
        label="Tag people",
    )
    workout_session = forms.ModelChoiceField(
        queryset=WorkoutSession.objects.none(),
        required=False,
        label="Attached workout",
        help_text="Optionally attach a logged workout session.",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = Post
        fields = [
            "body",
            "external_video_url",
            "post_type",
            "music_playlist",
            "workout_session",
            "sport",
            "interests",
            "topic",
            "suburb",
            "place_name",
            "latitude",
            "longitude",
            "visibility",
            "status",
            "publish_at",
            "is_featured",
            "meta_title",
            "meta_description",
        ]
        labels = {
            "status": "Publishing status",
            "is_featured": "Feature this post on my profile",
            "meta_title": "Search title",
            "meta_description": "Search description",
        }
        help_texts = {
            "status": "Save a draft, publish now, or schedule this post.",
            "is_featured": "Featured posts are highlighted on your profile.",
            "meta_title": "Optional title shown in search and link previews.",
            "meta_description": "Optional summary shown in search and link previews.",
        }
        widgets = {
            "body": forms.Textarea(attrs={"rows": 5, "class": "sc-input"}),
            "post_type": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "publish_at": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "sc-input"}),
            "meta_title": forms.TextInput(attrs={"class": "sc-input", "maxlength": 200}),
            "meta_description": forms.Textarea(attrs={"rows": 3, "class": "sc-input", "maxlength": 300}),
            "suburb": forms.Select(attrs={"class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if (
            self.instance
            and self.instance.pk
            and self.instance.status == Post.Status.DRAFT
        ) or (self.is_bound and self.data.get("status") == Post.Status.DRAFT):
            self.fields["body"].required = False
        allowed_statuses = [
            Post.Status.DRAFT,
            Post.Status.SCHEDULED,
            Post.Status.PUBLISHED,
        ]
        if self.instance and self.instance.pk and self.instance.status not in allowed_statuses:
            allowed_statuses.append(self.instance.status)
        self.fields["status"].choices = [
            (status, label)
            for status, label in Post.Status.choices
            if status in allowed_statuses
        ]
        self.fields["status"].required = False
        self.fields["status"].initial = (
            self.instance.status if self.instance and self.instance.pk
            else Post.Status.PUBLISHED
        )
        if user is not None:
            self.fields["tagged_users"].queryset = (
                User.objects.exclude(pk=user.pk)
                .order_by("first_name", "last_name", "username")[:500]
            )
            self.fields["music_playlist"].queryset = (
                MusicPlaylist.objects.visible_to(user)
                | MusicPlaylist.objects.filter(collaborators=user)
            ).order_by("name")
            self.fields["workout_session"].queryset = (
                WorkoutSession.objects.filter(profile__user=user)
                .select_related("profile")
                .order_by("-started_at")[:200]
            )
        if self.instance and self.instance.pk:
            self.fields["tagged_users"].initial = self.instance.tagged_users.all()
            self.fields["hashtags_text"].initial = " ".join(
                f"#{tag.name}" for tag in self.instance.hashtags.all()
            )
            self.fields["topic"].initial = self.instance.topic
        self.fields["topic"].choices = [("", "—")] + [
            (interest.name, interest.name)
            for interest in Interest.objects.order_by("name")
        ]

    def clean(self):
        cleaned_data = super().clean()
        status = cleaned_data.get("status") or (
            self.instance.status
            if self.instance and self.instance.pk
            else Post.Status.PUBLISHED
        )
        cleaned_data["status"] = status
        publish_at = cleaned_data.get("publish_at")
        now = timezone.now()
        if status in (Post.Status.PUBLISHED, Post.Status.SCHEDULED) and not (
            cleaned_data.get("body") or ""
        ).strip():
            self.add_error("body", "Add post text before publishing or scheduling.")
        if status == Post.Status.PUBLISHED and publish_at and publish_at > now:
            status = Post.Status.SCHEDULED
            cleaned_data["status"] = status
        if status == Post.Status.SCHEDULED:
            if not publish_at:
                self.add_error("publish_at", "Choose a date and time for scheduled publishing.")
            elif publish_at <= now:
                self.add_error("publish_at", "Choose a future date and time.")
        elif status == Post.Status.DRAFT:
            cleaned_data["publish_at"] = None
        elif status == Post.Status.PUBLISHED:
            cleaned_data["publish_at"] = None
        uploads = cleaned_data.get("media_files", [])
        image_count = sum(
            1
            for upload in uploads
            if (getattr(upload, "content_type", "") or "").lower().startswith("image/")
            or upload.name.lower().endswith(
                (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg")
            )
        )
        descriptions = cleaned_data.get("media_alt_texts", [])
        if len(descriptions) > image_count:
            self.add_error(
                "media_alt_texts",
                "Add no more descriptions than the number of uploaded images.",
            )
        return cleaned_data

    def clean_body(self):
        from core.sanitize import sanitize_html

        return sanitize_html(self.cleaned_data.get("body", ""))

    def clean_hashtags_text(self):
        names = []
        for value in self.cleaned_data["hashtags_text"].split():
            name = value.removeprefix("#")
            if not re.fullmatch(r"[A-Za-z0-9_]{1,100}", name):
                raise forms.ValidationError(
                    "Use letters, numbers, and underscores for hashtags."
                )
            normalized = name.lower()
            if normalized not in names:
                names.append(normalized)
        from django.db.models.functions import Lower

        canonical = {
            row["lower_name"]: row["name"]
            for row in Hashtag.objects.annotate(lower_name=Lower("name"))
            .filter(lower_name__in=names)
            .values("name", "lower_name")
        }
        unknown = [name for name in names if name not in canonical]
        if unknown:
            raise forms.ValidationError(
                "Unknown hashtag(s): "
                + ", ".join(f"#{name}" for name in unknown)
                + ". Hashtags must already exist — pick from the suggested tags or create them first."
            )
        return [canonical[name] for name in names]

    def clean_media_alt_texts(self):
        raw_descriptions = self.cleaned_data["media_alt_texts"]
        descriptions = (
            [line.strip() for line in raw_descriptions.splitlines()]
            if raw_descriptions.strip()
            else []
        )
        if any(len(description) > 300 for description in descriptions):
            raise forms.ValidationError(
                "Each image description must be 300 characters or fewer."
            )
        return descriptions


class PostFilterForm(forms.Form):
    post_type = forms.ChoiceField(
        choices=Post.PostType.choices,
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    visibility = forms.ChoiceField(
        choices=Post.Visibility.choices,
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )


class ReactionForm(forms.Form):
    reaction_type = forms.ChoiceField(
        choices=Reaction.ReactionType.choices,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )


class EncouragementForm(forms.Form):
    recipient = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    body = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3, "class": "sc-input", "placeholder": "Send some motivation…"})
    )
    preset = forms.ChoiceField(
        choices=[
            ("", "Custom message"),
            ("You've got this! 💪", "You've got this! 💪"),
            ("Proud of your progress!", "Proud of your progress!"),
            ("Keep pushing — you're almost there!", "Keep pushing — you're almost there!"),
            ("Every rep counts. Keep going!", "Every rep counts. Keep going!"),
        ],
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    def clean_body(self):
        from core.sanitize import sanitize_html

        return sanitize_html(self.cleaned_data.get("body", ""))

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["recipient"].queryset = User.objects.exclude(pk=user.pk).order_by("username")


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 3, "class": "sc-input", "placeholder": "Write your comment…"})}

    def clean_body(self):
        from core.sanitize import sanitize_html

        return sanitize_html(self.cleaned_data.get("body", ""))
