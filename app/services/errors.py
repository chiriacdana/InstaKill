"""Errors raised by the application services; the API edge turns them into HTTP status codes."""


class NotFoundError(LookupError):
    """Something the request refers to does not exist (HTTP 404)."""


class ConflictError(ValueError):
    """The request clashes with the stored data, e.g. a taken username (HTTP 409)."""


class InvalidRequestError(ValueError):
    """The request breaks a validation rule (HTTP 422)."""
