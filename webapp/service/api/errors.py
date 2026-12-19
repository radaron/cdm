"""Translate domain failures into the existing HTTP error responses."""

from fastapi import Request
from fastapi.responses import JSONResponse

from service.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ServiceError,
)

ERROR_STATUS_CODES = {ForbiddenError: 403, NotFoundError: 404, ConflictError: 409}


async def service_error_handler(request: Request, error: ServiceError) -> JSONResponse:
    return JSONResponse(
        {"message": error.message},
        status_code=ERROR_STATUS_CODES.get(type(error), 400),
    )
