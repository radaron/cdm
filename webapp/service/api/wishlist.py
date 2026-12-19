from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import wishlist_service as operations
from service.models.api import (
    AddWishlistData,
)
from service.models.database import (
    AsyncSession,
    User,
    get_session,
)
from service.util.auth import manager

router = APIRouter()


@router.get("/types/")
async def get_wishlist_types() -> JSONResponse:
    return JSONResponse(await operations.get_wishlist_types())


@router.get("/")
async def get_wishlist(
    user: User = Depends(manager), session: AsyncSession = Depends(get_session)
) -> JSONResponse:
    return JSONResponse(await operations.get_wishlist(user=user, session=session))


@router.post("/")
async def add_wishlist_item(
    data: AddWishlistData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    return JSONResponse(
        await operations.add_wishlist_item(data=data, user=user, session=session)
    )


@router.post("/start/")
async def start_wishlist_scan(user: User = Depends(manager)) -> JSONResponse:
    return JSONResponse(await operations.start_wishlist_scan(user=user))


@router.delete("/{item_id}/")
async def delete_wishlist_item(
    item_id: int,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    return JSONResponse(
        await operations.delete_wishlist_item(
            item_id=item_id, user=user, session=session
        )
    )
