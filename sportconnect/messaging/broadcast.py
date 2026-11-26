"""Shared helpers for realtime message broadcasting."""


def conversation_group_name(public_id):
    return f"conversation_{public_id}"


def _attachment_payload(attachment):
    media = attachment.media
    url = ""
    try:
        url = media.file.url if media and media.file else ""
    except Exception:
        url = ""
    return {
        "id": attachment.pk,
        "url": url,
        "mime_type": getattr(media, "mime_type", "") or "",
        "filename": getattr(media, "original_filename", "")
        or getattr(media, "name", ""),
    }


def message_payload(message):
    reactions = [
        {
            "emoji": r.emoji,
            "user_id": r.user_id,
            "username": r.user.username if r.user_id else None,
        }
        for r in message.reactions.select_related("user").all()
    ]
    attachments = [
        _attachment_payload(a)
        for a in message.attachments.select_related("media").all()
    ]
    return {
        "id": str(message.public_id),
        "body": message.body,
        "kind": message.kind,
        "sender_id": message.sender_id,
        "sender_username": (
            message.sender.username if message.sender_id else None
        ),
        "created_at": (
            message.created_at.isoformat() if message.created_at else None
        ),
        "edited_at": (
            message.edited_at.isoformat() if message.edited_at else None
        ),
        "expires_at": (
            message.expires_at.isoformat() if message.expires_at else None
        ),
        "reactions": reactions,
        "attachments": attachments,
    }
