"""Messaging permissions module - access control for messaging."""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from messaging.models import Conversation, Message, MessageAttachment, MessageRequest


def _is_active_participant(user, conversation):
    return conversation.participants.filter(
        user=user, left_at__isnull=True
    ).exists()


def can_view_conversation(user: object, conversation: Conversation) -> bool:
    """Check if user can view a conversation."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return _is_active_participant(user, conversation)


def can_send_message(user: object, conversation: Conversation) -> bool:
    """Check if user can send a message in conversation."""
    return can_view_conversation(user, conversation)


def can_edit_message(user: object, message: Message) -> bool:
    """Check if user can edit a message."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return message.sender_id == user.pk


def can_delete_message(user: object, message: Message) -> bool:
    """Check if user can delete a message."""
    return can_edit_message(user, message)


class ConversationParticipantRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user is conversation participant."""
    def test_func(self) -> bool:
        conversation = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return conversation.participants.filter(
            user=user, left_at__isnull=True
        ).exists()
    def handle_no_permission(self):
        raise PermissionDenied("You are not a participant in this conversation")


class MessageSenderRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure user is message sender."""
    def test_func(self) -> bool:
        message = self.get_object()
        user = self.request.user
        if user.is_staff:
            return True
        return message.sender_id == user.pk
    def handle_no_permission(self):
        raise PermissionDenied("You did not send this message")
