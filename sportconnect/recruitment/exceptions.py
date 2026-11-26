"""Recruitment-specific exceptions."""


class RecruitmentStateError(Exception):
    """Raised when a recruitment application transition is not allowed."""

    def __init__(self, message="Invalid recruitment application transition."):
        super().__init__(message)
        self.message = message
