from django.contrib import admin

from .models import (
    Article, ArticleCategory, Bookmark, Collection, CollectionItem,
    LearningPath, LearningPathStep, Quiz, QuizAttempt, QuizChoice, QuizQuestion,
)


@admin.register(ArticleCategory)
class ArticleCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "parent"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "category", "status", "published_at"]
    list_filter = ["status", "category"]
    search_fields = ["title", "author__username"]
    prepopulated_fields = {"slug": ("title",)}


@admin.register(LearningPath)
class LearningPathAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "sport", "estimated_hours"]
    prepopulated_fields = {"slug": ("title",)}


class LearningPathStepInline(admin.TabularInline):
    model = LearningPathStep
    extra = 0


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "passing_score", "time_limit_minutes"]
    prepopulated_fields = {"slug": ("title",)}


@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    list_display = ["prompt", "quiz", "position"]


@admin.register(QuizChoice)
class QuizChoiceAdmin(admin.ModelAdmin):
    list_display = ["text", "question", "is_correct", "position"]
    list_filter = ["is_correct"]


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ["user", "quiz", "score", "passed", "completed_at"]
    list_filter = ["passed"]


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "visibility"]


@admin.register(CollectionItem)
class CollectionItemAdmin(admin.ModelAdmin):
    list_display = ["collection", "target", "position"]


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ["user", "target", "created_at"]
    search_fields = ["user__username"]
