from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    for name in (
        "NCORE_USERNAME",
        "NCORE_PASSWORD",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
        "REDIS_HOST",
        "REDIS_PORT",
        "ADMIN_EMAIL",
        "ADMIN_PASSWORD",
        "TMDB_API_KEY",
        "ALLOWED_ORIGINS",
    ):
        monkeypatch.setenv(name, "1234")
    monkeypatch.setenv("SECRET_KEY", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")

    from service.models.database import Base
    from worker import db

    engine = create_engine(f"sqlite:///{tmp_path / 'wishlist.db'}")
    sessions = sessionmaker(bind=engine)
    # tasks creates its tables on import. Keep that operation on the test database.
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(db, "SyncSession", sessions)

    from worker import tasks

    Base.metadata.create_all(engine)
    monkeypatch.setattr(tasks, "SyncSession", sessions)
    client = MagicMock()
    client.get_torrent.side_effect = lambda torrent_id: {
        "id": torrent_id,
        "type": tasks.SearchParamType.HD,
    }
    client.download.side_effect = lambda torrent, *args, **kwargs: (
        f"/test/{torrent['id']}.torrent"
    )
    client.search.return_value = SimpleNamespace(torrents=[{"id": 101}])
    monkeypatch.setattr(tasks, "Client", MagicMock(return_value=client))

    with sessions() as session:
        session.add(tasks.User(id=1, name="Test", email="test@example.invalid"))
        session.add(
            tasks.Device(
                id=1,
                name="Test device",
                file_list={
                    "99": {
                        "file_path": "/test/99.torrent",
                        "downloading_path": "/movies",
                    }
                },
            )
        )
        for item_id in (1, 2):
            session.add(
                tasks.Wishlist(
                    id=item_id,
                    user_id=1,
                    device_id=1,
                    imdb_id=f"tt{item_id:07d}",
                    title=f"Movie {item_id}",
                    torrent_type="hd",
                )
            )
        session.commit()

    yield tasks
    engine.dispose()


@pytest.mark.parametrize("count", [2, 6])
def test_download_preserves_entries_added_after_device_was_loaded(
    worker: ModuleType, count: int
) -> None:
    # All tasks can load the same queue before any torrent search finishes.
    with worker.SyncSession() as session:
        device = session.get(worker.Device, 1)
        user = session.get(worker.User, 1)

    for torrent_id in range(1, count + 1):
        worker._download(user, torrent_id, device)

    with worker.SyncSession() as session:
        queue = session.get(worker.Device, 1).file_list

    assert set(queue) == {"99"} | {str(i) for i in range(1, count + 1)}
    assert all(entry["downloading_path"] == "/movies" for entry in queue.values())


def test_download_does_not_restore_entries_already_collected_by_device(
    worker: ModuleType,
) -> None:
    with worker.SyncSession() as session:
        device = session.get(worker.Device, 1)
        user = session.get(worker.User, 1)

    with worker.SyncSession() as session:
        session.get(worker.Device, 1).file_list = {}
        session.commit()

    worker._download(user, 101, device)

    with worker.SyncSession() as session:
        queue = session.get(worker.Device, 1).file_list

    assert queue == {
        "101": {"file_path": "/test/101.torrent", "downloading_path": "/movies"}
    }


@pytest.mark.parametrize("failure", ["not_found", "download", "queue_write"])
def test_failed_download_keeps_wishlist_item(worker: ModuleType, failure: str) -> None:
    client = worker.Client.return_value
    if failure == "not_found":
        client.search.return_value = SimpleNamespace(torrents=[])
    elif failure == "download":
        client.download.side_effect = OSError("Download failed")
    else:
        with worker.SyncSession() as session:
            session.execute(
                text(
                    "CREATE TRIGGER reject_queue BEFORE UPDATE OF file_list ON devices "
                    "BEGIN SELECT RAISE(FAIL, 'Queue write failed'); END"
                )
            )
            session.commit()

    outcome = worker.try_download_wishlist_item(1)

    assert outcome["success"] is False
    with worker.SyncSession() as session:
        assert session.get(worker.Wishlist, 1) is not None
        assert set(session.get(worker.Device, 1).file_list) == {"99"}


def test_queued_download_removes_only_its_wishlist_item(worker: ModuleType) -> None:
    outcome = worker.try_download_wishlist_item(1)

    assert outcome["success"] is True
    with worker.SyncSession() as session:
        assert session.scalars(select(worker.Wishlist.id)).all() == [2]
        assert set(session.get(worker.Device, 1).file_list) == {"99", "101"}


def test_status_email_reports_queued_downloads(
    worker: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    from worker import email_service

    monkeypatch.setattr(email_service.settings, "smtp_from", "test@example.invalid")
    monkeypatch.setattr(email_service.settings, "smtp_token", "test-token")
    smtp = MagicMock()
    monkeypatch.setattr(email_service.smtplib, "SMTP", smtp)

    outcome = worker.try_download_wishlist_item(1)
    email_service.send_wishlist_status_email("test@example.invalid", [outcome])

    message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    assert message["Subject"] == "CDM Wishlist: 1/1 queued for download"
    html = message.get_body(preferencelist=("html",)).get_content()
    assert "QUEUED" in html
    assert "DOWNLOADED" not in html
