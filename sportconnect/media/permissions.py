"""
Media permissions module.

Permission checks for MediaAsset, MediaRendition, and MediaProcessingJob models.
"""

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied

from accounts.models import User
from media.models import MediaAsset, MediaRendition, MediaProcessingJob


# MediaAsset permissions
def can_view_media_asset(user: object, asset: MediaAsset) -> bool:
    """
    Check if user can view a media asset (owner and staff can view).
    
    Args:
        user: The user attempting to view
        asset: The media asset
    
    Returns:
        True if user is owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Staff can always view
    if user.is_staff:
        return True
    
    # Owner can view their own assets
    return user == asset.owner


def can_edit_media_asset(user: object, asset: MediaAsset) -> bool:
    """
    Check if user can edit a media asset (owner and staff only).
    
    Args:
        user: The user attempting to edit
        asset: The media asset
    
    Returns:
        True if user is owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Staff can edit
    if user.is_staff:
        return True
    
    # Only owner can edit
    return user == asset.owner


def can_delete_media_asset(user: object, asset: MediaAsset) -> bool:
    """
    Check if user can delete a media asset (owner and staff only).
    
    Args:
        user: The user attempting to delete
        asset: The media asset
    
    Returns:
        True if user is owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Staff can delete
    if user.is_staff:
        return True
    
    # Only owner can delete
    return user == asset.owner


def can_upload_media(user: object) -> bool:
    """
    Check if user can upload media.
    
    Args:
        user: The user attempting to upload
    
    Returns:
        True if user is authenticated
    """
    if not user or not user.is_authenticated:
        return False
    return True


# MediaRendition permissions
def can_view_media_rendition(user: object, rendition: MediaRendition) -> bool:
    """
    Check if user can view a media rendition (same as asset permissions).
    
    Args:
        user: The user attempting to view
        rendition: The media rendition
    
    Returns:
        True if user can view the asset, False otherwise
    """
    return can_view_media_asset(user, rendition.asset)


def can_edit_media_rendition(user: object, rendition: MediaRendition) -> bool:
    """
    Check if user can edit a media rendition (owner and staff only).
    
    Args:
        user: The user attempting to edit
        rendition: The media rendition
    
    Returns:
        True if user is asset owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Staff can edit
    if user.is_staff:
        return True
    
    # Only asset owner can edit
    return user == rendition.asset.owner


def can_delete_media_rendition(user: object, rendition: MediaRendition) -> bool:
    """
    Check if user can delete a media rendition (owner and staff only).
    
    Args:
        user: The user attempting to delete
        rendition: The media rendition
    
    Returns:
        True if user is asset owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Staff can delete
    if user.is_staff:
        return True
    
    # Only asset owner can delete
    return user == rendition.asset.owner


# MediaProcessingJob permissions
def can_view_media_processing_job(user: object, job: MediaProcessingJob) -> bool:
    """
    Check if user can view a media processing job (owner and staff only).
    
    Args:
        user: The user attempting to view
        job: The processing job
    
    Returns:
        True if user is asset owner or staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    
    # Staff can always view
    if user.is_staff:
        return True
    
    # Owner can view jobs for their assets
    return user == job.asset.owner


def can_manage_media_processing(user: object) -> bool:
    """
    Check if user can manage media processing jobs (staff only).
    
    Args:
        user: The user attempting to manage
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


def can_delete_media_processing_job(user: object, job: MediaProcessingJob) -> bool:
    """
    Check if user can delete a media processing job (staff only).
    
    Args:
        user: The user attempting to delete
        job: The processing job
    
    Returns:
        True if user is staff, False otherwise
    """
    if not user or not user.is_authenticated:
        return False
    return user.is_staff


class MediaAssetOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the asset owner can access the view."""
    
    def test_func(self) -> bool:
        asset = self.get_object()
        return self.request.user == asset.owner or self.request.user.is_staff
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this media asset")


class MediaAssetUploadRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only authenticated users can upload media."""
    
    def test_func(self) -> bool:
        return self.request.user.is_authenticated
    
    def handle_no_permission(self):
        raise PermissionDenied("Login required to upload media")


class MediaProcessingJobStaffRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only staff can manage processing jobs."""
    
    def test_func(self) -> bool:
        return self.request.user.is_staff
    
    def handle_no_permission(self):
        raise PermissionDenied("Staff access required for media processing management")


class MediaRenditionOwnerRequiredMixin(UserPassesTestMixin):
    """Mixin to ensure only the asset owner can manage renditions."""
    
    def test_func(self) -> bool:
        rendition = self.get_object()
        return self.request.user == rendition.asset.owner or self.request.user.is_staff
    
    def handle_no_permission(self):
        raise PermissionDenied("You do not have permission to access this rendition")
