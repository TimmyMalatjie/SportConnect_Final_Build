from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.html import strip_tags
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from core.managers import publicly_visible

from .forms import (
    ArticleForm,
    BookmarkForm,
    CollectionForm,
    CollectionItemForm,
    LearningPathForm,
    LearningPathStepForm,
    QuizChoiceForm,
    QuizForm,
    QuizQuestionForm,
)
from .models import (
    Article,
    Bookmark,
    Collection,
    LearningPath,
    LearningPathEnrollment,
    LearningPathStep,
    Quiz,
    QuizChoice,
    QuizQuestion,
)
from .services import (
    add_collection_item,
    can_edit_article,
    create_collection,
    enroll_in_path,
    remove_collection_item,
    score_quiz_attempt,
    toggle_path_step,
    unenroll_from_path,
)
from core.view_mixins import OwnerScopedQuerysetMixin, apply_search


class ArticleListView(ListView):
    model = Article
    paginate_by = 20

    def get_queryset(self):
        queryset = Article.objects.published().visible_to(self.request.user)
        topic = (self.request.GET.get("topic") or self.request.GET.get("q") or "").strip()
        sport = self.request.GET.get("sport", "")
        skill_level = self.request.GET.get("skill_level", "")
        if topic:
            queryset = queryset.filter(
                Q(topic__icontains=topic)
                | Q(title__icontains=topic)
                | Q(excerpt__icontains=topic)
            )
        if sport:
            queryset = queryset.filter(sport_id=sport)
        if skill_level in ("beginner", "intermediate", "advanced"):
            queryset = queryset.filter(skill_level=skill_level)
        category = self.request.GET.get("category", "").strip()
        if category:
            queryset = queryset.filter(category__slug=category)
        return queryset.select_related("author", "sport", "category")


class NewsListView(ArticleListView):
    """Sports news — articles in the 'news' category."""

    def get_queryset(self):
        return super().get_queryset().filter(category__slug="news")


class LearningHubView(TemplateView):
    """Aggregated learning surface: latest articles, paths and quizzes."""

    template_name = "education/learning_hub.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["latest_articles"] = (
            Article.objects.published().visible_to(user)
            .select_related("author", "sport", "category")
            .order_by("-published_at")[:8]
        )
        context["learning_paths"] = (
            LearningPath.objects.visible_to(user)
            .select_related("owner").order_by("title")[:6]
        )
        context["quizzes"] = (
            Quiz.objects.visible_to(user).select_related("owner")
            .order_by("title")[:6]
        )
        from .models import ArticleCategory
        context["categories"] = ArticleCategory.objects.all()[:20]
        return context


class ArticleDetailView(DetailView):
    model = Article

    def get_queryset(self):
        return publicly_visible(
            Article.objects.visible_to(self.request.user),
            self.request.user,
            "author",
            [Article.Status.PUBLISHED],
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_edit"] = can_edit_article(self.request.user, self.object)
        if (
            self.object.status == Article.Status.PUBLISHED
            and self.object.visibility == Article.Visibility.PUBLIC
        ):
            article_schema = {
                "@context": "https://schema.org",
                "@type": "BlogPosting",
                "headline": self.object.meta_title or self.object.title,
                "articleBody": strip_tags(self.object.body),
                "url": self.request.build_absolute_uri(
                    self.object.get_absolute_url()
                ),
                "author": {
                    "@type": "Person",
                    "name": self.object.author.get_full_name()
                    or self.object.author.username,
                },
                "datePublished": self.object.published_at or self.object.created_at,
                "dateModified": self.object.updated_at,
            }
            article_description = (
                self.object.meta_description or self.object.excerpt
            )
            if article_description:
                article_schema["description"] = strip_tags(article_description)
            if self.object.cover_asset_id:
                image_url = self.request.build_absolute_uri(
                    self.object.cover_asset.file.url
                )
                article_schema["image"] = image_url
                context["social_image_url"] = image_url
            context["structured_data"] = article_schema
        return context


class ArticleCreateView(LoginRequiredMixin, CreateView):
    model = Article
    form_class = ArticleForm

    def form_valid(self, form):
        form.instance.author = self.request.user
        if form.instance.status == Article.Status.PUBLISHED and not form.instance.published_at:
            form.instance.published_at = timezone.now()
        return super().form_valid(form)


class ArticleUpdateView(LoginRequiredMixin, UpdateView):
    model = Article
    form_class = ArticleForm

    def get_queryset(self):
        qs = Article.objects.all()
        if self.request.user.is_staff:
            return qs
        return qs.filter(author=self.request.user)

    def form_valid(self, form):
        if form.instance.status == Article.Status.PUBLISHED and not form.instance.published_at:
            form.instance.published_at = timezone.now()
        messages.success(self.request, "Article updated.")
        return super().form_valid(form)


class ArticleDeleteView(LoginRequiredMixin, DeleteView):
    model = Article

    def get_queryset(self):
        qs = Article.objects.all()
        if self.request.user.is_staff:
            return qs
        return qs.filter(author=self.request.user)

    def get_success_url(self):
        messages.success(self.request, "Article deleted.")
        return reverse("education:article_list")


class LearningPathListView(ListView):
    model = LearningPath
    paginate_by = 20

    def get_queryset(self):
        queryset = LearningPath.objects.visible_to(self.request.user)
        sport = self.request.GET.get("sport", "")
        skill_level = self.request.GET.get("skill_level", "")
        if sport:
            queryset = queryset.filter(sport_id=sport)
        if skill_level in ("beginner", "intermediate", "advanced"):
            queryset = queryset.filter(skill_level=skill_level)
        return apply_search(
            queryset.select_related("owner", "sport").order_by("title"),
            self.request,
            ["title", "description", "sport__name"],
        )


def _can_manage_learning_content(user, obj):
    return user.is_authenticated and (
        user.is_staff or obj.owner_id == user.pk
    )


class LearningPathCreateView(LoginRequiredMixin, CreateView):
    model = LearningPath
    form_class = LearningPathForm
    template_name = "education/learningpath_form.html"

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Learning path created.")
        return response


class LearningPathUpdateView(LoginRequiredMixin, UpdateView):
    model = LearningPath
    form_class = LearningPathForm
    template_name = "education/learningpath_form.html"

    def get_queryset(self):
        qs = LearningPath.objects.all()
        if self.request.user.is_staff:
            return qs
        return qs.filter(owner=self.request.user)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Learning path updated.")
        return response


class LearningPathDeleteView(LoginRequiredMixin, DeleteView):
    model = LearningPath
    template_name = "education/learningpath_confirm_delete.html"
    success_url = reverse_lazy("education:learningpath_list")

    def get_queryset(self):
        qs = LearningPath.objects.all()
        if self.request.user.is_staff:
            return qs
        return qs.filter(owner=self.request.user)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Learning path deleted.")
        return response


def _get_managed_path(request, slug):
    path = get_object_or_404(LearningPath, slug=slug)
    if not _can_manage_learning_content(request.user, path):
        messages.error(request, "Permission denied.")
        return None
    return path


@login_required
def learningpathstep_create(request, slug):
    path = _get_managed_path(request, slug)
    if path is None:
        return redirect("education:learningpath_list")
    if request.method == "POST":
        form = LearningPathStepForm(request.POST, user=request.user)
        if form.is_valid():
            step = form.save(commit=False)
            step.path = path
            step.save()
            messages.success(request, "Step added.")
            return redirect(path.get_absolute_url())
    else:
        form = LearningPathStepForm(user=request.user)
        form.fields["position"].initial = (path.steps.count() + 1)
    return render(
        request,
        "education/learningpathstep_form.html",
        {"form": form, "path": path},
    )


@login_required
def learningpathstep_update(request, slug, step_id):
    path = _get_managed_path(request, slug)
    if path is None:
        return redirect("education:learningpath_list")
    step = get_object_or_404(LearningPathStep, pk=step_id, path=path)
    if request.method == "POST":
        form = LearningPathStepForm(request.POST, instance=step, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Step updated.")
            return redirect(path.get_absolute_url())
    else:
        form = LearningPathStepForm(instance=step, user=request.user)
    return render(
        request,
        "education/learningpathstep_form.html",
        {"form": form, "path": path, "step": step},
    )


@login_required
@require_POST
def learningpathstep_delete(request, slug, step_id):
    path = _get_managed_path(request, slug)
    if path is not None:
        step = get_object_or_404(LearningPathStep, pk=step_id, path=path)
        step.delete()
        messages.success(request, "Step removed.")
        return redirect(path.get_absolute_url())
    return redirect("education:learningpath_list")


class LearningPathDetailView(DetailView):
    model = LearningPath

    def get_queryset(self):
        return LearningPath.objects.visible_to(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["steps"] = self.object.steps.select_related("article", "video").all()
        context["expert_verified"] = self.object.expert_verified
        context["can_manage"] = _can_manage_learning_content(
            self.request.user, self.object
        )
        enrollment = None
        if self.request.user.is_authenticated:
            enrollment = (
                LearningPathEnrollment.objects.filter(
                    path=self.object, user=self.request.user
                )
                .prefetch_related("completed_steps")
                .first()
            )
        context["enrollment"] = enrollment
        context["completed_step_ids"] = (
            set(enrollment.completed_steps.values_list("pk", flat=True))
            if enrollment else set()
        )
        total = context["steps"].count()
        context["progress_percent"] = (
            round(len(context["completed_step_ids"]) * 100 / total) if total else 0
        )
        return context


@login_required
@require_POST
def learningpath_enroll(request, slug):
    path = get_object_or_404(
        LearningPath.objects.visible_to(request.user), slug=slug
    )
    if LearningPathEnrollment.objects.filter(
        path=path, user=request.user
    ).exists():
        unenroll_from_path(request.user, path)
        messages.success(request, "Unenrolled from learning path.")
    else:
        enroll_in_path(request.user, path)
        messages.success(request, "Enrolled in learning path.")
    return redirect(path.get_absolute_url())


@login_required
@require_POST
def learningpathstep_toggle(request, slug, step_id):
    path = get_object_or_404(
        LearningPath.objects.visible_to(request.user), slug=slug
    )
    step = get_object_or_404(LearningPathStep, pk=step_id, path=path)
    enrollment = enroll_in_path(request.user, path)
    toggle_path_step(enrollment, step)
    return redirect(path.get_absolute_url())


class BookmarkListView(LoginRequiredMixin, ListView):
    model = Bookmark
    paginate_by = 20
    context_object_name = "bookmark_list"

    def get_queryset(self):
        return apply_search(
            Bookmark.objects.filter(user=self.request.user).select_related(
                "content_type"
            ),
            self.request,
            ["note"],
        )


@login_required
def bookmark_toggle(request):
    if request.method != "POST":
        return redirect("education:bookmark_list")
    form = BookmarkForm(request.POST)
    if form.is_valid():
        content_type = form.cleaned_data["target"]
        object_id = form.cleaned_data["object_id"]
        existing = Bookmark.objects.filter(
            user=request.user,
            content_type=content_type,
            object_id=object_id,
        ).first()
        if existing:
            existing.delete()
        else:
            Bookmark.objects.create(
                user=request.user,
                content_type=content_type,
                object_id=object_id,
                note=form.cleaned_data.get("note", ""),
            )
    return redirect(request.POST.get("next") or "education:bookmark_list")


@login_required
@require_POST
def article_comment(request, slug):
    article = get_object_or_404(
        Article.objects.visible_to(request.user),
        slug=slug,
    )
    body = request.POST.get("body", "").strip()
    if body:
        from posts.forms import CommentForm
        from posts.services import add_comment, create_mentions
        form = CommentForm({"body": body})
        if form.is_valid():
            parent = None
            parent_id = request.POST.get("parent")
            if parent_id:
                from posts.models import Comment
                parent = get_object_or_404(
                    Comment,
                    pk=parent_id,
                    content_type__app_label="education",
                    content_type__model="article",
                    object_id=article.pk,
                )
            comment = add_comment(
                request.user,
                article,
                form.cleaned_data["body"],
                parent=parent,
            )
            create_mentions(request.user, comment)
            messages.success(request, "Comment added.")
    return redirect(article.get_absolute_url())


class QuizListView(ListView):
    model = Quiz
    template_name = "education/quiz_list.html"
    context_object_name = "quiz_list"
    paginate_by = 20

    def get_queryset(self):
        return apply_search(
            Quiz.objects.visible_to(self.request.user),
            self.request,
            ["title", "description"],
        )


class QuizDetailView(DetailView):
    model = Quiz
    template_name = "education/quiz_detail.html"
    context_object_name = "quiz"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return Quiz.objects.visible_to(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["questions"] = self.object.questions.prefetch_related("choices").all()
        if self.request.user.is_authenticated:
            context["attempts"] = self.object.attempts.filter(user=self.request.user).order_by("-created_at")[:10]
        context["can_manage"] = _can_manage_learning_content(
            self.request.user, self.object
        )
        return context


class QuizCreateView(LoginRequiredMixin, CreateView):
    model = Quiz
    form_class = QuizForm
    template_name = "education/quiz_form.html"

    def get_success_url(self):
        return reverse("education:quiz_detail", kwargs={"slug": self.object.slug})

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Quiz created.")
        return response


class QuizUpdateView(LoginRequiredMixin, UpdateView):
    model = Quiz
    form_class = QuizForm
    template_name = "education/quiz_form.html"

    def get_queryset(self):
        qs = Quiz.objects.all()
        if self.request.user.is_staff:
            return qs
        return qs.filter(owner=self.request.user)

    def get_success_url(self):
        return reverse("education:quiz_detail", kwargs={"slug": self.object.slug})

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Quiz updated.")
        return response


class QuizDeleteView(LoginRequiredMixin, DeleteView):
    model = Quiz
    template_name = "education/quiz_confirm_delete.html"
    success_url = reverse_lazy("education:quiz_list")

    def get_queryset(self):
        qs = Quiz.objects.all()
        if self.request.user.is_staff:
            return qs
        return qs.filter(owner=self.request.user)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Quiz deleted.")
        return response


def _get_managed_quiz(request, slug):
    quiz = get_object_or_404(Quiz, slug=slug)
    if not _can_manage_learning_content(request.user, quiz):
        messages.error(request, "Permission denied.")
        return None
    return quiz


@login_required
def quizquestion_create(request, slug):
    quiz = _get_managed_quiz(request, slug)
    if quiz is None:
        return redirect("education:quiz_list")
    if request.method == "POST":
        form = QuizQuestionForm(request.POST)
        if form.is_valid():
            question = form.save(commit=False)
            question.quiz = quiz
            question.position = quiz.questions.count() + 1
            question.save()
            messages.success(request, "Question added.")
            return redirect("education:quiz_detail", slug=quiz.slug)
    else:
        form = QuizQuestionForm()
    return render(
        request,
        "education/quizquestion_form.html",
        {"form": form, "quiz": quiz},
    )


@login_required
def quizquestion_update(request, slug, question_id):
    quiz = _get_managed_quiz(request, slug)
    if quiz is None:
        return redirect("education:quiz_list")
    question = get_object_or_404(QuizQuestion, pk=question_id, quiz=quiz)
    if request.method == "POST":
        form = QuizQuestionForm(request.POST, instance=question)
        if form.is_valid():
            form.save()
            messages.success(request, "Question updated.")
            return redirect("education:quiz_detail", slug=quiz.slug)
    else:
        form = QuizQuestionForm(instance=question)
    return render(
        request,
        "education/quizquestion_form.html",
        {"form": form, "quiz": quiz, "question": question},
    )


@login_required
@require_POST
def quizquestion_delete(request, slug, question_id):
    quiz = _get_managed_quiz(request, slug)
    if quiz is not None:
        question = get_object_or_404(QuizQuestion, pk=question_id, quiz=quiz)
        question.delete()
        messages.success(request, "Question deleted.")
        return redirect("education:quiz_detail", slug=quiz.slug)
    return redirect("education:quiz_list")


@login_required
def quizchoice_create(request, slug, question_id):
    quiz = _get_managed_quiz(request, slug)
    if quiz is None:
        return redirect("education:quiz_list")
    question = get_object_or_404(QuizQuestion, pk=question_id, quiz=quiz)
    if request.method == "POST":
        form = QuizChoiceForm(request.POST)
        if form.is_valid():
            choice = form.save(commit=False)
            choice.question = question
            choice.position = question.choices.count() + 1
            choice.save()
            messages.success(request, "Choice added.")
            return redirect("education:quiz_detail", slug=quiz.slug)
    else:
        form = QuizChoiceForm()
    return render(
        request,
        "education/quizchoice_form.html",
        {"form": form, "quiz": quiz, "question": question},
    )


@login_required
def quizchoice_update(request, slug, question_id, choice_id):
    quiz = _get_managed_quiz(request, slug)
    if quiz is None:
        return redirect("education:quiz_list")
    question = get_object_or_404(QuizQuestion, pk=question_id, quiz=quiz)
    choice = get_object_or_404(QuizChoice, pk=choice_id, question=question)
    if request.method == "POST":
        form = QuizChoiceForm(request.POST, instance=choice)
        if form.is_valid():
            form.save()
            messages.success(request, "Choice updated.")
            return redirect("education:quiz_detail", slug=quiz.slug)
    else:
        form = QuizChoiceForm(instance=choice)
    return render(
        request,
        "education/quizchoice_form.html",
        {"form": form, "quiz": quiz, "question": question, "choice": choice},
    )


@login_required
@require_POST
def quizchoice_delete(request, slug, question_id, choice_id):
    quiz = _get_managed_quiz(request, slug)
    if quiz is not None:
        question = get_object_or_404(QuizQuestion, pk=question_id, quiz=quiz)
        choice = get_object_or_404(QuizChoice, pk=choice_id, question=question)
        choice.delete()
        messages.success(request, "Choice deleted.")
        return redirect("education:quiz_detail", slug=quiz.slug)
    return redirect("education:quiz_list")


@login_required
def quiz_take(request, slug):
    quiz = get_object_or_404(Quiz.objects.visible_to(request.user), slug=slug)
    questions = quiz.questions.prefetch_related("choices").all()
    if request.method == "POST":
        answers = {}
        for q in questions:
            answers[str(q.pk)] = request.POST.getlist(f"question_{q.pk}")
        attempt = score_quiz_attempt(quiz, request.user, answers)
        messages.success(request, f"Quiz submitted. Score: {attempt.score}%")
        return redirect("education:quiz_detail", slug=quiz.slug)
    return render(request, "education/quiz_take.html", {"quiz": quiz, "questions": questions})


class CollectionListView(LoginRequiredMixin, ListView):
    model = Collection
    template_name = "education/collection_list.html"
    context_object_name = "collection_list"
    paginate_by = 20

    def get_queryset(self):
        return apply_search(
            Collection.objects.filter(owner=self.request.user).order_by(
                "-created_at"
            ),
            self.request,
            ["name", "description"],
        )


@login_required
def collection_create(request):
    if request.method == "POST":
        form = CollectionForm(request.POST)
        if form.is_valid():
            collection = form.save(commit=False)
            collection.owner = request.user
            collection.save()
            messages.success(request, "Collection created.")
            return redirect("education:collection_detail", pk=collection.pk)
    else:
        form = CollectionForm()
    return render(request, "education/collection_form.html", {"form": form})


class CollectionDetailView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DetailView):
    model = Collection
    template_name = "education/collection_detail.html"
    context_object_name = "collection"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["items"] = self.object.items.select_related("content_type")
        context["item_form"] = CollectionItemForm()
        return context


class CollectionUpdateView(LoginRequiredMixin, OwnerScopedQuerysetMixin, UpdateView):
    model = Collection
    form_class = CollectionForm
    template_name = "education/collection_form.html"
    context_object_name = "collection"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Collection updated.")
        return response

    def get_success_url(self):
        return reverse("education:collection_detail", kwargs={"pk": self.object.pk})


class CollectionDeleteView(LoginRequiredMixin, OwnerScopedQuerysetMixin, DeleteView):
    model = Collection
    template_name = "education/collection_confirm_delete.html"
    context_object_name = "collection"
    success_url = reverse_lazy("education:collection_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Collection deleted.")
        return response


@login_required
@require_POST
def collection_add_item(request, pk):
    collection = get_object_or_404(Collection, pk=pk, owner=request.user)
    form = CollectionItemForm(request.POST)
    if form.is_valid():
        ct = form.cleaned_data["target"]
        object_id = form.cleaned_data["object_id"]
        model = ct.model_class()
        target = model.objects.filter(pk=object_id).first() if model else None
        if target:
            add_collection_item(collection, target, position=form.cleaned_data.get("position") or 0)
            messages.success(request, "Item added to collection.")
        else:
            messages.error(request, "Target not found.")
    else:
        messages.error(request, "Invalid item.")
    return redirect("education:collection_detail", pk=pk)


@login_required
@require_POST
def collection_remove_item(request, pk, item_id):
    collection = get_object_or_404(Collection, pk=pk, owner=request.user)
    remove_collection_item(collection, item_id)
    messages.success(request, "Item removed.")
    return redirect("education:collection_detail", pk=pk)


article_list = ArticleListView.as_view()
news_list = NewsListView.as_view()
learning_hub = LearningHubView.as_view()
article_detail = ArticleDetailView.as_view()
article_create = ArticleCreateView.as_view()
article_update = ArticleUpdateView.as_view()
article_delete = ArticleDeleteView.as_view()
learningpath_list = LearningPathListView.as_view()
learningpath_detail = LearningPathDetailView.as_view()
learningpath_create = LearningPathCreateView.as_view()
learningpath_update = LearningPathUpdateView.as_view()
learningpath_delete = LearningPathDeleteView.as_view()
quiz_create = QuizCreateView.as_view()
quiz_update = QuizUpdateView.as_view()
quiz_delete = QuizDeleteView.as_view()
bookmark_list = BookmarkListView.as_view()
quiz_list = QuizListView.as_view()
quiz_detail = QuizDetailView.as_view()
collection_list = CollectionListView.as_view()
collection_detail = CollectionDetailView.as_view()
collection_update = CollectionUpdateView.as_view()
collection_delete = CollectionDeleteView.as_view()
