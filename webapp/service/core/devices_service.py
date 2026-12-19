from datetime import datetime, timedelta, timezone
from secrets import token_hex

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from service.core.errors import (
    ConflictError,
    NotFoundError,
    ServiceError,
)
from service.models.database import AsyncSession, Device, User, user_device_association
from service.models.domain import DeviceChanges, DeviceInfo, NewDevice

ACTIVE_THRESHOLD = timedelta(minutes=1)


async def get_devices(user: User, session: AsyncSession) -> list[DeviceInfo]:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id)
        .options(selectinload(Device.users))
    )
    devices = result.scalars().all()
    return [dump_device(device) for device in devices]


async def add_device(data: NewDevice, user: User, session: AsyncSession) -> None:
    new_device = Device(name=data.name, token=token_hex(16))
    new_device.users.append(user)
    session.add(new_device)
    try:
        await session.commit()
    except IntegrityError as e:
        await session.rollback()
        if "Duplicate entry" in str(e.orig):
            raise ConflictError("Device name already exists")
        raise
    return


async def modify_device(
    data: DeviceChanges, user: User, session: AsyncSession, device_id: int | None = None
) -> None:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id, Device.id == device_id)
        .options(selectinload(Device.users))
    )
    device = result.scalars().first()
    if device is None:
        raise NotFoundError("Device not found")
    device.settings = data.settings
    result = await session.execute(select(User).where(User.email.in_(data.user_emails)))
    users = result.scalars().all()
    if len(users) == 0:
        raise ServiceError("At least 1 valid user should be added.")
    device.users = users
    await session.commit()
    return


async def delete_device(
    user: User, session: AsyncSession, device_id: int | None = None
) -> None:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id, Device.id == device_id)
    )
    device = result.scalars().first()
    if device is None:
        raise NotFoundError("Device not found")
    await session.delete(device)
    await session.commit()
    return


def dump_device(device: Device) -> DeviceInfo:
    updated_utc = device.updated.replace(tzinfo=timezone.utc)
    return DeviceInfo(
        id=device.id,
        name=device.name,
        active=updated_utc > datetime.now(tz=timezone.utc) - ACTIVE_THRESHOLD,
        updated=updated_utc.timestamp(),
        token=device.token,
        settings=device.settings,
        user_emails=[user.email for user in device.users],
    )
