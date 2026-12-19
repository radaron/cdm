"""Expected domain failures, independent of HTTP and MCP."""


class ServiceError(Exception):
    """An invalid operation with a message safe to display to the user."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ForbiddenError(ServiceError):
    """The user does not have permission to perform this operation."""


class NotFoundError(ServiceError):
    """The requested resource is absent or not accessible to the user."""


class ConflictError(ServiceError):
    """The requested operation conflicts with an existing resource."""
