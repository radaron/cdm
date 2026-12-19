from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from service.core.mcp_tokens import (
    CreatedToken,
    TokenMetadata,
    create_token,
    list_tokens,
    revoke_token,
)
from service.models.api import BaseData
from service.models.database import AsyncSession, User, get_session
from service.util.auth import manager

router = APIRouter()


class MCPTokenData(BaseData, TokenMetadata):
    pass


class CreatedMCPTokenData(BaseData, CreatedToken):
    pass


class NewMCPToken(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.get("/")
async def get_tokens(
    user: User = Depends(manager), session: AsyncSession = Depends(get_session)
) -> dict:
    return {
        "data": [
            MCPTokenData.model_validate(token).model_dump()
            for token in await list_tokens(session, user)
        ]
    }


@router.post("/")
async def generate_token(
    data: NewMCPToken,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    return JSONResponse(
        CreatedMCPTokenData.model_validate(
            await create_token(session, user, data.name)
        ).model_dump(),
        status_code=201,
        headers={"Cache-Control": "no-store"},
    )


@router.delete("/{token_id}/")
async def delete_token(
    token_id: int,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await revoke_token(session, user, token_id)
    return {"message": "Token revoked"}
