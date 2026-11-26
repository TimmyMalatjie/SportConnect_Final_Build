from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from music.links import (
    MusicLinkError,
    fetch_music_metadata,
    get_music_embed_url,
    parse_music_playlist_url,
)
from music.models import MusicAccountLink


class MusicPlaylistLinkTests(SimpleTestCase):
    def test_supported_platform_playlist_links_are_recognized(self):
        examples = [
            ("https://open.spotify.com/playlist/spotify123", MusicAccountLink.Platform.SPOTIFY),
            ("https://music.apple.com/us/playlist/run-mix/123", MusicAccountLink.Platform.APPLE_MUSIC),
            ("https://music.youtube.com/playlist?list=yt123", MusicAccountLink.Platform.YOUTUBE_MUSIC),
            ("https://soundcloud.com/runner/sets/run-mix", MusicAccountLink.Platform.SOUNDCLOUD),
            ("https://www.deezer.com/en/playlist/123", MusicAccountLink.Platform.DEEZER),
            ("https://listen.tidal.com/playlist/123", MusicAccountLink.Platform.TIDAL),
            ("https://audiomack.com/runner/playlist/run-mix", MusicAccountLink.Platform.AUDIOMACK),
            ("https://www.boomplay.com/playlists/123", MusicAccountLink.Platform.BOOMPLAY),
            ("https://play.anghami.com/playlist/123", MusicAccountLink.Platform.ANGHAMI),
        ]

        for url, expected_platform in examples:
            with self.subTest(url=url):
                self.assertEqual(parse_music_playlist_url(url).platform, expected_platform)

    def test_rejects_non_https_and_untrusted_hosts(self):
        for url in (
            "http://open.spotify.com/playlist/123",
            "https://open.spotify.com.attacker.invalid/playlist/123",
            "https://example.com/playlist/123",
            "https://open.spotify.com:bad/playlist/123",
        ):
            with self.subTest(url=url), self.assertRaises(MusicLinkError):
                parse_music_playlist_url(url)

    def test_spotify_playlist_has_embedded_preview_url(self):
        self.assertEqual(
            get_music_embed_url("https://open.spotify.com/playlist/spotify123"),
            "https://open.spotify.com/embed/playlist/spotify123",
        )

    @patch("music.links.build_opener")
    def test_fetch_metadata_reads_open_graph_title_artist_and_cover(self, build_opener):
        response = MagicMock()
        response.__enter__.return_value = response
        response.headers.get_content_charset.return_value = "utf-8"
        response.read.return_value = (
            b'<meta property="og:title" content="Run Mix">'
            b'<meta property="music:musician" content="Athlete DJ">'
            b'<meta property="og:image" content="https://cdn.example/cover.jpg">'
        )
        opener = build_opener.return_value
        opener.open.return_value = response

        metadata = fetch_music_metadata("https://open.spotify.com/playlist/spotify123")

        self.assertEqual(metadata.title, "Run Mix")
        self.assertEqual(metadata.artist, "Athlete DJ")
        self.assertEqual(metadata.cover_art_url, "https://cdn.example/cover.jpg")
        opener.open.assert_called_once()
