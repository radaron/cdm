from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import devices_service as operations
from service.models.api import EditDeviceData, NewDeviceData
from service.models.database import (
    AsyncSession,
    User,
    get_session,
)
from service.util.auth import manager

router = APIRouter()


@router.get("/")
async def get_devices(
    user: User = Depends(manager), session: AsyncSession = Depends(get_session)
) -> JSONResponse:
    return JSONResponse(await operations.get_devices(user=user, session=session))


@router.post("/")
async def add_device(
    data: NewDeviceData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    return JSONResponse(
        await operations.add_device(data=data, user=user, session=session)
    )


@router.put("/{device_id}/")
async def modify_device(
    data: EditDeviceData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
    device_id: int | None = None,
) -> JSONResponse:
    return JSONResponse(
        await operations.modify_device(
            data=data, user=user, session=session, device_id=device_id
        )
    )


@router.delete("/{device_id}/")
async def delete_device(
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
    device_id: int | None = None,
) -> JSONResponse:
    return JSONResponse(
        await operations.delete_device(user=user, session=session, device_id=device_id)
    )
