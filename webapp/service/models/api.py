from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_serializer
from pydantic.alias_generators import to_camel

from service.constant import Instruction
from service.models.domain import (
    CreatedToken,
    DeviceChanges,
    DeviceInfo,
    DownloadInfo,
    InstructionDetails,
    Instructions,
    MediaInfo,
    NewDevice,
    NewUser,
    NewWishlistEntry,
    PasswordChange,
    ProfileChanges,
    TokenMetadata,
    TorrentInfo,
    UserProfile,
    UserSummary,
    WishlistEntry,
    WishlistScanInfo,
)
from service.util.time import utc_isoformat


class BaseData(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        model_dump_by_alias=True,
        use_enum_values=True,
        from_attributes=True,
    )

    @field_serializer("*", when_used="json")
    def serialize_field(self, value: Any) -> Any:
        return utc_isoformat(value) if isinstance(value, datetime) else value

    def model_dump(self, **kwargs: Any) -> dict:
        kwargs.setdefault("mode", "json")
        return super().model_dump(by_alias=True, **kwargs)

    def model_dump_snake_case(self, **kwargs: Any) -> dict:
        return super().model_dump(by_alias=False, **kwargs)


class NewUserData(BaseData, NewUser):
    pass


class ModifyMyData(BaseData, ProfileChanges):
    pass


class ModifyUserData(BaseData, PasswordChange):
    pass


class LoginData(BaseData):
    email: EmailStr
    password: str


class MeData(BaseData, UserProfile):
    pass


class UserData(BaseData, UserSummary):
    pass


class NewDeviceData(BaseData, NewDevice):
    pass


class EditDeviceData(BaseData, DeviceChanges):
    pass


class DeviceData(BaseData, DeviceInfo):
    pass


class AddDownloadData(BaseData):
    torrent_id: int
    device_id: int


class TorrentData(BaseData, TorrentInfo):
    pass


class TorrentStatusData(BaseData, DownloadInfo):
    pass


class StatusDataItem(BaseData):
    id: int
    name: str
    status: str
    progress: int
    download_dir: str
    added_date: int
    total_size: int
    eta: int | None
    is_deleted: bool = False
    tracker_id: int | None = None


class StatusData(BaseData):
    data: list[StatusDataItem]


class InstructionItemData(BaseData, InstructionDetails):
    pass


class InstructionsData(BaseData, Instructions):
    instructions: dict[Instruction, InstructionItemData]


class SearchResponseMeta(BaseData):
    total_pages: int = 0


class SearchResponseData(BaseData):
    torrents: list[TorrentData] = []


class SearchResponse(BaseData):
    data: SearchResponseData
    meta: SearchResponseMeta


class TmdbMediaData(BaseData, MediaInfo):
    pass


class TmdbSearchResponseMeta(BaseData):
    total_pages: int = 0


class TmdbSearchResponse(BaseData):
    data: list[TmdbMediaData]
    meta: TmdbSearchResponseMeta


class TmdbPopularData(BaseData):
    movies: list[TmdbMediaData]
    tvs: list[TmdbMediaData]


class TmdbPopularResponse(BaseData):
    data: TmdbPopularData


class TmdbImdbResponse(BaseData):
    imdb_id: str | None = None


class SessionData(BaseData):
    jti: str
    user_id: int
    user_email: str
    user_name: str
    client_type: str
    created_at: str
    last_used_at: str


class AddWishlistData(BaseData, NewWishlistEntry):
    pass


class WishlistItemData(BaseData, WishlistEntry):
    pass


class WishlistLastScanData(BaseData, WishlistScanInfo):
    pass


class WishlistResponseMeta(BaseData):
    last_scan: WishlistLastScanData | None


class MCPTokenData(BaseData, TokenMetadata):
    pass


class CreatedMCPTokenData(BaseData, CreatedToken):
    pass


class NewMCPToken(BaseData):
    name: str = Field(min_length=1, max_length=100)
