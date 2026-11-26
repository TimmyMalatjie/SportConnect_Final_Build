"""
Core permissions module.

Base role-based access control mixins and permission functions for shared access patterns.
"""

from functools import wraps

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseForbidden


CAPABILITY_ROLES = {
    "payments.manage": {"platform_admin"},
    "moderation.review": {"moderator", "platform_admin"},
    "health.records": {"platform_admin"},
    "privacy.admin": {"platform_admin"},
}

STAFF_CAPABILITIES = {
    "payments.manage",
    "moderation.review",
    "privacy.admin",
}


def has_capability(user, capability):
    """Return True when ``user`` holds ``capability``.

    Capabilities are role-based via ``User.has_role``; ``is_staff`` is kept as a
    compatibility grant for platform operations, but not for health records.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    roles = CAPABILITY_ROLES.get(capability)
    if roles is None:
        return False
    if user.has_role(*roles):
        return True
    return user.is_staff and capability in STAFF_CAPABILITIES


def capability_required(capability):
    """View decorator that requires ``has_capability`` for ``capability``."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not has_capability(request.user, capability):
                raise PermissionDenied("You do not have permission to perform this action")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def _owner_field_user_id(obj, field):
    """Resolve ``field`` on ``obj`` to a user id.

    ``field`` is a direct FK name (``"owner"`` → ``obj.owner_id``) or a
    ``__``-separated path ending at the user (``"profile__user"`` →
    ``obj.profile.user_id``, ``"post__author"`` → ``obj.post.author_id``).
    """
    if "__" not in field:
        return getattr(obj, f"{field}_id", None)
    target = obj
    for part in field.split("__"):
        target = getattr(target, part, None)
        if target is None:
            return None
    return getattr(target, "pk", target)


def is_staff_or_owner(user, obj, *fields):
    """True when ``user`` is staff or matches one of ``obj``'s role fields.

    ``fields`` are attribute names on ``obj`` that hold a user FK
    (e.g. "owner", "organizer", "coach", "poster", "manager"). Dotted
    ``__`` paths are supported for indirect ownership, e.g.
    ``"profile__user"`` matches when ``obj.profile.user`` is ``user``.
    """
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    for field in fields:
        if _owner_field_user_id(obj, field) == user.pk:
            return True
    return False


def can_view_object(user: object, obj: object, visibility_attr: str = "visibility") -> bool:
    """
    Check if user can view an object based on visibility settings.
    
    Args:
        user: The user attempting to view the object
        obj: The object being viewed
        visibility_attr: The attribute name for visibility field (default: 'visibility')
    
    Returns:
        True if user can view the object, False otherwise
    """
    # Superusers can always view
    if user and user.is_staff:
        return True
    
    # Check if object has visibility attribute
    if not hasattr(obj, visibility_attr):
        return True
    
    visibility = getattr(obj, visibility_attr)
    
    # Public content is always visible
    if visibility == "public":
        return True
    
    # Anonymous users cannot view private content
    if not user or not user.is_authenticated:
        return False
    
    # Owner can always view their own content
    if hasattr(obj, "owner") and obj.owner == user:
        return True
    
    if hasattr(obj, "author") and obj.author == user:
        return True
    
    # Connections-only content
    if visibility == "connections":
        if hasattr(obj, "owner"):
            return user.connections.filter(pk=obj.owner.pk).exists()
        return False
    
    # Circle-only content
    if visibility == "circle":
        if hasattr(obj, "owner"):
            return user.training_circles.filter(
                members=obj.owner
            ).exists()
        return False
    
    # Private content - only owner
    if visibility == "private":
        return False
    
    return False


def can_edit_object(user: object, obj: object) -> bool:
    """
    Check if user can edit an object (must be owner or staff).
    
    Args:
        user: The user attempting to edit the object
        obj: The object being edited
    
    Returns:
        True if user can edit the object, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Staff can edit anything
    if user.is_staff:
        return True
    
    # Owner can edit
    if hasattr(obj, "owner") and obj.owner == user:
        return True
    
    if hasattr(obj, "author") and obj.author == user:
        return True
    
    return False


def can_delete_object(user: object, obj: object) -> bool:
    """
    Check if user can delete an object (must be owner or staff).
    
    Args:
        user: The user attempting to delete the object
        obj: The object being deleted
    
    Returns:
        True if user can delete the object, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Staff can delete anything
    if user.is_staff:
        return True
    
    # Only owner can delete
    if hasattr(obj, "owner") and obj.owner == user:
        return True
    
    if hasattr(obj, "author") and obj.author == user:
        return True
    
    return False


class AuthenticatedRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only authenticated users can access the view."""
    
    def test_func(self) -> bool:
        return self.request.user.is_authenticated
    
    def handle_no_permission(self):
        raise PermissionDenied("Login required")


class OwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the object owner can access the view."""
    
    def test_func(self) -> bool:
        obj = self.get_object()
        
        # Check for owner attribute
        if hasattr(obj, "owner"):
            return self.request.user == obj.owner
        
        # Check for author attribute
        if hasattr(obj, "author"):
            return self.request.user == obj.author
        
        return False
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this resource")


class StaffOrOwnerMixin(UserPassesTestMixin):
    """Allow staff or the holder of ``owner_fields`` on the fetched object.

    ``owner_fields`` accepts the same specs as ``is_staff_or_owner`` —
    direct FK names or ``__`` paths (``("profile__user",)``). Override
    ``permission_denied_message`` to customize the 403 text.
    """

    owner_fields = ("owner",)
    permission_denied_message = "You do not have permission to access this resource"

    def test_func(self) -> bool:
        return is_staff_or_owner(
            self.request.user, self.get_object(), *self.owner_fields
        )

    def handle_no_permission(self):
        raise PermissionDenied(self.permission_denied_message)


class StaffRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only staff users can access the view."""
    
    def test_func(self) -> bool:
        return self.request.user.is_staff
    
    def handle_no_permission(self):
        raise PermissionDenied("Staff access required")


class CapabilityRequiredMixin(UserPassesTestMixin):
    """Mixin that gates a view on ``has_capability``."""

    capability = None

    def test_func(self) -> bool:
        return has_capability(self.request.user, self.capability)

    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this resource")


class SuperuserRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only superusers can access the view."""
    
    def test_func(self) -> bool:
        return self.request.user.is_superuser
    
    def handle_no_permission(self):
        raise PermissionDenied("Superuser access required")
