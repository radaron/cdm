from sqlalchemy import select
from sqlalchemy.orm import selectinload

from service.constant import MOVIE_TORRENT_TYPES
from service.core.errors import service_result
from service.core.tmdb_service import get_english_title
from service.models.api import (
    AddWishlistData,
    WishlistItemData,
    WishlistLastScanData,
    WishlistResponseMeta,
)
from service.models.database import (
    AsyncSession,
    Device,
    User,
    Wishlist,
    WishlistScan,
    user_device_association,
)
from service.util.time import utc_isoformat
from worker.celery_app import app as celery_app


async def get_wishlist_types() -> dict:
    return service_result({"data": MOVIE_TORRENT_TYPES})


async def get_wishlist(user: User, session: AsyncSession) -> dict:
    result = await session.execute(
        select(Wishlist)
        .where(Wishlist.user_id == user.id)
        .options(selectinload(Wishlist.device))
        .order_by(Wishlist.created_at.desc())
    )
    items = result.scalars().all()
    last_scan = (
        await session.execute(
            select(WishlistScan)
            .where(
                WishlistScan.scope.in_(
                    [WishlistScan.scope_for(None), WishlistScan.scope_for(user.id)]
                )
            )
            .order_by(WishlistScan.ran_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    meta = WishlistResponseMeta(
        last_scan=WishlistLastScanData(
            ran_at=utc_isoformat(last_scan.ran_at), trigger=last_scan.trigger
        )
        if last_scan
        else None
    )
    return service_result(
        {
            "meta": meta.model_dump(),
            "data": [
                WishlistItemData(
                    id=item.id,
                    imdb_id=item.imdb_id,
                    title=item.title,
                    device_id=item.device_id,
                    device_name=item.device.name,
                    torrent_type=item.torrent_type,
                    created_at=utc_isoformat(item.created_at),
                ).model_dump()
                for item in items
            ],
        }
    )


async def add_wishlist_item(
    data: AddWishlistData, user: User, session: AsyncSession
) -> dict:
    if data.torrent_type not in MOVIE_TORRENT_TYPES:
        return service_result({"message": "Invalid torrent type"}, status_code=400)
    device_result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(
            user_device_association.c.user_id == user.id, Device.id == data.device_id
        )
    )
    if device_result.scalars().first() is None:
        return service_result({"message": "Device not found"}, status_code=404)
    existing = await session.execute(
        select(Wishlist).where(
            Wishlist.user_id == user.id,
            Wishlist.imdb_id == data.imdb_id,
            Wishlist.device_id == data.device_id,
            Wishlist.torrent_type == data.torrent_type,
        )
    )
    if existing.scalars().first() is not None:
        return service_result({"message": "Already in wishlist"}, status_code=409)
    title = await get_english_title(data.imdb_id) or data.imdb_id
    item = Wishlist(
        user_id=user.id,
        device_id=data.device_id,
        imdb_id=data.imdb_id,
        title=title,
        torrent_type=data.torrent_type,
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)
    celery_app.send_task("worker.tasks.try_download_wishlist_item", args=[item.id])
    return service_result({"message": "Added to wishlist"})


async def start_wishlist_scan(user: User) -> dict:
    celery_app.send_task("worker.tasks.scan_user_wishlist", args=[user.id])
    return service_result({"message": "Task started"})


async def delete_wishlist_item(item_id: int, user: User, session: AsyncSession) -> dict:
    result = await session.execute(
        select(Wishlist).where(Wishlist.id == item_id, Wishlist.user_id == user.id)
    )
    item = result.scalars().first()
    if item is None:
        return service_result({"message": "Not found"}, status_code=404)
    await session.delete(item)
    await session.commit()
    return service_result({"message": "Removed from wishlist"})
