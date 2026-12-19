from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from service.core.mcp_tokens import create_token, list_tokens, revoke_token
from service.models.database import AsyncSession, User, get_session
from service.util.auth import manager

router = APIRouter()


class NewMCPToken(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.get("/")
async def get_tokens(
    user: User = Depends(manager), session: AsyncSession = Depends(get_session)
) -> dict:
    return {"data": await list_tokens(session, user)}


@router.post("/")
async def generate_token(
    data: NewMCPToken,
    user: User = Depends(manager),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    return JSONResponse(
        await create_token(session, user, data.name),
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
