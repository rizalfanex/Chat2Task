"""Custom exceptions for Chat2Task."""


class Chat2TaskError(Exception):
    """Base exception for Chat2Task."""


class ParsingError(Chat2TaskError):
    """Raised when message parsing fails."""


class SchedulingError(Chat2TaskError):
    """Raised when scheduling a reminder fails."""
