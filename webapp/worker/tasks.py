from copy import copy
from datetime import datetime, timedelta, timezone

from celery import group
from celery.result import allow_join_result
from cryptography.fernet import Fernet
from ncoreparser import (
    Client,
    NcoreConnectionError,
    NcoreCredentialError,
    ParamSeq,
    ParamSort,
    SearchParamType,
    SearchParamWhere,
)
from sqlalchemy import delete, func, select
from sqlalchemy.orm import joinedload

from service.constant import map_category_path
from service.models.database import (
    Base,
    Device,
    RefreshSession,
    User,
    Wishlist,
    WishlistScan,
)
from service.util.configuration import settings
from service.util.logger import logger
from worker.celery_app import app
from worker.db import SyncSession, engine
from worker.email_service import send_wishlist_status_email

REFRESH_SESSION_INACTIVITY_TIMEOUT = timedelta(days=90)

Base.metadata.create_all(engine)


@app.task(name="worker.tasks.revoke_inactive_sessions")
def revoke_inactive_sessions() -> int:
    cutoff = datetime.now(tz=timezone.utc) - REFRESH_SESSION_INACTIVITY_TIMEOUT
    with SyncSession() as session:
        result = session.connection().execute(
            delete(RefreshSession).where(
                func.coalesce(RefreshSession.last_used_at, RefreshSession.created_at)
                < cutoff
            )
        )
        session.commit()
        revoked_count = result.rowcount

    logger.info("Revoked %d session(s) inactive for over 90 days", revoked_count)
    return revoked_count


def _get_ncore_credential(user: User) -> tuple[str, str]:
    cipher_suite = Fernet(settings.secret_key)
    if user.ncore_user and user.ncore_pass:
        return user.ncore_user, cipher_suite.decrypt(user.ncore_pass.encode()).decode()
    return settings.ncore_username, settings.ncore_password


def _search(user: User, imdb_id: str, torrent_type: str) -> int | None:
    username, password = _get_ncore_credential(user)
    client = Client(timeout=5)
    client.login(username, password)
    result = client.search(
        pattern=imdb_id,
        type=SearchParamType(torrent_type),
        where=SearchParamWhere.IMDB,
        sort_by=ParamSort.SEEDERS,
        sort_order=ParamSeq.DECREASING,
    )
    torrents = result.torrents
    return torrents[0]["id"] if torrents else None


def _download(user: User, torrent_id: int, device: Device) -> None:
    username, password = _get_ncore_credential(user)
    client = Client(timeout=5)
    client.login(username, password)
    torrent = client.get_torrent(torrent_id)
    if torrent is None:
        raise ValueError(f"Torrent {torrent_id} not found")
    file_path = client.download(torrent, settings.torrent_dir, override=True)

    download_path = next(
        value
        for setting_name, value in device.settings.items()
        if setting_name == map_category_path(torrent["type"])
    )

    with SyncSession() as session:
        # Merge into the current queue under a lock shared with the client API.
        # The device loaded before the torrent search can contain a stale queue.
        dev = session.execute(
            select(Device).where(Device.id == device.id).with_for_update()
        ).scalar_one()
        existing_files = copy(dev.file_list)
        existing_files[str(torrent_id)] = {
            "file_path": file_path,
            "downloading_path": download_path,
        }
        dev.file_list = existing_files
        session.commit()


def _record_scan(trigger: str, user_id: int | None = None) -> None:
    """Upsert the last-run marker for this scope, so the UI/CLI can show it."""
    scope = WishlistScan.scope_for(user_id)
    now = datetime.now(tz=timezone.utc)
    with SyncSession() as session:
        scan = session.get(WishlistScan, scope)
        if scan is None:
            session.add(WishlistScan(scope=scope, trigger=trigger, ran_at=now))
        else:
            scan.trigger = trigger
            scan.ran_at = now
        session.commit()


@app.task(name="worker.tasks.try_download_wishlist_item")
def try_download_wishlist_item(item_id: int) -> dict | None:
    with SyncSession() as session:
        item = session.execute(
            select(Wishlist)
            .where(Wishlist.id == item_id)
            .options(joinedload(Wishlist.user), joinedload(Wishlist.device))
        ).scalar_one_or_none()
        if item is None:
            return None
        user = item.user
        device = item.device
        user_email = user.email
        title = item.title
        imdb_id = item.imdb_id
        torrent_type = item.torrent_type
        device_name = device.name

    outcome = {
        "user_email": user_email,
        "title": title,
        "device_name": device_name,
        "torrent_type": torrent_type,
        "found": False,
        "success": False,
    }

    try:
        torrent_id = _search(user, imdb_id, torrent_type)
    except (NcoreCredentialError, NcoreConnectionError):
        logger.exception("Wishlist item %d: search error", item_id)
        return outcome

    if torrent_id is None:
        logger.info("Wishlist item %d: '%s' not found on NCore", item_id, title)
        return outcome

    outcome["found"] = True
    try:
        _download(user, torrent_id, device)
        outcome["success"] = True
    except Exception:
        logger.exception("Wishlist item %d: download error", item_id)
        return outcome

    with SyncSession() as session:
        item = session.get(Wishlist, item_id)
        if item:
            session.delete(item)
            session.commit()

    logger.info(
        "Wishlist item %d: '%s' queued for download to '%s'",
        item_id,
        title,
        device_name,
    )
    return outcome


@app.task(name="worker.tasks.scan_user_wishlist")
def scan_user_wishlist(user_id: int) -> None:
    with SyncSession() as session:
        item_ids = [
            row.id
            for row in session.execute(
                select(Wishlist.id).where(Wishlist.user_id == user_id)
            ).all()
        ]

    logger.info("User %d wishlist scan: %d item(s)", user_id, len(item_ids))

    job = group(try_download_wishlist_item.s(item_id) for item_id in item_ids)
    with allow_join_result():
        outcomes = [o for o in job.apply_async().get() if o]

    _record_scan("manual", user_id=user_id)

    if not outcomes:
        return

    user_email = outcomes[0]["user_email"]
    send_wishlist_status_email(user_email, outcomes)


@app.task(name="worker.tasks.scan_all_wishlist")
def scan_all_wishlist():
    with SyncSession() as session:
        item_ids = [row.id for row in session.execute(select(Wishlist.id)).all()]

    logger.info("Weekly wishlist scan: %d item(s)", len(item_ids))

    job = group(try_download_wishlist_item.s(item_id) for item_id in item_ids)
    with allow_join_result():
        outcomes = job.apply_async().get()

    _record_scan("scheduled")

    user_outcomes: dict[str, list[dict]] = {}
    for outcome in outcomes:
        if outcome:
            user_outcomes.setdefault(outcome["user_email"], []).append(outcome)

    for user_email, outcomes in user_outcomes.items():
        send_wishlist_status_email(user_email, outcomes)
