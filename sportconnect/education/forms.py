from django import forms
from django.contrib.contenttypes.models import ContentType

from videos.models import Video

from .models import Article, Bookmark, Collection, LearningPath, LearningPathStep, Quiz, QuizChoice, QuizQuestion


def _bookmarkable_content_type_choices():
    """app_label.model choices for content that can be bookmarked/collected."""
    wanted = {
        ("education", "article"),
        ("videos", "video"),
        ("videos", "reel"),
        ("posts", "post"),
        ("events", "event"),
        ("communities", "community"),
        ("shop", "product"),
        ("jobs", "joblisting"),
        ("challenges", "challenge"),
        ("teams", "team"),
    }
    content_types = ContentType.objects.filter(
        app_label__in={app for app, _ in wanted},
        model__in={model for _, model in wanted},
    ).order_by("app_label", "model")
    return [
        (f"{ct.app_label}.{ct.model}", ct.name.title())
        for ct in content_types
        if (ct.app_label, ct.model) in wanted
    ]


class ArticleForm(forms.ModelForm):
    topic = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = Article
        fields = [
            "title",
            "category",
            "excerpt",
            "body",
            "visibility",
            "status",
            "read_minutes",
            "topic",
            "sport",
            "skill_level",
            "meta_title",
            "meta_description",
            "expert_verified",
        ]
        labels = {
            "meta_title": "Search title",
            "meta_description": "Search description",
        }
        help_texts = {
            "meta_title": "Optional title shown in search and link previews.",
            "meta_description": "Optional summary shown in search and link previews.",
        }
        widgets = {
            "body": forms.Textarea(attrs={"rows": 8, "class": "sc-input"}),
            "meta_title": forms.TextInput(attrs={"maxlength": 200, "class": "sc-input"}),
            "meta_description": forms.Textarea(
                attrs={"rows": 3, "maxlength": 300, "class": "sc-input"}
            ),
            "category": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "status": forms.Select(attrs={"class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "skill_level": forms.Select(attrs={"class": "sc-input"}),
            "excerpt": forms.Textarea(attrs={"class": "sc-input", "rows": 3}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "read_minutes": forms.NumberInput(attrs={"class": "sc-input"}),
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

    def clean_body(self):
        from core.sanitize import sanitize_html

        return sanitize_html(self.cleaned_data.get("body", ""), rich=True)


class BookmarkForm(forms.Form):
    target = forms.ChoiceField(
        label="Content type",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    object_id = forms.IntegerField(
        widget=forms.NumberInput(attrs={"class": "sc-input"})
    )
    note = forms.CharField(
        required=False,
        max_length=300,
        widget=forms.TextInput(attrs={"class": "sc-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["target"].widget = forms.Select(attrs={"class": "sc-input"})
        self.fields["target"].choices = _bookmarkable_content_type_choices()

    def clean_target(self):
        value = self.cleaned_data["target"]
        try:
            app_label, model = value.split(".", 1)
            return ContentType.objects.get(app_label=app_label, model=model.lower())
        except (ValueError, ContentType.DoesNotExist) as exc:
            raise forms.ValidationError("Unknown content type.") from exc


class LearningPathForm(forms.ModelForm):
    class Meta:
        model = LearningPath
        fields = [
            "title", "description", "sport", "estimated_hours",
            "skill_level", "visibility",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "sport": forms.Select(attrs={"class": "sc-input"}),
            "skill_level": forms.Select(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "estimated_hours": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class LearningPathStepForm(forms.ModelForm):
    article = forms.ModelChoiceField(
        queryset=Article.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    video = forms.ModelChoiceField(
        queryset=Video.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "sc-input"}),
    )

    class Meta:
        model = LearningPathStep
        fields = ["position", "title", "description", "article", "video"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "position": forms.NumberInput(attrs={"class": "sc-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["article"].queryset = Article.objects.published()
        self.fields["video"].queryset = Video.objects.filter(uploader=user)


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = [
            "title", "description", "passing_score",
            "time_limit_minutes", "visibility",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "class": "sc-input"}),
            "title": forms.TextInput(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
            "passing_score": forms.NumberInput(attrs={"class": "sc-input"}),
            "time_limit_minutes": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class QuizQuestionForm(forms.ModelForm):
    class Meta:
        model = QuizQuestion
        fields = ["prompt", "position"]
        widgets = {
            "prompt": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "position": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class QuizChoiceForm(forms.ModelForm):
    class Meta:
        model = QuizChoice
        fields = ["text", "is_correct", "position"]
        widgets = {
            "text": forms.TextInput(attrs={"class": "sc-input"}),
            "position": forms.NumberInput(attrs={"class": "sc-input"}),
        }


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ["name", "description", "visibility"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3, "class": "sc-input"}),
            "name": forms.TextInput(attrs={"class": "sc-input"}),
            "visibility": forms.Select(attrs={"class": "sc-input"}),
        }


class CollectionItemForm(forms.Form):
    target = forms.ChoiceField(
        label="Content type",
        widget=forms.Select(attrs={"class": "sc-input"}),
    )
    object_id = forms.IntegerField(
        widget=forms.NumberInput(attrs={"class": "sc-input"})
    )
    position = forms.IntegerField(
        required=False,
        initial=0,
        min_value=0,
        widget=forms.NumberInput(attrs={"class": "sc-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["target"].widget = forms.Select(attrs={"class": "sc-input"})
        self.fields["target"].choices = _bookmarkable_content_type_choices()

    def clean_target(self):
        value = self.cleaned_data["target"]
        try:
            app_label, model = value.split(".", 1)
            return ContentType.objects.get(app_label=app_label, model=model.lower())
        except (ValueError, ContentType.DoesNotExist) as exc:
            raise forms.ValidationError("Unknown content type.") from exc
