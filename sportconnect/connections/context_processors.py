from .models import ConnectionRequest


def pending_connection_requests(request):
    if not request.user.is_authenticated:
        return {"pending_connection_request_count": 0}
    return {
        "pending_connection_request_count": ConnectionRequest.objects.filter(
            recipient=request.user, status=ConnectionRequest.Status.PENDING
        ).count()
    }
