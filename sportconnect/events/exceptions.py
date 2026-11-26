class CarpoolFullError(Exception):
    """Raised when a carpool offer has no seats left."""


class EventStateError(Exception):
    """Raised when an event status transition is not allowed."""


class RegistrationStateError(Exception):
    """Raised when a registration status transition is not allowed."""
