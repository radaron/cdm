"""Issue opaque MCP credentials and resolve their current owner."""

from datetime import datetime, timezone
from hashlib import sha256
from secrets import token_urlsafe

from sqlalchemy import select

from service.core.errors import ServiceError
from service.models.database import AsyncSession, MCPToken, User
from service.util.time import utc_isoformat

TOKEN_PREFIX = "cdm_mcp_"


def token_metadata(token: MCPToken) -> dict:
    return {
        "id": token.id,
        "name": token.name,
        "prefix": token.prefix,
        "createdAt": utc_isoformat(token.created_at),
        "lastUsedAt": utc_isoformat(token.last_used_at) if token.last_used_at else None,
    }


async def list_tokens(session: AsyncSession, user: User) -> list[dict]:
    rows = await session.scalars(
        select(MCPToken)
        .where(MCPToken.user_id == user.id)
        .order_by(MCPToken.created_at.desc(), MCPToken.id.desc())
    )
    return [token_metadata(row) for row in rows]


async def create_token(session: AsyncSession, user: User, name: str) -> dict:
    name = name.strip()
    if not name or len(name) > 100:
        raise ServiceError("Token name must contain 1 to 100 characters")
    plaintext = TOKEN_PREFIX + token_urlsafe(32)
    row = MCPToken(
        user_id=user.id,
        name=name,
        digest=sha256(plaintext.encode()).hexdigest(),
        prefix=plaintext[:16],
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return {**token_metadata(row), "token": plaintext}


async def revoke_token(session: AsyncSession, user: User, token_id: int) -> None:
    row = await session.scalar(
        select(MCPToken).where(MCPToken.id == token_id, MCPToken.user_id == user.id)
    )
    if row is None:
        raise ServiceError("Token not found", 404)
    await session.delete(row)
    await session.commit()


async def authenticate_token(
    session: AsyncSession, plaintext: str, *, touch: bool = False
) -> User | None:
    if not plaintext.startswith(TOKEN_PREFIX) or len(plaintext) > 128:
        return None
    row = await session.scalar(
        select(MCPToken).where(
            MCPToken.digest == sha256(plaintext.encode()).hexdigest()
        )
    )
    if row is None:
        return None
    user = await session.get(User, row.user_id)
    if user is None:
        return None
    if touch:
        row.last_used_at = datetime.now(tz=timezone.utc)
        await session.commit()
        await session.refresh(user)
    return user
