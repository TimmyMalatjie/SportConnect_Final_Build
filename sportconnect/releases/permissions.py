def can_manage_releasenotes(user):
    return bool(user and user.is_authenticated and user.is_staff)


def can_view_releasenote(user, note):
    from .services import list_releasenotes_for

    if user and user.is_authenticated and user.is_staff:
        return True
    return list_releasenotes_for(user).filter(pk=note.pk).exists()
