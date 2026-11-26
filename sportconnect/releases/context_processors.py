from .services import unread_release_count


def unread_releases(request):
    return {"unread_release_count": unread_release_count(request.user)}
