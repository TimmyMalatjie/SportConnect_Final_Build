from django.utils import timezone

from .links import MusicMetadataError, fetch_music_metadata
from .models import MusicAccountLink, MusicChallenge, MusicChallengeEntry, MusicPlaylist, MusicTrackLink


def link_music_account(user, platform, external_account_id, display_name=""):
    obj, _ = MusicAccountLink.objects.update_or_create(
        user=user,
        platform=platform,
        defaults={
            "external_account_id": external_account_id,
            "display_name": display_name,
            "is_active": True,
            "linked_at": timezone.now(),
        },
    )
    return obj


def unlink_music_account(user, link_id):
    MusicAccountLink.objects.filter(user=user, pk=link_id).update(is_active=False)


def create_music_playlist(owner, **kwargs):
    return MusicPlaylist.objects.create(owner=owner, **kwargs)


def enrich_music_playlist(playlist):
    if not playlist.external_playlist_url:
        return False
    metadata = fetch_music_metadata(playlist.external_playlist_url)
    if not any((metadata.title, metadata.artist, metadata.description, metadata.cover_art_url)):
        raise MusicMetadataError("The music service did not return playlist metadata.")
    if metadata.title and playlist.name == "Imported playlist":
        playlist.name = metadata.title
    if metadata.artist and not playlist.artist:
        playlist.artist = metadata.artist
    if metadata.description and not playlist.description:
        playlist.description = metadata.description
    if metadata.cover_art_url and not playlist.cover_art_url:
        playlist.cover_art_url = metadata.cover_art_url
    playlist.save(
        update_fields=[
            "name",
            "artist",
            "description",
            "cover_art_url",
            "updated_at",
        ]
    )
    return True


def add_track_to_playlist(playlist, **kwargs):
    return MusicTrackLink.objects.create(playlist=playlist, **kwargs)


def copy_music_playlist(owner, source):
    playlist = MusicPlaylist.objects.create(
        owner=owner,
        name=f"{source.name} (copy)"[:150],
        description=source.description,
        platform=source.platform,
        external_playlist_id=source.external_playlist_id,
        external_playlist_url=source.external_playlist_url,
        artist=source.artist,
        cover_art_url=source.cover_art_url,
        category=source.category,
        bpm=source.bpm,
        genre=source.genre,
        mood=source.mood,
        visibility=MusicPlaylist.Visibility.PRIVATE,
        copied_from=source,
    )
    MusicTrackLink.objects.bulk_create(
        [
            MusicTrackLink(
                playlist=playlist,
                title=track.title,
                artist=track.artist,
                external_track_id=track.external_track_id,
                external_url=track.external_url,
                position=track.position,
                duration_seconds=track.duration_seconds,
            )
            for track in source.tracks.all()
        ]
    )
    return playlist


def toggle_music_playlist_follow(user, playlist):
    if playlist.owner_id == user.pk:
        return False
    if playlist.followers.filter(pk=user.pk).exists():
        playlist.followers.remove(user)
        return False
    playlist.followers.add(user)
    return True


def join_music_challenge(user, challenge, track=None, submitted_url=""):
    entry, _ = MusicChallengeEntry.objects.update_or_create(
        challenge=challenge,
        user=user,
        defaults={"track": track, "submitted_url": submitted_url or "", "submitted_on": timezone.localdate()},
    )
    return entry
