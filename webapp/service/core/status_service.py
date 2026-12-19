from copy import copy

from ncoreparser import get_torrent_page_url
from sqlalchemy import select

from service.core.errors import service_result
from service.models.api import InstructionsData, TorrentStatusData
from service.models.database import (
    AsyncSession,
    Device,
    User,
    user_device_association,
)
from service.torrents_adapter import SortOrder, TorrentsAdapter, TorrentStatus


async def get_status(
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
    torrents_adapter = TorrentsAdapter()
    torrents = await torrents_adapter.get_torrents(device.id, order=SortOrder.DESC)
    return service_result({"data": {"torrents": [dump_torrent(t) for t in torrents]}})


async def post_instructions(
    body: InstructionsData,
    user: User,
    session: AsyncSession,
    device_id: int | None = None,
) -> dict:
    result = await session.execute(
        select(Device)
        .join(user_device_association)
        .where(user_device_association.c.user_id == user.id, Device.id == device_id)
        .with_for_update()
    )
    device = result.scalars().first()
    if device is None:
        return service_result({"message": "Device not found"}, status_code=404)
    current_instructions = copy(device.instructions) or []
    current_instructions.append(body.model_dump_snake_case().get("instructions", {}))
    device.instructions = current_instructions
    session.add(device)
    await session.commit()
    return service_result({"message": "Instructions updated successfully"})


def dump_torrent(torrent: TorrentStatus) -> dict:
    return TorrentStatusData(
        id=torrent.id,
        name=torrent.name,
        status=torrent.status,
        progress=torrent.progress,
        eta=torrent.eta,
        downloadDir=torrent.download_dir,
        totalSize=torrent.total_size,
        detailsUrl=get_torrent_page_url(torrent_id=str(torrent.tracker_id))
        if torrent.tracker_id
        else None,
    ).model_dump()
