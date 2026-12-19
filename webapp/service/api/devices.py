from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import devices_service as operations
from service.models.api import DeviceData, EditDeviceData, NewDeviceData
from service.models.database import AsyncSession, User, get_session
from service.models.domain import DeviceChanges, NewDevice
from service.util.auth import manager

router = APIRouter()


@router.get("/")
async def get_devices(
    user: User = Depends(manager), session: AsyncSession = Depends(get_session)
) -> JSONResponse:
    rows = await operations.get_devices(user=user, session=session)
    return JSONResponse(
        {
            "data": {
                "devices": [DeviceData.model_validate(row).model_dump() for row in rows]
            }
        }
    )


@router.post("/")
async def add_device(
    data: NewDeviceData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    await operations.add_device(
        data=NewDevice.model_validate(data), user=user, session=session
    )
    return JSONResponse({"message": "Device added successfully"})


@router.put("/{device_id}/")
async def modify_device(
    data: EditDeviceData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
    device_id: int | None = None,
) -> JSONResponse:
    await operations.modify_device(
        data=DeviceChanges.model_validate(data),
        user=user,
        session=session,
        device_id=device_id,
    )
    return JSONResponse({"message": "Device modified successfully"})


@router.delete("/{device_id}/")
async def delete_device(
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
    device_id: int | None = None,
) -> JSONResponse:
    await operations.delete_device(user=user, session=session, device_id=device_id)
    return JSONResponse(
        {"message": f"Device device_id={device_id!r} deleted successfully"}
    )
