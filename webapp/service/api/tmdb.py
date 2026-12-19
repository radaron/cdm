from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from service.core import tmdb_service as operations
from service.models.api import (
    TmdbImdbResponse,
    TmdbPopularData,
    TmdbPopularResponse,
    TmdbSearchResponse,
    TmdbSearchResponseMeta,
)
from service.models.database import User
from service.util.auth import manager

router = APIRouter()


@router.get("/popular/")
async def get_popular(
    page: int = 1, language: str | None = None, _: User = Depends(manager)
) -> JSONResponse:
    popular_data = await operations.popular_media(page=page, language=language)
    return JSONResponse(
        TmdbPopularResponse(
            data=TmdbPopularData.model_validate(popular_data)
        ).model_dump()
    )


@router.get("/search/")
async def search(
    pattern: str,
    page: int = 1,
    language: str | None = None,
    _: User = Depends(manager),
) -> JSONResponse:
    data, total_pages = await operations.search_media(
        pattern=pattern, page=page, language=language
    )
    return JSONResponse(
        TmdbSearchResponse(
            data=data, meta=TmdbSearchResponseMeta(total_pages=total_pages)
        ).model_dump()
    )


@router.get("/imdb/")
async def get_imdb(
    tmdb_id: int,
    media_type: str,
    language: str | None = None,
    _: User = Depends(manager),
) -> JSONResponse:
    imdb_id = await operations.get_imdb_id(tmdb_id, media_type, language=language)
    return JSONResponse(TmdbImdbResponse(imdb_id=imdb_id).model_dump())
