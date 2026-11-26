from django.contrib.auth import get_user_model
from django.test import TestCase

from videos.models import LiveStream, Video, VideoPlaylist
from videos.services import add_video_to_playlist, create_playlist

User = get_user_model()


class VideoTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="uploader", password="pw")
        self.video = Video.objects.create(uploader=self.user, title="Test Video", status=Video.Status.PUBLISHED)

    def test_video_str_and_slug(self):
        self.assertEqual(str(self.video), "Test Video")
        self.assertTrue(self.video.slug)

    def test_create_playlist_and_add_video(self):
        playlist = create_playlist(self.user, "My Playlist")
        item = add_video_to_playlist(playlist, self.video)
        self.assertEqual(item.playlist, playlist)
        self.assertEqual(item.video, self.video)

    def test_livestream_slug(self):
        stream = LiveStream.objects.create(host=self.user, title="Live One")
        self.assertTrue(stream.slug)
        self.assertEqual(stream.status, LiveStream.Status.SCHEDULED)
