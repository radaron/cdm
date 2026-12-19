from datetime import datetime, timedelta, timezone
from secrets import token_hex

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from service.core.errors import service_result
from service.models.api import DeviceData, EditDeviceData, NewDeviceData
from service.models.database import (
    AsyncSession,
    Device,
    User,
    user_device_association,
)

ACTIVE_THRESHOLD = timedelta(minutes=1)


async def get_devices(user: User, session: AsyncSession) -> dict:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id)
        .options(selectinload(Device.users))
    )
    devices = result.scalars().all()
    return service_result({"data": {"devices": [dump_device(d) for d in devices]}})


async def add_device(data: NewDeviceData, user: User, session: AsyncSession) -> dict:
    new_device = Device(name=data.name, token=token_hex(16))
    new_device.users.append(user)
    session.add(new_device)
    try:
        await session.commit()
    except IntegrityError as e:
        await session.rollback()
        if "Duplicate entry" in str(e.orig):
            return service_result(
                {"message": "Device name already exists"}, status_code=409
            )
        raise
    return service_result({"message": "Device added successfully"})


async def modify_device(
    data: EditDeviceData,
    user: User,
    session: AsyncSession,
    device_id: int | None = None,
) -> dict:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id, Device.id == device_id)
        .options(selectinload(Device.users))
    )
    device = result.scalars().first()
    if device is None:
        return service_result({"message": "Device not found"}, status_code=404)
    device.settings = data.settings
    result = await session.execute(select(User).where(User.email.in_(data.user_emails)))
    users = result.scalars().all()
    if len(users) == 0:
        return service_result(
            {"message": "At least 1 valid user should be added."}, status_code=400
        )
    device.users = users
    await session.commit()
    return service_result({"message": "Device modified successfully"})


async def delete_device(
    user: User, session: AsyncSession, device_id: int | None = None
) -> dict:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id, Device.id == device_id)
    )
    device = result.scalars().first()
    if device is None:
        return service_result({"message": "Device not found"}, status_code=404)
    await session.delete(device)
    await session.commit()
    return service_result(
        {"message": f"Device device_id={device_id!r} deleted successfully"}
    )


def dump_device(device: Device) -> dict:
    updated_utc = device.updated.replace(tzinfo=timezone.utc)
    return DeviceData(
        id=device.id,
        name=device.name,
        active=updated_utc > datetime.now(tz=timezone.utc) - ACTIVE_THRESHOLD,
        updated=updated_utc.timestamp(),
        token=device.token,
        settings=device.settings,
        userEmails=[user.email for user in device.users],
    ).model_dump()
