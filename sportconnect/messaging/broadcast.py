"""Shared helpers for realtime message broadcasting."""


def conversation_group_name(public_id):
    return f"conversation_{public_id}"


def message_payload(message):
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
        "expires_at": (
            message.expires_at.isoformat() if message.expires_at else None
        ),
    }
