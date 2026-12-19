from copy import copy

from ncoreparser import get_torrent_page_url
from sqlalchemy import select

from service.core.errors import (
    NotFoundError,
)
from service.models.database import AsyncSession, Device, User, user_device_association
from service.models.domain import DownloadInfo, Instructions
from service.torrents_adapter import SortOrder, TorrentsAdapter, TorrentStatus


async def get_status(
    user: User, session: AsyncSession, device_id: int | None = None
) -> list[DownloadInfo]:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id, Device.id == device_id)
    )
    device = result.scalars().first()
    if device is None:
        raise NotFoundError("Device not found")
    torrents_adapter = TorrentsAdapter()
    torrents = await torrents_adapter.get_torrents(device.id, order=SortOrder.DESC)
    return [dump_torrent(torrent) for torrent in torrents]


async def post_instructions(
    body: Instructions, user: User, session: AsyncSession, device_id: int | None = None
) -> None:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id, Device.id == device_id)
        .with_for_update()
    )
    device = result.scalars().first()
    if device is None:
        raise NotFoundError("Device not found")
    current_instructions = copy(device.instructions) or []
    current_instructions.append(body.model_dump(mode="json")["instructions"])
    device.instructions = current_instructions
    session.add(device)
    await session.commit()
    return


def dump_torrent(torrent: TorrentStatus) -> DownloadInfo:
    return DownloadInfo(
        id=torrent.id,
        name=torrent.name,
        status=torrent.status,
        progress=torrent.progress,
        eta=torrent.eta,
        download_dir=torrent.download_dir,
        total_size=torrent.total_size,
        details_url=get_torrent_page_url(torrent_id=str(torrent.tracker_id))
        if torrent.tracker_id
        else None,
    )
