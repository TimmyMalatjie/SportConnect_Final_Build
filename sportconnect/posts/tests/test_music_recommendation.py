from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from music.models import MusicPlaylist
from posts.forms import PostForm
from posts.models import Post


User = get_user_model()


class PostMusicRecommendationTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="music_post_author", password="pw")
        self.playlist = MusicPlaylist.objects.create(
            owner=self.author,
            name="Running mix",
            visibility=MusicPlaylist.Visibility.PUBLIC,
            external_playlist_url="https://open.spotify.com/playlist/run123",
            platform="spotify",
            external_playlist_id="run123",
        )

    def test_post_form_only_offers_playlists_the_author_can_see(self):
        other_user = User.objects.create_user(username="other_music_owner", password="pw")
        private_playlist = MusicPlaylist.objects.create(
            owner=other_user,
            name="Private mix",
            visibility=MusicPlaylist.Visibility.PRIVATE,
        )
        form = PostForm(
            data={
                "body": "Songs for today's run",
                "post_type": Post.PostType.MOTIVATION,
                "music_playlist": str(self.playlist.pk),
                "visibility": "public",
                "publish_at": "",
            },
            user=self.author,
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertNotIn(
            private_playlist.pk,
            form.fields["music_playlist"].queryset.values_list("pk", flat=True),
        )

    def test_public_post_renders_playlist_recommendation(self):
        post = Post.objects.create(
            author=self.author,
            body="Run-ready tracks.",
            post_type=Post.PostType.MOTIVATION,
            status=Post.Status.PUBLISHED,
            visibility=Post.Visibility.PUBLIC,
            music_playlist=self.playlist,
        )

        response = self.client.get(reverse("posts:post_detail", kwargs={"pk": post.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Running mix")
        self.assertContains(response, "https://open.spotify.com/embed/playlist/run123")
