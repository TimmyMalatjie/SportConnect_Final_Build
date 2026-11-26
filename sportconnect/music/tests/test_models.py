from django.contrib.auth import get_user_model
from django.test import TestCase

from music.models import MusicAccountLink, MusicChallenge, MusicPlaylist
from music.services import join_music_challenge, link_music_account

User = get_user_model()


class MusicTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="musician", password="pw")

    def test_link_music_account(self):
        link = link_music_account(self.user, MusicAccountLink.Platform.SPOTIFY, "ext1", "DJ")
        self.assertEqual(link.platform, MusicAccountLink.Platform.SPOTIFY)
        self.assertTrue(link.is_active)

    def test_music_playlist_create(self):
        pl = MusicPlaylist.objects.create(owner=self.user, name="Workout mix")
        self.assertEqual(str(pl), "Workout mix")

    def test_join_music_challenge(self):
        challenge = MusicChallenge.objects.create(owner=self.user, title="30 day challenge")
        entry = join_music_challenge(self.user, challenge, submitted_url="https://example.com/track")
        self.assertEqual(entry.challenge, challenge)
        self.assertEqual(entry.user, self.user)
