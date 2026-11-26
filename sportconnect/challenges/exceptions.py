"""Challenge-specific exceptions."""


class ChallengeStateError(Exception):
    """Raised when a challenge lifecycle transition is not allowed."""

    def __init__(self, message="Invalid challenge state transition."):
        super().__init__(message)
        self.message = message


class ParticipationStateError(Exception):
    """Raised when a participation status transition is not allowed."""

    def __init__(self, message="Invalid participation state transition."):
        super().__init__(message)
        self.message = message
