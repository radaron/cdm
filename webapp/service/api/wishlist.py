from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import wishlist_service as operations
from service.models.api import (
    AddWishlistData,
    WishlistItemData,
    WishlistLastScanData,
    WishlistResponseMeta,
)
from service.models.database import AsyncSession, User, get_session
from service.models.domain import NewWishlistEntry
from service.util.auth import manager

router = APIRouter()


@router.get("/types/")
async def get_wishlist_types() -> JSONResponse:
    return JSONResponse({"data": await operations.get_wishlist_types()})


@router.get("/")
async def get_wishlist(
    user: User = Depends(manager), session: AsyncSession = Depends(get_session)
) -> JSONResponse:
    result = await operations.get_wishlist(user=user, session=session)
    meta = WishlistResponseMeta(
        last_scan=WishlistLastScanData.model_validate(result.last_scan)
        if result.last_scan
        else None
    )
    return JSONResponse(
        {
            "meta": meta.model_dump(),
            "data": [
                WishlistItemData.model_validate(item).model_dump()
                for item in result.items
            ],
        }
    )


@router.post("/")
async def add_wishlist_item(
    data: AddWishlistData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    await operations.add_wishlist_item(
        data=NewWishlistEntry.model_validate(data), user=user, session=session
    )
    return JSONResponse({"message": "Added to wishlist"})


@router.post("/start/")
async def start_wishlist_scan(user: User = Depends(manager)) -> JSONResponse:
    await operations.start_wishlist_scan(user=user)
    return JSONResponse({"message": "Task started"})


@router.delete("/{item_id}/")
async def delete_wishlist_item(
    item_id: int,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    await operations.delete_wishlist_item(item_id=item_id, user=user, session=session)
    return JSONResponse({"message": "Removed from wishlist"})
