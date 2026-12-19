from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import users_service as operations
from service.models.api import (
    ModifyMyData,
    ModifyUserData,
    NewUserData,
)
from service.models.database import (
    AsyncSession,
    User,
    get_session,
)
from service.util.auth import manager

router = APIRouter()


@router.post("/")
async def register(
    data: NewUserData,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(manager),
) -> JSONResponse:
    return JSONResponse(
        await operations.register(data=data, session=session, user=user)
    )


@router.get("/")
async def get_users(
    session: AsyncSession = Depends(get_session), user: User = Depends(manager)
) -> JSONResponse:
    return JSONResponse(await operations.get_users(session=session, user=user))


@router.delete("/{user_id:int}/")
async def delete_user(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(manager),
    user_id: int | None = None,
) -> JSONResponse:
    return JSONResponse(
        await operations.delete_user(session=session, user=user, user_id=user_id)
    )


@router.patch("/{user_id:int}/")
async def modify_user_by_id(
    data: ModifyUserData,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(manager),
    user_id: int | None = None,
) -> JSONResponse:
    return JSONResponse(
        await operations.modify_user_by_id(
            data=data, session=session, user=user, user_id=user_id
        )
    )


@router.patch("/me/")
async def modify_user(
    data: ModifyMyData,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(manager),
) -> JSONResponse:
    return JSONResponse(
        await operations.modify_user(data=data, session=session, user=user)
    )


@router.get("/me/")
def get_user(user: User = Depends(manager)) -> JSONResponse:
    return JSONResponse(operations.get_user(user=user))
