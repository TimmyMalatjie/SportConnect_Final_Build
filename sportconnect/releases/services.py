from django.utils import timezone

from .models import ReleaseNote, ReleaseNoteView

PROFESSIONAL_ROLES = {"coach", "physio", "nutritionist"}


def publish_releasenote(note, author=None):
    note.status = ReleaseNote.Status.PUBLISHED
    note.published_at = note.published_at or timezone.now()
    if author is not None:
        note.author = author
    note.save(
        update_fields=["status", "published_at", "author", "updated_at"]
    )
    return note


def unpublish_releasenote(note):
    note.status = ReleaseNote.Status.DRAFT
    note.published_at = None
    note.save(update_fields=["status", "published_at", "updated_at"])
    return note


def archive_releasenote(note):
    note.status = ReleaseNote.Status.ARCHIVED
    note.save(update_fields=["status", "updated_at"])
    return note


def list_releasenotes_for(user=None):
    """Published notes visible to the given user (audience-filtered)."""
    qs = ReleaseNote.objects.filter(status=ReleaseNote.Status.PUBLISHED)
    if user is None or not user.is_authenticated:
        return qs.filter(audience=ReleaseNote.Audience.EVERYONE)
    allowed = {ReleaseNote.Audience.EVERYONE}
    roles = getattr(user, "roles", set()) or set()
    if roles & {"athlete", "enthusiast"}:
        allowed.add(ReleaseNote.Audience.ATHLETES)
    if roles & PROFESSIONAL_ROLES:
        allowed.add(ReleaseNote.Audience.PROFESSIONALS)
    if user.is_staff or roles & {"platform_admin", "moderator"}:
        allowed.add(ReleaseNote.Audience.STAFF)
    return qs.filter(audience__in=allowed)


def record_release_view(user, note):
    ReleaseNoteView.objects.get_or_create(user=user, note=note)


def unread_release_count(user):
    """Published notes the user has not opened yet."""
    if not user or not user.is_authenticated:
        return 0
    seen = ReleaseNoteView.objects.filter(user=user).values_list(
        "note_id", flat=True
    )
    return list_releasenotes_for(user).exclude(pk__in=seen).count()
