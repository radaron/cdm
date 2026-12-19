from functools import cache

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ncore_username: str
    ncore_password: str

    db_host: str
    db_port: str
    db_name: str
    db_user: str
    db_password: str

    redis_host: str
    redis_port: str

    tmdb_api_key: str
    secret_key: str

    smtp_from: str = ""
    smtp_token: str = ""
    smtp_host: str = ""
    smtp_port: int = 0

    torrent_dir: str = "/torrents"


class WebSettings(Settings):
    admin_email: str
    admin_password: str
    allowed_origins: str

    @property
    def allowed_origins_list(self) -> list[str]:
        return self.allowed_origins.split(",")


class MCPSettings(Settings):
    mcp_host: str = "0.0.0.0"
    mcp_port: int = Field(default=8001, ge=1, le=65535)


@cache
def get_web_settings() -> WebSettings:
    return WebSettings()


@cache
def get_mcp_settings() -> MCPSettings:
    return MCPSettings()


settings = Settings()
