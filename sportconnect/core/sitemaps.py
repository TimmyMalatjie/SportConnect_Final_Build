from django.contrib.sitemaps import Sitemap

from education.models import Article
from events.models import Event
from posts.models import Post
from profiles.models import Profile


class PublicProfileSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Profile.objects.filter(
            user__privacy_setting__visibility="public"
        ).select_related("user")

    def lastmod(self, profile):
        return profile.updated_at


class PublicPostSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.6

    def items(self):
        return Post.objects.published().filter(visibility=Post.Visibility.PUBLIC)

    def lastmod(self, post):
        return post.updated_at


class PublicEventSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.7

    def items(self):
        return Event.objects.filter(
            status=Event.Status.PUBLISHED,
            visibility=Event.Visibility.PUBLIC,
        )

    def lastmod(self, event):
        return event.updated_at


class PublicArticleSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        return Article.objects.published().filter(
            visibility=Article.Visibility.PUBLIC
        )

    def lastmod(self, article):
        return article.updated_at
