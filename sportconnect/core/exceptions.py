"""
Platform-wide custom exceptions.
All names end in Error per Section 3 of the naming conventions.
"""


class SportConnectError(Exception):
    """Base exception for all SportConnect errors."""


# Booking
class BookingConflictError(SportConnectError):
    """Raised when a booking overlaps an existing confirmed booking."""


class BookingNotConfirmableError(SportConnectError):
    """Raised when a booking cannot be confirmed from its current status."""


# Payments
class PaymentFailedError(SportConnectError):
    """Raised when a payment gateway returns a failure."""


class RefundNotAllowedError(SportConnectError):
    """Raised when a refund is requested outside the allowed window."""


# Connections
class AlreadyFollowingError(SportConnectError):
    """Raised when a user tries to follow someone they already follow."""


class BlockedUserError(SportConnectError):
    """Raised when an action is attempted against a blocked user."""


class ConnectionRequestExistsError(SportConnectError):
    """Raised when a duplicate connection request is submitted."""


# Communities
class CommunityJoinError(SportConnectError):
    """Raised when a user cannot join a community (banned, invite-only, etc.)."""


class CommunityMembershipError(SportConnectError):
    """Raised for invalid membership state transitions."""


# Verification
class VerificationAlreadyApprovedError(SportConnectError):
    """Raised when a verification request is already approved."""


# Media
class MediaUploadError(SportConnectError):
    """Raised when a media upload fails validation or processing."""


class UnsupportedMediaTypeError(SportConnectError):
    """Raised when an uploaded file type is not supported."""


# Moderation
class ContentRemovedError(SportConnectError):
    """Raised when an action is attempted on removed content."""


class UserSuspendedError(SportConnectError):
    """Raised when a suspended user attempts a restricted action."""


# Wearables
class WearableSyncError(SportConnectError):
    """Raised when a wearable sync run fails."""


class WearableAuthError(SportConnectError):
    """Raised when wearable OAuth credentials are invalid or expired."""


# Coaching
class CoachingRelationshipExistsError(SportConnectError):
    """Raised when a duplicate coach–client relationship is created."""


# Jobs
class ApplicationAlreadySubmittedError(SportConnectError):
    """Raised when a user applies to the same listing twice."""


# Events
class EventRegistrationClosedError(SportConnectError):
    """Raised when registration is attempted on a non-published event."""


class EventCapacityExceededError(SportConnectError):
    """Raised when an event has no remaining capacity."""
