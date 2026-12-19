from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import users_service as operations
from service.models.api import (
    MeData,
    ModifyMyData,
    ModifyUserData,
    NewUserData,
    UserData,
)
from service.models.database import AsyncSession, User, get_session
from service.models.domain import NewUser, PasswordChange, ProfileChanges
from service.util.auth import manager

router = APIRouter()


@router.post("/")
async def register(
    data: NewUserData,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(manager),
) -> JSONResponse:
    await operations.register(
        data=NewUser.model_validate(data), session=session, user=user
    )
    return JSONResponse({"message": "User created successfully"})


@router.get("/")
async def get_users(
    session: AsyncSession = Depends(get_session), user: User = Depends(manager)
) -> JSONResponse:
    rows = await operations.get_users(session=session, user=user)
    return JSONResponse(
        {"data": {"users": [UserData.model_validate(row).model_dump() for row in rows]}}
    )


@router.delete("/{user_id:int}/")
async def delete_user(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(manager),
    user_id: int | None = None,
) -> JSONResponse:
    await operations.delete_user(session=session, user=user, user_id=user_id)
    return JSONResponse({"message": f"User {user_id} deleted successfully"})


@router.patch("/{user_id:int}/")
async def modify_user_by_id(
    data: ModifyUserData,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(manager),
    user_id: int | None = None,
) -> JSONResponse:
    await operations.modify_user_by_id(
        data=PasswordChange.model_validate(data),
        session=session,
        user=user,
        user_id=user_id,
    )
    return JSONResponse({"message": f"User {user_id} password updated successfully"})


@router.patch("/me/")
async def modify_user(
    data: ModifyMyData,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(manager),
) -> JSONResponse:
    await operations.modify_user(
        data=ProfileChanges.model_validate(data), session=session, user=user
    )
    return JSONResponse({"message": f"User {user.id} updated successfully"})


@router.get("/me/")
def get_user(user: User = Depends(manager)) -> JSONResponse:
    return JSONResponse(
        MeData.model_validate(operations.get_user(user=user)).model_dump()
    )
