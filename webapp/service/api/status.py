from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import status_service as operations
from service.models.api import InstructionsData, TorrentStatusData
from service.models.database import AsyncSession, User, get_session
from service.models.domain import Instructions
from service.util.auth import manager

router = APIRouter()


@router.get("/{device_id}/")
async def get_status(
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
    device_id: int | None = None,
) -> JSONResponse:
    rows = await operations.get_status(user=user, session=session, device_id=device_id)
    return JSONResponse(
        {
            "data": {
                "torrents": [
                    TorrentStatusData.model_validate(row).model_dump() for row in rows
                ]
            }
        }
    )


@router.post("/{device_id}/instructions/")
async def post_instructions(
    body: InstructionsData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
    device_id: int | None = None,
) -> JSONResponse:
    await operations.post_instructions(
        body=Instructions.model_validate(body),
        user=user,
        session=session,
        device_id=device_id,
    )
    return JSONResponse({"message": "Instructions updated successfully"})
