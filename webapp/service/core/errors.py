"""Errors shared by HTTP and MCP adapters."""


class ServiceError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def service_result(content: dict, status_code: int = 200) -> dict:
    if status_code >= 400:
        raise ServiceError(content.get("message", "Operation failed"), status_code)
    return content
