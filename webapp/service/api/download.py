from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from ncoreparser import SearchParamType, SearchParamWhere

from service.core import download_service as operations
from service.models.api import AddDownloadData, SearchResponse
from service.models.database import AsyncSession, User, get_session
from service.util.auth import manager

router = APIRouter()


@router.get("/search/")
async def search_torrents(
    user: User = Depends(manager),
    pattern: str | None = None,
    category: str = SearchParamType.ALL_OWN.value,
    where: str = SearchParamWhere.NAME.value,
    page: int = 1,
) -> JSONResponse:
    torrents, total_pages = await operations.search_torrents_for_user(
        user=user, pattern=pattern, category=category, where=where, page=page
    )
    return JSONResponse(
        SearchResponse(
            data={"torrents": torrents}, meta={"total_pages": total_pages}
        ).model_dump()
    )


@router.post("/")
async def add_download(
    data: AddDownloadData,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    try:
        await operations.add_download_for_user(
            session=session,
            user=user,
            torrent_id=data.torrent_id,
            device_id=data.device_id,
        )
    except operations.DeviceNotFoundError:
        return JSONResponse({"message": "Device not found"}, status_code=404)
    except operations.TorrentNotFoundError:
        return JSONResponse({"message": "Torrent not found"}, status_code=404)
    except operations.InvalidNcoreCredentialsError:
        return JSONResponse({"message": "Invalid Ncore credentials"}, status_code=400)
    except operations.NcoreUnavailableError:
        return JSONResponse({"message": "Could not connect to Ncore"}, status_code=502)

    return JSONResponse({"message": "Torrent added successfully"})
