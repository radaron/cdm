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
from ncoreparser import SearchParamType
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
from service.util.configuration import mcp_settings
from service.util.logger import configure_logging
from service.util.time import utc_isoformat

configure_logging()
logger = logging.getLogger(__name__)
SERVER_VERSION = tomllib.loads(
    (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text()
)["project"]["version"]
PositiveInt = Annotated[int, Field(gt=0)]
UserId = Annotated[
    PositiveInt, Field(description="CDM user ID from users_list.data.users[].id.")
]
DeviceId = Annotated[
    PositiveInt,
    Field(
        description=(
            "CDM device ID from devices_list.data.devices[].id; "
            "you must have access to it."
        )
    ),
]
OptionalDeviceId = Annotated[
    PositiveInt | None,
    Field(
        description=(
            "CDM device ID from devices_list. If omitted, uses "
            "the first accessible device. Specify it to select "
            "the intended device."
        )
    ),
]
DeviceTorrentId = Annotated[
    PositiveInt,
    Field(
        description=(
            "Device-local torrent ID from "
            "status_list.torrents[].id for the same device_id; "
            "not an nCore search ID."
        )
    ),
]
PageNumber = Annotated[
    PositiveInt,
    Field(
        description=(
            "One-based page number. Defaults to 1; use the "
            "returned totalPages to navigate."
        )
    ),
]
MetadataLanguage = Annotated[
    str,
    Field(
        description=(
            "TMDB metadata language, e.g. en, hu, or en-US. "
            "Defaults to en; does not select torrent audio."
        )
    ),
]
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
                        "Initialize the schema with the matching CDM webapp version."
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
        "For title-based requests, search TMDB first and identify the correct "
        "movie or series using its title, year, and mediaType. Read the result's "
        "imdbId and pass it to the nCore search tool as pattern with where='imdb'. "
        "Never substitute the numeric tmdbId for an IMDb ID. "
        "Default the nCore category and wishlist torrent_type to hd_hun "
        "(Hungarian HD) unless the user requests a different format, quality, "
        "or release language. Preserve explicit user preferences. "
        "Use devices_list to select device IDs. nCore IDs from search are for "
        "download; device-local IDs from status_list are for torrent controls. "
        "Downloads, torrent controls, and wishlist scans are queued operations; "
        "a successful response does not imply completion. TMDB language controls "
        "metadata text; nCore categories select release quality/language. "
        "User management requires administrator permission."
    ),
    auth=CDMTokenVerifier(),
    lifespan=lifespan,
    mask_error_details=True,
)


def serialize_result(value: Any) -> Any:
    """Serialize MCP results without exposing device credentials."""
    if isinstance(value, BaseModel):
        return {
            to_camel(name): serialize_result(getattr(value, name))
            for name in type(value).model_fields
            if not (isinstance(value, DeviceInfo) and name == "token")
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
    """Get your CDM profile, administrator flag, and nCore credential setup status.

    Returns name, email, isAdmin, ncoreUser, and isNcoreCredentialSet. No passwords are
    returned. Use isAdmin to determine whether user-management tools are available
    to you.
    """
    return await invoke(users.get_user)


@mcp.tool(annotations=DESTRUCTIVE)
async def update_profile(
    name: Annotated[
        str | None,
        Field(description="New CDM display name; omit to keep the current value."),
    ] = None,
    password: Annotated[
        str | None,
        Field(
            description=(
                "New nonempty CDM login password; omit to keep the current password."
            )
        ),
    ] = None,
    ncore_user: Annotated[
        str | None,
        Field(
            description=(
                "Your nCore username; provide with ncore_pass. Set "
                "both to empty strings to clear the override."
            )
        ),
    ] = None,
    ncore_pass: Annotated[
        str | None,
        Field(
            description=(
                "Your nCore password; provide with ncore_user. Set "
                "both to empty strings to clear the override."
            )
        ),
    ] = None,
) -> dict:
    """Update your own CDM name, login password, or nCore download credentials.

    Omitted fields remain unchanged; provide at least one field. Set both ncore_user
    and ncore_pass together. Send both as empty strings to clear your override and
    use the server's nCore credentials for downloads.
    """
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
    """List CDM user IDs, names, and email addresses (administrator only).

    Use data.users[].id for users_delete and users_passwd. These IDs identify CDM
    accounts and are unrelated to device and torrent IDs.
    """
    return await invoke(users.get_users, collection="users")


@mcp.tool(annotations=WRITE)
async def users_add(
    email: Annotated[
        str, Field(description="Unique login email address for the new CDM user.")
    ],
    name: Annotated[str, Field(description="Display name for the new CDM user.")],
    password: Annotated[
        str, Field(description="Initial CDM login password for the new user.")
    ],
    admin: Annotated[
        bool,
        Field(
            description=(
                "Whether to grant administrator privileges; defaults to false."
            )
        ),
    ] = False,
) -> dict:
    """Create a CDM login account (administrator only).

    The email must be unique. admin defaults to false; true grants administrator
    privileges. Creation does not share existing devices with the new account.
    """
    return await invoke(
        users.register,
        data=NewUser(email=email, name=name, password=password, is_admin=admin),
        message="User created successfully",
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def users_delete(
    user_id: UserId,
) -> dict:
    """Delete another CDM user and revoke their MCP tokens (administrator only).

    Use a user ID from users_list. Devices shared only with that user are also removed
    from CDM. You cannot delete your own account.
    """
    return await invoke(
        users.delete_user,
        user_id=user_id,
        message=f"User {user_id} deleted successfully",
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def users_passwd(
    user_id: UserId,
    password: Annotated[
        str, Field(description="New nonempty CDM login password for the selected user.")
    ],
) -> dict:
    """Set a CDM user's login password (administrator only).

    Use a user ID from users_list. This changes their CDM password, not their nCore
    password. Non-administrators can change their own password with update_profile.
    """
    return await invoke(
        users.modify_user_by_id,
        user_id=user_id,
        data=PasswordChange(password=password),
        message=f"User {user_id} password updated successfully",
    )


@mcp.tool(annotations=READ)
async def devices_list() -> dict:
    """List the devices shared with your CDM account.

    Returns data.devices with id, name, active, updated, settings, and userEmails. Use
    these IDs for download, wishlist_add, and status tools. active indicates a
    recent device heartbeat. Device client API tokens are excluded.
    """
    return await invoke(devices.get_devices, collection="devices")


@mcp.tool(annotations=WRITE)
async def devices_add(
    name: Annotated[
        str,
        Field(
            description=(
                "Unique device name used to identify the target in devices_list."
            )
        ),
    ],
) -> dict:
    """Register a new CDM device owned by your account.

    The name must be unique. This creates a device record; it does not install or
    connect a torrent client. Use devices_list afterwards to find its ID and
    heartbeat status. Device client API tokens are not returned.
    """
    return await invoke(
        devices.add_device,
        data=NewDevice(name=name),
        message="Device added successfully",
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def devices_delete(
    device_id: DeviceId,
) -> dict:
    """Delete an accessible device record and its CDM sharing configuration.

    Use a device ID from devices_list. This removes the device from CDM; it does not
    queue deletion of individual torrents or their files. Use status_delete for a
    specific torrent and its data.
    """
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


async def search_results(
    user: User, pattern: str, where: str, category: str, page: int
) -> dict:
    torrents, total = await search_torrents_for_user(
        user=user, pattern=pattern, where=where, category=category, page=page
    )
    return {"page": page, "totalPages": total, "torrents": torrents}


@mcp.tool(annotations=READ)
async def search(
    pattern: Annotated[
        str,
        Field(
            description=(
                "Search text for the selected field; use an IMDb ID "
                "such as tt1375666 when where is imdb."
            )
        ),
    ],
    where: Annotated[
        Literal["name", "leiras", "imdb", "cimke"],
        Field(
            description=(
                "Search field: name = release name, leiras = "
                "description, imdb = IMDb ID, cimke = label/tag."
            )
        ),
    ] = "name",
    category: Annotated[
        str,
        Field(
            examples=["hd_hun", "hd", "all_own", "hdser_hun"],
            json_schema_extra={
                "enum": [category.value for category in SearchParamType]
            },
            description=(
                "Exact nCore category value; defaults to hd_hun "
                "(Hungarian HD) unless the user requests another format. "
                "all_own uses nCore's default selection; hd/hd_hun "
                "are movie categories and "
                "hdser/hdser_hun are series categories. The _hun "
                "suffix selects Hungarian releases."
            ),
        ),
    ] = "hd_hun",
    page: PageNumber = 1,
) -> dict:
    """Search nCore releases by title, description, IMDb ID, or tag.

    Returns page, totalPages, and torrents; each torrent's id is an nCore tracker ID
    for download. For an exact title match, obtain imdbId from TMDB and search with
    where="imdb". This search does not queue downloads.

    Defaults to hd_hun (Hungarian HD). Use another category when the user
    requests a different format, quality, or release language.

    The available field lists accessible device IDs not currently reporting that
    tracker torrent. Check devices_list for device heartbeat status.
    """
    return await invoke(
        search_results, pattern=pattern, where=where, category=category, page=page
    )


async def queue_download(
    user: User, session: AsyncSession, torrent_id: int, device_id: int
) -> dict:
    await add_download_for_user(session, user, torrent_id, device_id)
    return {"message": "Torrent added successfully"}


@mcp.tool(annotations=WRITE)
async def download(
    torrent_id: Annotated[
        PositiveInt,
        Field(
            description=(
                "nCore tracker torrent ID from search.torrents[].id; "
                "not a TMDB ID, IMDb ID, or device-local status ID."
            )
        ),
    ],
    device_id: DeviceId,
) -> dict:
    """Queue an nCore search result for download on a selected CDM device.

    Use torrent_id from search results and device_id from devices_list. TMDB IDs, IMDb
    IDs, and device-local status IDs are different identifiers. Success means
    queued for the device, not downloaded; use status_list on that device to
    inspect subsequent progress.
    """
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
async def status_list(
    device_id: OptionalDeviceId = None,
) -> dict:
    """Read the latest cached torrent status for a device you can access.

    Returns deviceId, deviceName, and torrents. Each torrent's id is local to that
    device and is used by status_start, status_stop, and status_delete. It is not
    the nCore ID returned by search. Progress is a percentage and totalSize is in
    bytes.

    When device_id is omitted, the first accessible device is selected. If you have no
    devices, deviceId and deviceName are null. An empty torrent list can also mean
    no recent status was reported; it does not prove a queued download has
    completed.
    """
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
    torrent_id: DeviceTorrentId,
    device_id: OptionalDeviceId = None,
) -> dict:
    """Queue a resume instruction for an existing torrent on a device.

    Use a device-local torrent ID from status_list for the same device. Success only
    acknowledges queueing; inspect status_list later for the device's reported
    state.
    """
    return await invoke(
        send_instruction,
        instruction="start",
        torrent_id=torrent_id,
        device_id=device_id,
    )


@mcp.tool(annotations=WRITE)
async def status_stop(
    torrent_id: DeviceTorrentId,
    device_id: OptionalDeviceId = None,
) -> dict:
    """Queue a pause instruction for an existing torrent on a device.

    Use a device-local torrent ID from status_list for the same device. Pausing keeps
    the torrent and its data. Success only acknowledges queueing.
    """
    return await invoke(
        send_instruction, instruction="stop", torrent_id=torrent_id, device_id=device_id
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def status_delete(
    torrent_id: DeviceTorrentId,
    device_id: OptionalDeviceId = None,
) -> dict:
    """Queue removal of a torrent and its downloaded data from a device.

    This is destructive. Use the device-local torrent ID from status_list on the same
    device. Success only acknowledges queueing, not completed removal. Use
    status_stop to pause without deleting data.
    """
    return await invoke(
        send_instruction,
        instruction="delete",
        torrent_id=torrent_id,
        device_id=device_id,
    )


@mcp.tool(annotations=DESTRUCTIVE)
async def status_clean(
    device_id: OptionalDeviceId = None,
) -> dict:
    """Queue cleanup of unreferenced files and directories in device download paths.

    This is a destructive filesystem operation across all configured download paths.
    Paths referenced by the torrent client's current torrent list are protected. It
    is not a request to pause or delete one torrent. Success only acknowledges
    queueing for the selected device.
    """
    return await invoke(send_instruction, instruction="clean", device_id=device_id)


async def tmdb_results(pattern: str, page: int, language: str) -> dict:
    results, total = await tmdb.search_media(pattern, page, language)
    return {"page": page, "totalPages": total, "results": results}


@mcp.tool(annotations=READ)
async def tmdb_search(
    pattern: Annotated[
        str,
        Field(
            description=(
                "Movie or series title; use returned year and "
                "mediaType to disambiguate matches."
            )
        ),
    ],
    page: PageNumber = 1,
    language: MetadataLanguage = "en",
) -> dict:
    """Search TMDB to identify a movie or series by title and year.

    Returns page, totalPages, and results with title, year, mediaType, tmdbId, and
    optional imdbId. Multi-search can also return people; choose a movie or TV
    result for a download workflow. language controls metadata text, not torrent
    audio or quality.

    Use a non-null imdbId with search(where="imdb") to find nCore releases. A tmdbId is
    not an nCore torrent ID. This tool does not queue downloads.
    """
    return await invoke(tmdb_results, pattern=pattern, page=page, language=language)


@mcp.tool(annotations=READ)
async def tmdb_popular(
    language: MetadataLanguage = "en",
) -> dict:
    """Browse weekly trending TMDB movies and series, grouped as movies and tvs.

    language controls metadata text, not torrent audio or quality. Results include
    optional imdbId values that can be used with search(where="imdb") to find nCore
    releases. No download is queued.
    """
    return await invoke(tmdb.popular_media, language=language)


async def wishlist_items(user: User, session: AsyncSession) -> dict:
    result = await wishlist.get_wishlist(user, session)
    return {"lastScan": result.last_scan, "items": result.items}


@mcp.tool(annotations=READ)
async def wishlist_list() -> dict:
    """List your pending movie wishlist and the last finished availability scan.

    Returns items and lastScan, which is null before a recorded scan. Use items[].id
    for wishlist_delete. Entries are removed once a matching torrent is queued for
    a device; use status_list to check actual download progress.
    """
    return await invoke(wishlist_items)


def quality_types() -> dict:
    return {"types": MOVIE_TORRENT_TYPES}


@mcp.tool(annotations=READ)
async def wishlist_types() -> dict:
    """List the exact movie quality/category values accepted by wishlist_add.

    Returns types, for example hd_hun for Hungarian HD movies and hd for HD movies in
    the non-Hungarian category. These are nCore movie categories, not TMDB media
    types or resolution guarantees.
    """
    return await invoke(quality_types)


@mcp.tool(annotations=WRITE)
async def wishlist_add(
    imdb_id: Annotated[
        str,
        Field(
            description=(
                "IMDb title ID such as tt1375666, available as imdbId"
                " in TMDB results; not a numeric tmdbId or torrent "
                "ID."
            )
        ),
    ],
    device_id: DeviceId,
    torrent_type: Annotated[
        str,
        Field(
            examples=["hd_hun"],
            json_schema_extra={"enum": MOVIE_TORRENT_TYPES},
            description=(
                "Exact value returned by wishlist_types.types. Defaults "
                "to hd_hun (Hungarian HD) unless the user requests a "
                "different movie quality or release language."
            ),
        ),
    ] = "hd_hun",
) -> dict:
    """Add a movie wishlist entry and queue an immediate availability check.

    Use an IMDb ID, a device ID from devices_list, and an exact torrent_type from
    wishlist_types. If no matching release is found, the entry stays pending for
    scheduled retries. The same movie, device, and quality combination cannot be
    added twice.

    torrent_type defaults to hd_hun (Hungarian HD); honor any different format
    explicitly requested by the user.

    Success means the entry was saved and its check was queued. It does not mean a
    release was found or downloaded. Background checks require the Celery worker.
    """
    return await invoke(
        wishlist.add_wishlist_item,
        data=NewWishlistEntry(
            imdb_id=imdb_id, device_id=device_id, torrent_type=torrent_type
        ),
        message="Added to wishlist",
    )


@mcp.tool(annotations=WRITE)
async def wishlist_start() -> dict:
    """Queue a new availability scan for every item in your own wishlist.

    The Celery worker performs the scan asynchronously. Success means queued, not
    finished. Inspect wishlist_list for remaining items and lastScan; inspect
    status_list for download progress after a match is queued.
    """
    return await invoke(wishlist.start_wishlist_scan, message="Task started")


@mcp.tool(annotations=DESTRUCTIVE)
async def wishlist_delete(
    item_id: Annotated[
        PositiveInt,
        Field(
            description=(
                "Wishlist entry ID from wishlist_list.items[].id; not"
                " a movie, torrent, or device ID."
            )
        ),
    ],
) -> dict:
    """Remove one pending entry from your own wishlist.

    Use the entry ID from wishlist_list. This removes future checks for that entry; it
    does not cancel an in-progress check or delete a torrent already queued on a
    device.
    """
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
