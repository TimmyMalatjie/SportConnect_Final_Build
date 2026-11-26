from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from core.sitemaps import PublicPostSitemap, PublicProfileSitemap
from education.models import Article
from media.models import MediaAsset
from posts.forms import PostForm
from posts.models import Post, PostMedia
from posts.seo import analyze_post_seo
from privacy.models import PrivacySetting

User = get_user_model()


class PostSeoTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="seo_author", password="pw")
        self.client.force_login(self.author)

    def test_complete_metadata_scores_well_and_suggests_relevant_terms(self):
        post = Post(
            body=" ".join(
                ["Running endurance training supports stronger weekly mileage."] * 10
            ),
            post_type=Post.PostType.TRAINING_UPDATE,
            meta_title="Build running endurance with weekly mileage",
            meta_description=(
                "Practical running endurance guidance for athletes building "
                "weekly mileage, training consistency, confidence, and progress "
                "throughout training season."
            ),
            topic="running",
        )

        result = analyze_post_seo(post)

        self.assertEqual(result["score"], 100)
        self.assertIn("running", result["keyword_suggestions"])

    def test_missing_search_metadata_lowers_score(self):
        post = Post(
            body="A short update.",
            post_type=Post.PostType.PROGRESS,
        )

        result = analyze_post_seo(post)

        self.assertLess(result["score"], 100)
        self.assertFalse(result["checks"][0]["passed"])
        self.assertFalse(result["checks"][1]["passed"])

    def test_uploaded_image_alt_text_is_saved_on_the_media_asset(self):
        upload = SimpleUploadedFile(
            "training-run.jpg", b"test-image", content_type="image/jpeg"
        )

        def create_asset(owner, file, alt_text=""):
            return MediaAsset.objects.create(
                owner=owner,
                file="training-run.jpg",
                mime_type=file.content_type,
                alt_text=alt_text,
            )

        with patch("posts.views.create_media_asset", side_effect=create_asset):
            response = self.client.post(
                reverse("posts:post_create"),
                {
                    "body": "A training update with a route photo.",
                    "post_type": Post.PostType.TRAINING_UPDATE,
                    "visibility": Post.Visibility.PUBLIC,
                    "status": Post.Status.PUBLISHED,
                    "media_alt_texts": "Runner completing a morning route",
                    "media_files": [upload],
                },
            )

        self.assertEqual(response.status_code, 302)
        media = PostMedia.objects.get(post__author=self.author).media
        self.assertEqual(media.alt_text, "Runner completing a morning route")

    def test_public_post_has_social_metadata_and_structured_data(self):
        post = Post.objects.create(
            author=self.author,
            body="A public training update",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.PUBLISHED,
            visibility=Post.Visibility.PUBLIC,
            meta_title="Training progress",
            meta_description="A useful training progress update.",
        )

        response = self.client.get(reverse("posts:post_detail", args=[post.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'property="og:title"')
        self.assertContains(response, "application/ld+json")
        self.assertContains(response, '"@type": "SocialMediaPosting"')

    def test_alt_text_lines_cannot_exceed_uploaded_image_count(self):
        upload = SimpleUploadedFile(
            "training-run.jpg", b"test-image", content_type="image/jpeg"
        )
        form = PostForm(
            data={
                "body": "",
                "post_type": Post.PostType.TRAINING_UPDATE,
                "visibility": Post.Visibility.PUBLIC,
                "status": Post.Status.DRAFT,
                "media_alt_texts": "First image\nSecond image",
            },
            files={"media_files": [upload]},
            user=self.author,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("media_alt_texts", form.errors)

    def test_sitemap_excludes_private_posts_and_profiles(self):
        public_post = Post.objects.create(
            author=self.author,
            body="Public training update",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.PUBLISHED,
            visibility=Post.Visibility.PUBLIC,
        )
        private_post = Post.objects.create(
            author=self.author,
            body="Private training update",
            post_type=Post.PostType.TRAINING_UPDATE,
            status=Post.Status.PUBLISHED,
            visibility=Post.Visibility.PRIVATE,
        )
        PrivacySetting.objects.update_or_create(
            user=self.author,
            defaults={"visibility": "private"},
        )

        self.assertIn(public_post, PublicPostSitemap().items())
        self.assertNotIn(private_post, PublicPostSitemap().items())
        self.assertNotIn(self.author.profile, PublicProfileSitemap().items())

    def test_titled_articles_receive_unique_clean_slugs(self):
        first = Article.objects.create(
            author=self.author,
            title="Running & Recovery",
            body="Article body",
        )
        second = Article.objects.create(
            author=self.author,
            title="Running & Recovery",
            body="Another article body",
        )

        self.assertEqual(first.slug, "running-recovery")
        self.assertEqual(second.slug, "running-recovery-2")

    def test_robots_and_sitemap_endpoints_are_available(self):
        sitemap_response = self.client.get(reverse("sitemap"))
        robots_response = self.client.get(reverse("robots_txt"))

        self.assertEqual(sitemap_response.status_code, 200)
        self.assertEqual(robots_response.status_code, 200)
        self.assertIn(reverse("sitemap"), robots_response.content.decode())
