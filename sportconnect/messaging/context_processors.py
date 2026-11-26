from .models import MessageRequest


def pending_message_requests(request):
    if not request.user.is_authenticated:
        return {"pending_message_request_count": 0}
    return {
        "pending_message_request_count": MessageRequest.objects.filter(
            recipient=request.user, status=MessageRequest.Status.PENDING
        ).count()
    }
