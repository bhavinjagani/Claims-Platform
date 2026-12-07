"""Errors raised by services.

Services don't know about HTTP. They raise these, and app/main.py turns each one
into the right status code in one place, so routes never need try/except.
"""


class ServiceError(Exception):
    """Base class. `message` is safe to show to the user."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFound(ServiceError):
    """The requested record doesn't exist. Becomes 404."""


class RuleViolation(ServiceError):
    """The request breaks a business rule (e.g. final denial without a reason). Becomes 400."""


class Forbidden(ServiceError):
    """The user may not do this to this record. Becomes 403."""


class Conflict(ServiceError):
    """Someone else changed the record since the user loaded it. Becomes 409."""


class Unavailable(ServiceError):
    """Something outside the app (the AI model server) didn't answer. Becomes 503."""
