from typing import Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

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

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: Any) -> Any:
        return value.strip().upper() if isinstance(value, str) else value


class WebSettings(Settings):
    admin_email: str = ""
    admin_password: str = ""
    allowed_origins: str = ""

    def validate_required(self) -> None:
        missing = [
            name.upper()
            for name in ("admin_email", "admin_password", "allowed_origins")
            if not getattr(self, name)
        ]
        if missing:
            raise ValueError(f"Missing web settings: {', '.join(missing)}")

    @property
    def allowed_origins_list(self) -> list[str]:
        return self.allowed_origins.split(",")


class MCPSettings(Settings):
    mcp_host: str = "0.0.0.0"
    mcp_port: int = Field(default=8001, ge=1, le=65535)


settings = Settings()
web_settings = WebSettings()
mcp_settings = MCPSettings()
