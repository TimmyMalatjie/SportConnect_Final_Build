from .models import Conversation, Message


def search_messages(user, query, limit=50):
    """Search message bodies across conversations the user participates in.

    Note: once E2EE lands for direct conversations this selector will only
     match server-readable (group) content — ciphertext cannot be searched.
    """
    query = (query or "").strip()
    if not query:
        return Message.objects.none()
    conversation_ids = Conversation.objects.filter(
        participants__user=user, participants__left_at__isnull=True
    ).values_list("pk", flat=True)
    from core.search import text_search

    queryset = Message.objects.filter(
        conversation_id__in=conversation_ids,
        deleted_at__isnull=True,
    )
    return (
        text_search(queryset, query, "body")
        .select_related("conversation", "sender")
        [:limit]
    )
