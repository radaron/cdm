from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import status_service as operations
from service.models.api import InstructionsData
from service.models.database import (
    AsyncSession,
    User,
    get_session,
)
from service.util.auth import manager

router = APIRouter()


@router.get("/{device_id}/")
async def get_status(
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
    device_id: int | None = None,
) -> JSONResponse:
    return JSONResponse(
        await operations.get_status(user=user, session=session, device_id=device_id)
    )


@router.post("/{device_id}/instructions/")
async def post_instructions(
    body: InstructionsData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
    device_id: int | None = None,
) -> JSONResponse:
    return JSONResponse(
        await operations.post_instructions(
            body=body, user=user, session=session, device_id=device_id
        )
    )
