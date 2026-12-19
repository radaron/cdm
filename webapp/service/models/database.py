import asyncio
from datetime import datetime, timezone
from typing import AsyncGenerator

from sqlalchemy import (
    JSON,
    URL,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Mapped, mapped_column, relationship

__all__ = [
    "AsyncSession",
    "AsyncSessionLocal",
    "Base",
    "Device",
    "MCPToken",
    "RefreshSession",
    "User",
    "Wishlist",
    "WishlistScan",
    "get_session",
    "init_db",
    "user_device_association",
]

from service.constant import DEFAULT_DEVICE_SETTINGS
from service.util.configuration import settings
from service.util.logger import logger

DATABASE_URL = URL.create(
    "mysql+aiomysql",
    username=settings.db_user,
    password=settings.db_password,
    host=settings.db_host,
    port=int(settings.db_port),
    database=settings.db_name,
)

engine = create_async_engine(DATABASE_URL)
AsyncSessionLocal = async_sessionmaker(engine)
Base = declarative_base()


async def init_db(retries: int = 5, delay: int = 5):
    for attempt in range(retries):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            break
        except Exception as e:
            if attempt < retries - 1:
                logger.warning(
                    "Database connection failed. Retrying in %s seconds...", delay
                )
                await asyncio.sleep(delay)
            else:
                logger.error("Database connection failed. Maximum retries reached.")
                raise e


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


# Association table for the many-to-many relationship
user_device_association = Table(
    "user_device_association",
    Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True),
    Column("device_id", Integer, ForeignKey("devices.id"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email = Column(String(255), unique=True, index=True)
    name = Column(String(255), nullable=False)
    password = Column(String(255))
    is_admin = Column(Boolean(), default=False)
    devices: Mapped[list["Device"]] = relationship(
        "Device", secondary=user_device_association, back_populates="users"
    )
    sessions: Mapped[list["RefreshSession"]] = relationship(
        "RefreshSession", back_populates="user", cascade="all, delete-orphan"
    )
    mcp_tokens: Mapped[list["MCPToken"]] = relationship(
        "MCPToken", back_populates="user", cascade="all, delete-orphan"
    )
    ncore_user = Column(String(255), nullable=True)
    ncore_pass = Column(String(255), nullable=True)


class MCPToken(Base):
    __tablename__ = "mcp_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    user: Mapped["User"] = relationship("User", back_populates="mcp_tokens")
    name: Mapped[str] = mapped_column(String(100))
    digest: Mapped[str] = mapped_column(String(64), unique=True)
    prefix: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(tz=timezone.utc)
    )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"
    jti: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    user: Mapped["User"] = relationship("User", back_populates="sessions")
    client_type = Column(String(16), nullable=False, default="browser")
    created_at = Column(DateTime, default=lambda: datetime.now(tz=timezone.utc))
    last_used_at = Column(DateTime, default=lambda: datetime.now(tz=timezone.utc))


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    name = Column(String(255), unique=True)
    token = Column(String(255))
    file_list = Column(JSON, default={})
    instructions = Column(JSON, default=[])
    settings = Column(JSON, default=DEFAULT_DEVICE_SETTINGS)
    updated = Column(DateTime, default=lambda: datetime.now(tz=timezone.utc))
    users: Mapped[list["User"]] = relationship(
        "User", secondary=user_device_association, back_populates="devices"
    )


class Wishlist(Base):
    __tablename__ = "wishlists"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "device_id",
            "imdb_id",
            "torrent_type",
            name="uq_wishlist_user_device_imdb_type",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    imdb_id = Column(String(16), nullable=False)
    title = Column(String(500), nullable=False)
    torrent_type = Column(String(32), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(tz=timezone.utc))
    user: Mapped["User"] = relationship("User")
    device: Mapped["Device"] = relationship("Device")


class WishlistScan(Base):
    """Last finished wishlist availability scan, one row per scope.

    ``scope`` is ``"all"`` for the scheduled scan that covers every user, and
    ``"user:<id>"`` for a scan a user started manually. Rows are upserted, so
    the table only ever holds the most recent run per scope.
    """

    __tablename__ = "wishlist_scans"
    scope: Mapped[str] = mapped_column(String(32), primary_key=True)
    trigger = Column(String(16), nullable=False)
    ran_at = Column(DateTime, nullable=False)

    @staticmethod
    def scope_for(user_id: int | None) -> str:
        return "all" if user_id is None else f"user:{user_id}"
