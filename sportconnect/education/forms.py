from django import forms
from django.contrib.contenttypes.models import ContentType

from videos.models import Video

from .models import Article, Bookmark, Collection, LearningPath, LearningPathStep, Quiz, QuizChoice, QuizQuestion


class ArticleForm(forms.ModelForm):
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
            "body": forms.Textarea(attrs={"rows": 8}),
            "meta_title": forms.TextInput(attrs={"maxlength": 200}),
            "meta_description": forms.Textarea(
                attrs={"rows": 3, "maxlength": 300}
            ),
        }

    def clean_body(self):
        from core.sanitize import sanitize_html

        return sanitize_html(self.cleaned_data.get("body", ""), rich=True)


class BookmarkForm(forms.Form):
    target = forms.CharField(label="Content type (app.Model)")
    object_id = forms.IntegerField()
    note = forms.CharField(required=False, max_length=300)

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
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class LearningPathStepForm(forms.ModelForm):
    article = forms.ModelChoiceField(
        queryset=Article.objects.none(), required=False
    )
    video = forms.ModelChoiceField(queryset=Video.objects.none(), required=False)

    class Meta:
        model = LearningPathStep
        fields = ["position", "title", "description", "article", "video"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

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
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class QuizQuestionForm(forms.ModelForm):
    class Meta:
        model = QuizQuestion
        fields = ["prompt", "position"]
        widgets = {"prompt": forms.Textarea(attrs={"rows": 3})}


class QuizChoiceForm(forms.ModelForm):
    class Meta:
        model = QuizChoice
        fields = ["text", "is_correct", "position"]


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ["name", "description", "visibility"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class CollectionItemForm(forms.Form):
    target = forms.CharField(label="Content type (app.Model)")
    object_id = forms.IntegerField()
    position = forms.IntegerField(required=False, initial=0, min_value=0)

    def clean_target(self):
        value = self.cleaned_data["target"]
        try:
            app_label, model = value.split(".", 1)
            return ContentType.objects.get(app_label=app_label, model=model.lower())
        except (ValueError, ContentType.DoesNotExist) as exc:
            raise forms.ValidationError("Unknown content type.") from exc
