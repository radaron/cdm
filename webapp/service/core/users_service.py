from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from service.core.errors import service_result
from service.models.api import (
    MeData,
    ModifyMyData,
    ModifyUserData,
    NewUserData,
    UserData,
)
from service.models.database import (
    AsyncSession,
    Device,
    User,
    user_device_association,
)
from service.util.auth import Hasher
from service.util.configuration import settings
from service.util.logger import logger


async def register(data: NewUserData, session: AsyncSession, user: User) -> dict:
    if not user.is_admin:
        return service_result({"message": "Forbidden"}, status_code=403)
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
        return service_result({"message": "User creation failed"}, status_code=400)
    return service_result({"message": "User created successfully"})


async def get_users(session: AsyncSession, user: User) -> dict:
    if not user.is_admin:
        return service_result({"message": "Forbidden"}, status_code=403)
    user_objects = await session.execute(select(User))
    user_objects = user_objects.scalars().all()
    return service_result(
        {
            "data": {
                "users": [
                    UserData(id=u.id, email=u.email, name=u.name).model_dump()
                    for u in user_objects
                ]
            }
        }
    )


async def delete_user(
    session: AsyncSession, user: User, user_id: int | None = None
) -> dict:
    if not user.is_admin:
        return service_result({"message": "Forbidden"}, status_code=403)
    if user_id == user.id:
        return service_result({"message": "Cannot delete yourself"}, status_code=400)
    result = await session.execute(select(User).where(User.id == user_id))
    user_object = result.scalars().first()
    if user_object is None:
        return service_result({"message": "User not found"}, status_code=404)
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
    return service_result({"message": f"User {user_id} deleted successfully"})


async def modify_user_by_id(
    data: ModifyUserData, session: AsyncSession, user: User, user_id: int | None = None
) -> dict:
    if not user.is_admin:
        return service_result({"message": "Forbidden"}, status_code=403)
    result = await session.execute(select(User).where(User.id == user_id))
    user_object = result.scalars().first()
    if user_object is None:
        return service_result({"message": "User not found"}, status_code=404)
    if len(data.password) == 0:
        return service_result({"message": "Password cannot be empty"}, status_code=400)
    user_object.password = Hasher.get_password_hash(data.password)
    await session.commit()
    return service_result(
        {"message": f"User {user_id} password updated successfully"}, status_code=200
    )


async def modify_user(data: ModifyMyData, session: AsyncSession, user: User) -> dict:
    result = await session.execute(select(User).where(User.id == user.id))
    user_object = result.scalars().first()
    if user_object is None:
        return service_result({"message": "Forbidden"}, status_code=403)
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
    return service_result(
        {"message": f"User {user.id} updated successfully"}, status_code=200
    )


def get_user(user: User) -> dict:
    return service_result(
        MeData(
            email=user.email,
            is_admin=user.is_admin,
            name=user.name,
            ncore_user=user.ncore_user,
            is_ncore_credential_set=bool(user.ncore_user and user.ncore_pass),
        ).model_dump(),
        status_code=200,
    )
