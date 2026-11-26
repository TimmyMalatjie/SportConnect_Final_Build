from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from education.models import Article

User = get_user_model()


class ArticleSeoTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="article_author", password="pw")

    def test_public_article_has_metadata_and_structured_data(self):
        article = Article.objects.create(
            author=self.author,
            title="Training recovery basics",
            meta_title="Recovery guidance for athletes",
            meta_description="Practical recovery advice for active athletes.",
            body="Recovery article body.",
            status=Article.Status.PUBLISHED,
            visibility=Article.Visibility.PUBLIC,
            published_at=timezone.now(),
        )

        response = self.client.get(
            reverse("education:article_detail", kwargs={"slug": article.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<title>Recovery guidance for athletes")
        self.assertContains(response, "application/ld+json")
        self.assertContains(response, '"@type": "BlogPosting"')
        self.assertContains(response, "Practical recovery advice for active athletes.")

    def test_nonpublic_article_is_not_indexed_or_given_schema(self):
        article = Article.objects.create(
            author=self.author,
            title="Private training notes",
            body="Private article body.",
            status=Article.Status.DRAFT,
            visibility=Article.Visibility.PRIVATE,
        )
        self.client.force_login(self.author)

        response = self.client.get(
            reverse("education:article_detail", kwargs={"slug": article.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<meta name="robots" content="noindex,nofollow">')
        self.assertNotContains(response, "application/ld+json")
