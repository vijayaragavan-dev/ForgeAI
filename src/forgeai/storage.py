"""Local transaction log and content-addressed undo preconditions."""

import json
import os
import sqlite3
from datetime import UTC, datetime
from uuid import uuid4

from .config import DATA, Blocked, linked

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER PRIMARY KEY);
INSERT OR IGNORE INTO schema_version VALUES(1);
CREATE TABLE IF NOT EXISTS sessions(
 id TEXT PRIMARY KEY,workspace TEXT NOT NULL,model TEXT,mode TEXT,status TEXT,
 created_at TEXT,updated_at TEXT);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, session_id TEXT REFERENCES sessions ON DELETE CASCADE,
 sequence INTEGER,kind TEXT,payload_json TEXT,created_at TEXT,call_id TEXT,
 UNIQUE(session_id,sequence), UNIQUE(session_id,call_id));
CREATE TABLE IF NOT EXISTS checkpoints(
 id TEXT PRIMARY KEY,session_id TEXT REFERENCES sessions ON DELETE CASCADE,
 relative_path TEXT,before_hash TEXT,after_hash TEXT,snapshot BLOB,status TEXT);
"""


def now():
    return datetime.now(UTC).isoformat()


class Store:
    def __init__(self, root, folder=DATA):
        if folder.resolve().is_relative_to(root):
            raise Blocked("Private state must be outside the workspace.")
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        file = folder / "history.sqlite3"
        if linked(folder) or (
            os.path.lexists(file)
            and (linked(file) or not file.is_file() or file.stat().st_nlink != 1)
        ):
            raise Blocked("Unsafe history location.")
        if os.name != "nt":
            folder.chmod(0o700)
        self.root = str(root)
        self.db = sqlite3.connect(file, timeout=2)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.execute("PRAGMA secure_delete=ON")
        if self.db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
            self.db.close()
            raise Blocked("Unsupported history version.")
        self.db.executescript(
            "BEGIN IMMEDIATE;" + SCHEMA + "PRAGMA user_version=1; COMMIT;"
        )
        self.sid = None

    def close(self):
        self.db.close()

    def start(self, model, mode):
        self.sid = uuid4().hex
        with self.db:
            self.db.execute(
                "INSERT INTO sessions VALUES(?,?,?,?,?,?,?)",
                (self.sid, self.root, model, mode, "IDLE", now(), now()),
            )
        return self.sid

    def event(self, kind, payload, call_id=None, status=None):
        with self.db:
            self.db.execute(
                "UPDATE sessions SET updated_at=?,status=coalesce(?,status) WHERE id=?",
                (now(), status, self.sid),
            )
            self.db.execute(
                """INSERT INTO events(session_id,sequence,kind,payload_json,created_at,call_id)
                SELECT ?,coalesce(max(sequence),0)+1,?,?,?,? FROM events WHERE session_id=?""",
                (self.sid, kind, json.dumps(payload), now(), call_id, self.sid),
            )

    def snapshot(self, name, before_hash, after_hash, data):
        key = uuid4().hex
        with self.db:
            self.db.execute(
                "INSERT INTO checkpoints VALUES(?,?,?,?,?,?,?)",
                (key, self.sid, name, before_hash, after_hash, data, "pending"),
            )
        return key

    def mark(self, key, status):
        with self.db:
            self.db.execute("UPDATE checkpoints SET status=? WHERE id=?", (status, key))

    def checkpoint(self, key):
        row = self.db.execute(
            """SELECT c.* FROM checkpoints c JOIN sessions s ON c.session_id=s.id
           WHERE c.id=? AND s.workspace=? AND c.status='applied'""",
            (key, self.root),
        ).fetchone()
        if not row:
            raise Blocked("No applied checkpoint in this workspace.")
        return row
