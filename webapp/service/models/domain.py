"""Transport-neutral contracts shared by core services and adapters."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from service.constant import Instruction


class DomainModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, revalidate_instances="always")


class NewUser(DomainModel):
    email: EmailStr
    password: str
    is_admin: bool
    name: str


class ProfileChanges(DomainModel):
    password: str | None = None
    name: str | None = None
    ncore_user: str | None = None
    ncore_pass: str | None = None


class PasswordChange(DomainModel):
    password: str


class UserProfile(DomainModel):
    email: EmailStr
    is_admin: bool
    name: str
    ncore_user: str | None = None
    is_ncore_credential_set: bool


class UserSummary(DomainModel):
    id: int
    email: EmailStr
    name: str


class NewDevice(DomainModel):
    name: str


class DeviceChanges(DomainModel):
    settings: dict[str, str]
    user_emails: list[str]


class DeviceInfo(DomainModel):
    id: int
    name: str
    active: bool
    updated: int
    token: str
    settings: dict
    user_emails: list


class TorrentInfo(DomainModel):
    id: int
    title: str
    size: str
    seeders: str
    leechers: str
    category: str
    url: str
    available: list[int]


class DownloadInfo(DomainModel):
    id: int
    name: str
    status: str
    progress: int
    eta: int | None
    download_dir: str
    total_size: int
    details_url: str | None = None


class InstructionDetails(DomainModel):
    torrent_id: int | None = None
    paths: list[str] | None = None


class Instructions(DomainModel):
    instructions: dict[Instruction, InstructionDetails]


class MediaInfo(DomainModel):
    tmdb_id: int
    imdb_id: str | None = None
    title: str
    overview: str = ""
    poster: str | None = None
    rating: float | None = None
    year: int | None = None
    media_type: str


class NewWishlistEntry(DomainModel):
    imdb_id: str
    device_id: int
    torrent_type: str


class WishlistEntry(DomainModel):
    id: int
    imdb_id: str
    title: str
    device_id: int
    device_name: str
    torrent_type: str
    created_at: datetime


class WishlistScanInfo(DomainModel):
    ran_at: datetime
    trigger: str


class WishlistInfo(DomainModel):
    items: list[WishlistEntry]
    last_scan: WishlistScanInfo | None


class PopularMedia(DomainModel):
    movies: list[MediaInfo]
    tvs: list[MediaInfo]


class TokenMetadata(DomainModel):
    id: int
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None


class CreatedToken(TokenMetadata):
    token: str
