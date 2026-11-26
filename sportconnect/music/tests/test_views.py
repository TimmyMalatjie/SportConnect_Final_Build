from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch

from communities.models import Community, CommunityMembership
from connections.models import Connection
from music.links import MusicMetadata
from music.models import MusicChallenge, MusicPlaylist, MusicTrackLink


User = get_user_model()


class MusicPlaylistCrudViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="playlist_owner", password="pw")
        self.other_user = User.objects.create_user(username="playlist_other", password="pw")
        self.playlist = MusicPlaylist.objects.create(
            owner=self.owner,
            name="Long run",
            description="Steady tempo",
            visibility=MusicPlaylist.Visibility.PRIVATE,
        )

    def test_owner_can_create_update_and_delete_playlist(self):
        self.client.force_login(self.owner)
        create_response = self.client.post(
            reverse("music:music_playlist_create"),
            {
                "name": "Interval session",
                "description": "Fast tracks",
                "platform": "",
                "external_playlist_id": "",
                "visibility": "private",
            },
        )
        created = MusicPlaylist.objects.get(name="Interval session")
        self.assertRedirects(
            create_response,
            reverse("music:musicplaylist_detail", kwargs={"pk": created.pk}),
        )

        update_response = self.client.post(
            reverse("music:musicplaylist_update", kwargs={"pk": created.pk}),
            {
                "name": "Intervals updated",
                "description": "New tracks",
                "platform": "",
                "external_playlist_id": "",
                "visibility": "private",
            },
        )
        self.assertRedirects(
            update_response,
            reverse("music:musicplaylist_detail", kwargs={"pk": created.pk}),
        )
        created.refresh_from_db()
        self.assertEqual(created.name, "Intervals updated")

        delete_url = reverse("music:musicplaylist_delete", kwargs={"pk": created.pk})
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        delete_response = self.client.post(delete_url)
        self.assertRedirects(delete_response, reverse("music:musicplaylist_list"))
        self.assertFalse(MusicPlaylist.objects.filter(pk=created.pk).exists())

    def test_playlist_list_uses_dashboard_and_owner_scope(self):
        MusicPlaylist.objects.create(owner=self.other_user, name="Private playlist")
        self.client.force_login(self.owner)

        response = self.client.get(reverse("music:musicplaylist_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.playlist.name)
        self.assertNotContains(response, "Private playlist")
        self.assertTemplateUsed(response, "layouts/dashboard.html")

    def test_other_user_cannot_edit_or_delete_playlist(self):
        self.client.force_login(self.other_user)

        edit_response = self.client.get(
            reverse("music:musicplaylist_update", kwargs={"pk": self.playlist.pk})
        )
        delete_response = self.client.post(
            reverse("music:musicplaylist_delete", kwargs={"pk": self.playlist.pk})
        )

        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertTrue(MusicPlaylist.objects.filter(pk=self.playlist.pk).exists())

    @patch("music.services.fetch_music_metadata")
    def test_pasting_supported_playlist_link_fetches_metadata(self, fetch_metadata):
        fetch_metadata.return_value = MusicMetadata(
            title="Tempo session",
            artist="Athlete DJ",
            description="Fast tracks",
            cover_art_url="https://cdn.example/cover.jpg",
        )
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("music:music_playlist_create"),
            {
                "name": "",
                "description": "",
                "external_playlist_url": "https://open.spotify.com/playlist/spotify123",
                "category": "running",
                "bpm": "160",
                "genre": "Dance",
                "mood": "Energetic",
                "visibility": "public",
            },
        )

        playlist = MusicPlaylist.objects.get(owner=self.owner, name="Tempo session")
        self.assertRedirects(
            response,
            reverse("music:musicplaylist_detail", kwargs={"pk": playlist.pk}),
        )
        self.assertEqual(playlist.platform, "spotify")
        self.assertEqual(playlist.external_playlist_id, "spotify123")
        self.assertEqual(playlist.artist, "Athlete DJ")
        self.assertEqual(playlist.cover_art_url, "https://cdn.example/cover.jpg")
        fetch_metadata.assert_called_once_with(playlist.external_playlist_url)

    def test_public_playlist_can_be_followed_and_copied_privately(self):
        source = MusicPlaylist.objects.create(
            owner=self.owner,
            name="Public run mix",
            visibility="public",
            external_playlist_url="https://open.spotify.com/playlist/spotify123",
            platform="spotify",
            external_playlist_id="spotify123",
        )
        MusicTrackLink.objects.create(
            playlist=source,
            title="Warm-up",
            artist="Athlete DJ",
            external_url="https://open.spotify.com/track/track123",
        )
        self.client.force_login(self.other_user)

        detail_response = self.client.get(
            reverse("music:musicplaylist_detail", kwargs={"pk": source.pk})
        )
        follow_response = self.client.post(
            reverse("music:music_playlist_follow", kwargs={"pk": source.pk})
        )
        copy_response = self.client.post(
            reverse("music:music_playlist_copy", kwargs={"pk": source.pk})
        )

        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, "https://open.spotify.com/embed/playlist/spotify123")
        self.assertRedirects(
            follow_response,
            reverse("music:musicplaylist_detail", kwargs={"pk": source.pk}),
        )
        self.assertTrue(source.followers.filter(pk=self.other_user.pk).exists())
        copied = MusicPlaylist.objects.get(owner=self.other_user, copied_from=source)
        self.assertEqual(copied.visibility, MusicPlaylist.Visibility.PRIVATE)
        self.assertEqual(copied.tracks.count(), 1)
        self.assertRedirects(
            copy_response,
            reverse("music:musicplaylist_detail", kwargs={"pk": copied.pk}),
        )

    def test_private_playlist_is_not_visible_to_other_users(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("music:musicplaylist_detail", kwargs={"pk": self.playlist.pk})
        )

        self.assertEqual(response.status_code, 404)

    def test_owner_can_add_a_connected_collaborator_who_can_add_tracks(self):
        Connection.objects.create(user=self.owner, partner=self.other_user)
        self.client.force_login(self.owner)
        update_response = self.client.post(
            reverse("music:musicplaylist_update", kwargs={"pk": self.playlist.pk}),
            {
                "name": self.playlist.name,
                "description": self.playlist.description,
                "external_playlist_url": "",
                "category": "running",
                "visibility": "private",
                "collaborators": [str(self.other_user.pk)],
            },
        )
        self.assertRedirects(
            update_response,
            reverse("music:musicplaylist_detail", kwargs={"pk": self.playlist.pk}),
        )
        self.assertTrue(self.playlist.collaborators.filter(pk=self.other_user.pk).exists())

        self.client.force_login(self.other_user)
        detail_response = self.client.get(
            reverse("music:musicplaylist_detail", kwargs={"pk": self.playlist.pk})
        )
        add_track_response = self.client.post(
            reverse("music:music_playlist_add_track", kwargs={"pk": self.playlist.pk}),
            {"title": "Shared track", "artist": "Athlete DJ", "position": "0"},
        )

        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, "collaborative playlist")
        self.assertRedirects(
            add_track_response,
            reverse("music:musicplaylist_detail", kwargs={"pk": self.playlist.pk}),
        )
        self.assertTrue(self.playlist.tracks.filter(title="Shared track").exists())

    def test_discovery_filters_public_playlists_and_excludes_private_playlists(self):
        public_playlist = MusicPlaylist.objects.create(
            owner=self.owner,
            name="Fast dance run",
            visibility=MusicPlaylist.Visibility.PUBLIC,
            category=MusicPlaylist.Category.RUNNING,
            bpm=170,
            genre="Dance",
            mood="Energetic",
            artist="Local Athlete",
        )
        MusicPlaylist.objects.create(
            owner=self.owner,
            name="Private dance run",
            visibility=MusicPlaylist.Visibility.PRIVATE,
            category=MusicPlaylist.Category.RUNNING,
            bpm=170,
            genre="Dance",
            mood="Energetic",
        )
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("music:musicplaylist_discover"),
            {"category": "running", "genre": "dance", "mood": "energetic", "bpm_min": "160"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, public_playlist.name)
        self.assertNotContains(response, "Private dance run")

    def test_moderator_can_create_weekly_community_challenge(self):
        community = Community.objects.create(
            name="Run Club",
            community_type=Community.CommunityType.SPORT,
            owner=self.owner,
        )
        CommunityMembership.objects.create(
            community=community,
            user=self.owner,
            role=CommunityMembership.Role.ADMIN,
            status=CommunityMembership.Status.ACTIVE,
        )
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("music:music_challenge_create"),
            {
                "title": "Weekly run anthem",
                "description": "Share a track for this week's training.",
                "community": str(community.pk),
                "cadence": "weekly",
                "starts_on": "2026-11-23",
                "ends_on": "2026-11-29",
                "target_count": "1",
                "visibility": "public",
            },
        )

        challenge = MusicChallenge.objects.get(title="Weekly run anthem")
        self.assertEqual(challenge.community, community)
        self.assertEqual(challenge.cadence, MusicChallenge.Cadence.WEEKLY)
        self.assertEqual(challenge.status, MusicChallenge.Status.ACTIVE)
        self.assertRedirects(
            response,
            reverse("music:musicchallenge_detail", kwargs={"slug": challenge.slug}),
        )

    def test_community_challenge_is_visible_only_to_members(self):
        community = Community.objects.create(
            name="Private Run Club",
            community_type=Community.CommunityType.SPORT,
            owner=self.owner,
            visibility=Community.Visibility.PRIVATE,
        )
        challenge = MusicChallenge.objects.create(
            owner=self.owner,
            community=community,
            title="Members only",
            visibility=MusicChallenge.Visibility.PUBLIC,
        )
        detail_url = reverse("music:musicchallenge_detail", kwargs={"slug": challenge.slug})
        self.client.force_login(self.other_user)

        self.assertEqual(self.client.get(detail_url).status_code, 404)

        CommunityMembership.objects.create(
            community=community,
            user=self.other_user,
            role=CommunityMembership.Role.MEMBER,
            status=CommunityMembership.Status.ACTIVE,
        )
        self.assertEqual(self.client.get(detail_url).status_code, 200)
