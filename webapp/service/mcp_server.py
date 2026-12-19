"""Authenticated MCP adapter over CDM's shared backend services."""

import asyncio
import inspect
import logging
import tomllib
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Annotated, Any, Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token
from pydantic import BaseModel, Field, ValidationError
from pydantic.alias_generators import to_camel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request
from starlette.responses import JSONResponse

from service.constant import MOVIE_TORRENT_TYPES
from service.core import devices_service as devices
from service.core import status_service as status
from service.core import tmdb_service as tmdb
from service.core import users_service as users
from service.core import wishlist_service as wishlist
from service.core.download_service import (
    DeviceNotFoundError,
    InvalidNcoreCredentialsError,
    NcoreUnavailableError,
    TorrentNotFoundError,
    add_download_for_user,
    search_torrents_for_user,
)
from service.core.errors import NotFoundError, ServiceError
from service.core.mcp_tokens import authenticate_token
from service.models.database import AsyncSession, AsyncSessionLocal, Base, User, engine
from service.models.domain import (
    DeviceInfo,
    Instructions,
    NewDevice,
    NewUser,
    NewWishlistEntry,
    PasswordChange,
    ProfileChanges,
)
from service.util.configuration import get_mcp_settings
from service.util.logger import configure_logging
from service.util.time import utc_isoformat

mcp_settings = get_mcp_settings()
configure_logging()
logger = logging.getLogger(__name__)
SERVER_VERSION = tomllib.loads(
    (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text()
)["project"]["version"]
PositiveInt = Annotated[int, Field(gt=0)]
READ = {"readOnlyHint": True, "destructiveHint": False}
WRITE = {"readOnlyHint": False, "destructiveHint": False}
DESTRUCTIVE = {"readOnlyHint": False, "destructiveHint": True}


class CDMTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        async with AsyncSessionLocal() as session:
            user = await authenticate_token(session, token)
            if user is None:
                return None
            return AccessToken(
                token=token,
                client_id=f"cdm-user:{user.id}",
                subject=str(user.id),
                scopes=[],
            )


@asynccontextmanager
async def lifespan(server: FastMCP) -> AsyncIterator[dict]:
    try:
        for attempt in range(5):
            try:
                async with engine.connect() as connection:
                    for table in Base.metadata.sorted_tables:
                        await connection.execute(select(table).limit(0))
                break
            except SQLAlchemyError:
                if attempt == 4:
                    raise RuntimeError(
                        "CDM database is unavailable or its schema is incomplete. "
                        "Start the matching CDM webapp first."
                    ) from None
                logger.warning("Waiting for CDM database and schema")
                await asyncio.sleep(5)
        yield {}
    finally:
        await engine.dispose()


mcp = FastMCP(
    "CDM",
    version=SERVER_VERSION,
    instructions=(
        "Manage CDM using the authenticated user's permissions. "
        "Downloads and torrent instructions are queued for devices. "
        "User management requires administrator permission."
    ),
    auth=CDMTokenVerifier(),
    lifespan=lifespan,
    mask_error_details=True,
)


def serialize_result(value: Any) -> Any:
    """Keep MCP result keys compatible without depending on HTTP models."""
    if isinstance(value, BaseModel):
        return {
            to_camel(name): serialize_result(getattr(value, name))
            for name in type(value).model_fields
        }
    if isinstance(value, datetime):
        return utc_isoformat(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: serialize_result(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialize_result(item) for item in value]
    return value


async def invoke(
    operation: Callable[..., Any],
    *,
    message: str | None = None,
    collection: str | None = None,
    **kwargs: Any,
) -> dict:
    """Authenticate each call, including calls on an existing MCP connection."""
    access = get_access_token()
    if access is None:
        raise ToolError("A valid CDM MCP bearer token is required")
    try:
        async with AsyncSessionLocal() as session:
            user = await authenticate_token(session, access.token, touch=True)
            if user is None:
                raise ToolError("MCP token has been revoked or its owner was deleted")
            actor_id = user.id
            parameters = inspect.signature(operation).parameters
            if "user" in parameters:
                kwargs["user"] = user
            if "session" in parameters:
                kwargs["session"] = session
            result = operation(**kwargs)
            if inspect.isawaitable(result):
                result = await result
            if message is not None:
                return {"message": message.format(user_id=actor_id)}
            if collection is not None:
                return {"data": {collection: serialize_result(result)}}
            return serialize_result(result)
    except ServiceError as error:
        raise ToolError(error.message) from None
    except ValidationError:
        raise ToolError("Invalid operation arguments") from None
    except DeviceNotFoundError:
        raise ToolError("Device not found") from None
    except TorrentNotFoundError:
        raise ToolError("Torrent not found") from None
    except InvalidNcoreCredentialsError:
        raise ToolError("Invalid nCore credentials") from None
    except NcoreUnavailableError:
        raise ToolError("Could not connect to nCore") from None
    except ToolError:
        raise
    except Exception as error:
        logger.error(
            "MCP operation failed: %s (%s)",
            getattr(operation, "__name__", "operation"),
            type(error).__name__,
        )
        raise ToolError(
            "CDM operation failed. Check service availability before retrying; "
            "a queued operation may already have completed."
        ) from None


@mcp.tool(annotations=READ)
async def whoami() -> dict:
    """Get the current user's name, email, admin status, and nCore setup status."""
    return await invoke(users.get_user)


@mcp.tool(annotations=DESTRUCTIVE)
async def update_profile(
    name: str | None = None,
    password: str | None = None,
    ncore_user: str | None = None,
    ncore_pass: str | None = None,
) -> dict:
    """Update your profile. Supply both nCore fields; empty strings clear them."""
    if all((value is None for value in (name, password, ncore_user, ncore_pass))):
        raise ToolError("Provide at least one profile field")
    if (ncore_user is None) != (ncore_pass is None):
        raise ToolError("Supply both ncore_user and ncore_pass")
    return await invoke(
        users.modify_user,
        data=ProfileChanges(
            name=name, password=password, ncore_user=ncore_user, ncore_pass=ncore_pass
        ),
        message="User {user_id} updated successfully",
    )


@mcp.tool(annotations=READ)
async def users_list() -> dict:
    """List all users (administrator only)."""
    return await invoke(users.get_users, collection="users")


@mcp.tool(annotations=WRITE)
async def users_add(email: str, name: str, password: str, admin: bool = False) -> dict:
    """Create a user, optionally an administrator (administrator only)."""
    return await invoke(
        users.register,
        data=NewUser(email=email, name=name, password=password, is_admin=admin),
        message="User created successfully",
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def users_delete(user_id: PositiveInt) -> dict:
    """Delete another user and their MCP tokens (administrator only)."""
    return await invoke(
        users.delete_user,
        user_id=user_id,
        message=f"User {user_id} deleted successfully",
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def users_passwd(user_id: PositiveInt, password: str) -> dict:
    """Change another user's password (administrator only)."""
    return await invoke(
        users.modify_user_by_id,
        user_id=user_id,
        data=PasswordChange(password=password),
        message=f"User {user_id} password updated successfully",
    )


@mcp.tool(annotations=READ)
async def devices_list() -> dict:
    """List devices shared with you, including status, settings, and device tokens."""
    return await invoke(devices.get_devices, collection="devices")


@mcp.tool(annotations=WRITE)
async def devices_add(name: str) -> dict:
    """Create a device owned by the current user."""
    return await invoke(
        devices.add_device,
        data=NewDevice(name=name),
        message="Device added successfully",
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def devices_delete(device_id: PositiveInt) -> dict:
    """Delete a device you have access to, including its sharing configuration."""
    return await invoke(
        devices.delete_device,
        device_id=device_id,
        message=f"Device device_id={device_id!r} deleted successfully",
    )


async def user_devices(user: User, session: AsyncSession) -> list[DeviceInfo]:
    return await devices.get_devices(user=user, session=session)


async def resolve_device(
    user: User, session: AsyncSession, device_id: int | None
) -> DeviceInfo:
    available = await user_devices(user, session)
    if not available:
        raise NotFoundError("No devices found")
    if device_id is None:
        return available[0]
    for device in available:
        if device.id == device_id:
            return device
    raise NotFoundError("Device not found")


async def device_token(user: User, session: AsyncSession, device_id: int) -> dict:
    device = await resolve_device(user, session, device_id)
    return {"id": device.id, "name": device.name, "token": device.token}


@mcp.tool(annotations=READ)
async def devices_token(device_id: PositiveInt) -> dict:
    """Retrieve a device's client API token; requires membership of that device."""
    return await invoke(device_token, device_id=device_id)


async def search_results(
    user: User, pattern: str, where: str, category: str, page: int
) -> dict:
    torrents, total = await search_torrents_for_user(
        user=user, pattern=pattern, where=where, category=category, page=page
    )
    return {"page": page, "totalPages": total, "torrents": torrents}


@mcp.tool(annotations=READ)
async def search(
    pattern: str,
    where: Literal["name", "leiras", "imdb", "cimke"] = "name",
    category: str = "all_own",
    page: PositiveInt = 1,
) -> dict:
    """Search nCore torrents by pattern, field, category, and page."""
    return await invoke(
        search_results, pattern=pattern, where=where, category=category, page=page
    )


async def queue_download(
    user: User, session: AsyncSession, torrent_id: int, device_id: int
) -> dict:
    await add_download_for_user(session, user, torrent_id, device_id)
    return {"message": "Torrent added successfully"}


@mcp.tool(annotations=WRITE)
async def download(torrent_id: PositiveInt, device_id: PositiveInt) -> dict:
    """Queue an nCore torrent for download on a device you have access to."""
    return await invoke(queue_download, torrent_id=torrent_id, device_id=device_id)


async def download_status(
    user: User, session: AsyncSession, device_id: int | None
) -> dict:
    available = await user_devices(user, session)
    if not available and device_id is None:
        return {"deviceId": None, "deviceName": None, "torrents": []}
    device = await resolve_device(user, session, device_id)
    result = await status.get_status(user, session, device.id)
    return {"deviceId": device.id, "deviceName": device.name, "torrents": result}


@mcp.tool(annotations=READ)
async def status_list(device_id: PositiveInt | None = None) -> dict:
    """Get download status. Defaults to your first device when omitted."""
    return await invoke(download_status, device_id=device_id)


async def send_instruction(
    user: User,
    session: AsyncSession,
    instruction: str,
    device_id: int | None,
    torrent_id: int | None = None,
) -> dict:
    device = await resolve_device(user, session, device_id)
    value = (
        {"paths": sorted({path for path in device.settings.values() if path})}
        if instruction == "clean"
        else {"torrent_id": torrent_id}
    )
    await status.post_instructions(
        body=Instructions(instructions={instruction: value}),
        user=user,
        session=session,
        device_id=device.id,
    )
    return {"message": "Instructions updated successfully"}


@mcp.tool(annotations=WRITE)
async def status_start(
    torrent_id: PositiveInt, device_id: PositiveInt | None = None
) -> dict:
    """Queue a resume instruction. Defaults to your first device."""
    return await invoke(
        send_instruction,
        instruction="start",
        torrent_id=torrent_id,
        device_id=device_id,
    )


@mcp.tool(annotations=WRITE)
async def status_stop(
    torrent_id: PositiveInt, device_id: PositiveInt | None = None
) -> dict:
    """Queue a pause instruction. Defaults to your first device."""
    return await invoke(
        send_instruction, instruction="stop", torrent_id=torrent_id, device_id=device_id
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def status_delete(
    torrent_id: PositiveInt, device_id: PositiveInt | None = None
) -> dict:
    """Queue deletion of a torrent and its data. Defaults to your first device."""
    return await invoke(
        send_instruction,
        instruction="delete",
        torrent_id=torrent_id,
        device_id=device_id,
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def status_clean(device_id: PositiveInt | None = None) -> dict:
    """Queue cleanup of configured download paths. Defaults to your first device."""
    return await invoke(send_instruction, instruction="clean", device_id=device_id)


async def tmdb_results(pattern: str, page: int, language: str) -> dict:
    results, total = await tmdb.search_media(pattern, page, language)
    return {"page": page, "totalPages": total, "results": results}


@mcp.tool(annotations=READ)
async def tmdb_search(
    pattern: str, page: PositiveInt = 1, language: str = "en"
) -> dict:
    """Search TMDB movies and series by title, page, and language."""
    return await invoke(tmdb_results, pattern=pattern, page=page, language=language)


@mcp.tool(annotations=READ)
async def tmdb_popular(language: str = "en") -> dict:
    """List popular movies and series in the requested language."""
    return await invoke(tmdb.popular_media, language=language)


async def wishlist_items(user: User, session: AsyncSession) -> dict:
    result = await wishlist.get_wishlist(user, session)
    return {"lastScan": result.last_scan, "items": result.items}


@mcp.tool(annotations=READ)
async def wishlist_list() -> dict:
    """List your pending wishlist and its last availability check."""
    return await invoke(wishlist_items)


def quality_types() -> dict:
    return {"types": MOVIE_TORRENT_TYPES}


@mcp.tool(annotations=READ)
async def wishlist_types() -> dict:
    """List the supported nCore quality types for wishlist entries."""
    return await invoke(quality_types)


@mcp.tool(annotations=WRITE)
async def wishlist_add(imdb_id: str, device_id: PositiveInt, torrent_type: str) -> dict:
    """Add a movie by IMDb ID and quality; queue an immediate availability check."""
    return await invoke(
        wishlist.add_wishlist_item,
        data=NewWishlistEntry(
            imdb_id=imdb_id, device_id=device_id, torrent_type=torrent_type
        ),
        message="Added to wishlist",
    )


@mcp.tool(annotations=WRITE)
async def wishlist_start() -> dict:
    """Queue an availability check for your entire wishlist."""
    return await invoke(wishlist.start_wishlist_scan, message="Task started")


@mcp.tool(annotations=DESTRUCTIVE)
async def wishlist_delete(item_id: PositiveInt) -> dict:
    """Remove an item from your own wishlist."""
    return await invoke(
        wishlist.delete_wishlist_item, item_id=item_id, message="Removed from wishlist"
    )


@mcp.custom_route("/health", methods=["GET"])
async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


app = mcp.http_app(path="/mcp", stateless_http=True)
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=mcp_settings.mcp_host,
        port=mcp_settings.mcp_port,
        log_config=None,
        log_level=mcp_settings.log_level.lower(),
    )
