import re
import sqlite3
from contextlib import closing

import pytest

from forgeai.config import Blocked, Failure
from forgeai.storage import Store
from forgeai.workspace import digest


def test_migrate_lock_and_resume(repo, tmp_path):
    folder = tmp_path / "history"
    with closing(Store(repo.root, folder)) as s:
        assert s.db.execute("PRAGMA user_version").fetchone()[0] == 1
        with pytest.raises(Blocked):
            Store(repo.root, folder)
        sid = s.start("mock", "build")
        s.event("task", {"text": "do work"})
        s.event("request", {"name": "run_tests"}, "id1", "EXECUTING")
        with pytest.raises(sqlite3.IntegrityError):
            s.event("request", {}, "id1")
        key = s.snapshot("a", None, digest(b"mine"), None)
        (repo.root / "a").write_bytes(b"mine")
    with closing(Store(repo.root, folder)) as s:
        s.prepare(repo, 30)
        info = s.summary(sid)
        assert "UNKNOWN" in info and key in info and "applied" in info
        assert len(s.sessions()) == 1 and (repo.root / "a").read_bytes() == b"mine"
        with pytest.raises(Blocked):
            s.delete(sid, lambda _: False)
        s.delete(sid, lambda _: True)
        assert not s.sessions()
        assert not s.db.execute("SELECT * FROM events").fetchall()
        with pytest.raises(Blocked):
            s.checkpoint(key)


def test_retention_and_bad_session(store, repo):
    store.event("task", {"text": "simple"}, status="COMPLETED")
    with store.db:
        store.db.execute("UPDATE events SET payload_json='bad'")
    with pytest.raises(Failure):
        store.summary(store.sid)
    with store.db:
        store.db.execute("UPDATE sessions SET updated_at='2000-01-01'")
    store.prepare(repo, 30)
    assert not store.sessions()


def test_wrong_version_or_workspace(tmp_path, repo):
    folder = tmp_path / "state"
    with closing(Store(repo.root, folder)) as s:
        sid = s.start("mock", "ask")
    other = tmp_path / "other"
    other.mkdir()
    with closing(Store(other, folder)) as s:
        with pytest.raises(Blocked):
            s.summary(sid)
        s.db.execute("PRAGMA user_version=999")
    with pytest.raises(Blocked):
        Store(repo.root, folder)
    with pytest.raises(Blocked):
        Store(repo.root, repo.root / "private")


def test_readable_session_ids_and_details(repo, tmp_path):
    folder = tmp_path / "history"
    with closing(Store(repo.root, folder)) as s:
        first = s.start("qwen3:1.7b", "ask")
        second = s.start("demo:1", "build")
        assert first != second
        for sid in (first, second):
            assert re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{8}", sid)
        s.event("task", {"text": "hello"}, status="COMPLETED")
        details = s.details(second)
        assert details["id"] == second
        assert details["model"] == "demo:1"
        assert details["mode"] == "build"
        assert details["status"] == "COMPLETED"
        assert details["updated_at"]
        rows = s.sessions()
        assert [row["id"] for row in rows] == [second, first]
        with pytest.raises(Blocked):
            s.details("20260101-000000-deadbeef")
    other = tmp_path / "other"
    other.mkdir()
    with closing(Store(other, folder)) as s, pytest.raises(Blocked):
        s.details(first)


def test_default_session_id_shape_matches_readable_format(store):
    assert re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{8}", store.sid)
    assert store.details(store.sid)["model"] == "mock"
