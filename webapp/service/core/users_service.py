from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from service.core.errors import (
    ForbiddenError,
    NotFoundError,
    ServiceError,
)
from service.models.database import AsyncSession, Device, User, user_device_association
from service.models.domain import (
    NewUser,
    PasswordChange,
    ProfileChanges,
    UserProfile,
    UserSummary,
)
from service.util.auth import Hasher
from service.util.configuration import settings
from service.util.logger import logger


async def register(data: NewUser, session: AsyncSession, user: User) -> None:
    if not user.is_admin:
        raise ForbiddenError("Forbidden")
    try:
        new_user = User(
            email=data.email,
            password=Hasher.get_password_hash(data.password),
            is_admin=data.is_admin,
            name=data.name,
        )
        session.add(new_user)
        await session.commit()
    except Exception as e:
        logger.error(e)
        raise ServiceError("User creation failed")
    return


async def get_users(session: AsyncSession, user: User) -> list[UserSummary]:
    if not user.is_admin:
        raise ForbiddenError("Forbidden")
    rows = (await session.execute(select(User))).scalars().all()
    return [UserSummary.model_validate(row) for row in rows]


async def delete_user(
    session: AsyncSession, user: User, user_id: int | None = None
) -> None:
    if not user.is_admin:
        raise ForbiddenError("Forbidden")
    if user_id == user.id:
        raise ServiceError("Cannot delete yourself")
    result = await session.execute(select(User).where(User.id == user_id))
    user_object = result.scalars().first()
    if user_object is None:
        raise NotFoundError("User not found")
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user_object.id)
        .options(selectinload(Device.users))
    )
    devices = result.scalars().all()
    for device in devices:
        if len(device.users) == 1:
            await session.delete(device)
    await session.delete(user_object)
    await session.commit()
    return


async def modify_user_by_id(
    data: PasswordChange, session: AsyncSession, user: User, user_id: int | None = None
) -> None:
    if not user.is_admin:
        raise ForbiddenError("Forbidden")
    result = await session.execute(select(User).where(User.id == user_id))
    user_object = result.scalars().first()
    if user_object is None:
        raise NotFoundError("User not found")
    if len(data.password) == 0:
        raise ServiceError("Password cannot be empty")
    user_object.password = Hasher.get_password_hash(data.password)
    await session.commit()
    return


async def modify_user(data: ProfileChanges, session: AsyncSession, user: User) -> None:
    result = await session.execute(select(User).where(User.id == user.id))
    user_object = result.scalars().first()
    if user_object is None:
        raise ForbiddenError("Forbidden")
    if isinstance(data.ncore_user, str) and isinstance(data.ncore_pass, str):
        cipher_suite = Fernet(settings.secret_key)
        user_object.ncore_user = data.ncore_user
        user_object.ncore_pass = (
            cipher_suite.encrypt(data.ncore_pass.encode("utf-8"))
            if data.ncore_pass
            else ""
        )
    if isinstance(data.password, str) and len(data.password) > 0:
        user_object.password = Hasher.get_password_hash(data.password)
    if data.name is not None:
        user_object.name = data.name
    await session.commit()
    return


def get_user(user: User) -> UserProfile:
    return UserProfile(
        email=user.email,
        name=user.name,
        is_admin=user.is_admin,
        ncore_user=user.ncore_user,
        is_ncore_credential_set=bool(user.ncore_user and user.ncore_pass),
    )
