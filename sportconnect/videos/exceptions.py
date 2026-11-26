"""Video/livestream-specific exceptions."""


class LivestreamStateError(Exception):
    """Raised when a livestream status transition is not allowed."""

    def __init__(self, message="Invalid livestream state transition."):
        super().__init__(message)
        self.message = message
