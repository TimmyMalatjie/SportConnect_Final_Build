class BookingConflictError(Exception):
    """Raised when a booking overlaps an existing pending/confirmed booking."""


class BookingStateError(Exception):
    """Raised when a booking transition is not allowed from its current status."""
