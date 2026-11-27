"""Video/livestream-specific exceptions."""


class LivestreamStateError(Exception):
    """Raised when a livestream status transition is not allowed."""

    def __init__(self, message="Invalid livestream state transition."):
        super().__init__(message)
        self.message = message


class StreamChatRateLimitError(Exception):
    """Raised when a user exceeds the stream chat rate limit."""

    def __init__(self, message="You're sending messages too quickly.", retry_after=60):
        super().__init__(message)
        self.message = message
        self.retry_after = retry_after
