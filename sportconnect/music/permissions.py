"""Music permissions module."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin
from music.models import MusicPlaylist


def can_manage_music_playlist(user: object, playlist: MusicPlaylist) -> bool:
    """Check if user can manage playlist."""
    if not user or not user.is_authenticated:
        return False
    return playlist.owner_id == user.pk or playlist.collaborators.filter(pk=user.pk).exists()


class PlaylistOwnerRequiredMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        playlist = self.get_object()
        user = self.request.user
        return playlist.owner_id == user.pk or playlist.collaborators.filter(pk=user.pk).exists()

    def handle_no_permission(self):
        raise PermissionDenied("You do not own this playlist")
