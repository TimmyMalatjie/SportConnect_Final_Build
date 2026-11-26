"""Job-board-specific exceptions."""


class JobStateError(Exception):
    """Raised when a job listing or application transition is not allowed."""

    def __init__(self, message="Invalid job state transition."):
        super().__init__(message)
        self.message = message
