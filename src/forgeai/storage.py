"""Local transaction log and content-addressed undo preconditions."""

import json
import os
import sqlite3
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from .changes import current
from .config import DATA, Blocked, Failure, clean, linked
from .workspace import digest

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
        if folder.resolve().is_relative_to(root) or root.is_relative_to(
            folder.resolve()
        ):
            raise Blocked("Private state must be outside the workspace.")
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        file = folder / "history.sqlite3"
        if linked(folder) or any(
            os.path.lexists(item)
            and (linked(item) or not item.is_file() or item.stat().st_nlink != 1)
            for item in (
                file,
                *(folder / (file.name + ext) for ext in ("-journal", "-wal", "-shm")),
            )
        ):
            raise Blocked("Unsafe history location.")
        if os.name != "nt":
            folder.chmod(0o700)
        self.root = os.path.normcase(str(root))
        lock = folder / (sha256(self.root.encode()).hexdigest() + ".lock")
        if os.path.lexists(lock) and (
            linked(lock) or not lock.is_file() or lock.stat().st_nlink != 1
        ):
            raise Blocked("Invalid workspace lock.")
        self.lock = lock.open("a+b")
        try:
            if os.name == "nt":
                import msvcrt

                self.lock.seek(0)
                msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close()
            raise Blocked("Another ForgeAI process owns this workspace.") from None
        try:
            self.db = sqlite3.connect(file, timeout=2)
            self.migrate()
        except BaseException:
            if hasattr(self, "db"):
                self.db.close()
            self.lock.close()
            raise

    def migrate(self):
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.execute("PRAGMA secure_delete=ON")
        if self.db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
            raise Blocked("Unsupported history version.")
        self.db.executescript(
            "BEGIN IMMEDIATE;" + SCHEMA + "PRAGMA user_version=1; COMMIT;"
        )
        self.sid = None

    def close(self):
        self.db.close()
        self.lock.close()

    def prepare(self, repo, days):
        """Recover intent records, never retry commands or perform file writes."""
        if os.path.normcase(str(repo.root)) != self.root:
            raise Blocked("Workspace mismatch.")
        pending = self.db.execute(
            """SELECT c.* FROM checkpoints c JOIN sessions s ON s.id=c.session_id
          WHERE workspace=? AND c.status IN ('pending','restoring')""",
            (self.root,),
        ).fetchall()
        for row in pending:
            try:
                observed = digest(current(repo, row["relative_path"]))
                state = "conflict"
                if observed == row["after_hash"]:
                    state = "applied"
                elif observed == row["before_hash"]:
                    state = (
                        "restored" if row["status"] == "restoring" else "not_applied"
                    )
            except (OSError, Failure):
                state = "conflict"
            self.mark(row["id"], state)
        cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        with self.db:
            self.db.execute(
                """UPDATE sessions SET status='UNKNOWN',updated_at=?
                WHERE workspace=? AND status NOT IN ('COMPLETED','BLOCKED','CANCELLED','FAILED','UNKNOWN')""",
                (now(), self.root),
            )
            self.db.execute(
                """DELETE FROM sessions WHERE workspace=? AND updated_at<?
               AND status!='UNKNOWN' AND NOT EXISTS(SELECT 1 FROM checkpoints c
               WHERE c.session_id=sessions.id AND c.status='conflict')""",
                (self.root, cutoff),
            )

    def sessions(self):
        return self.db.execute(
            """SELECT id,model,mode,status,updated_at FROM sessions
          WHERE workspace=? ORDER BY updated_at DESC LIMIT 100""",
            (self.root,),
        ).fetchall()

    def details(self, sid):
        row = self.db.execute(
            "SELECT id,model,mode,status,updated_at FROM sessions WHERE id=? AND workspace=?",
            (sid, self.root),
        ).fetchone()
        if not row:
            raise Blocked("Session not found in this workspace.")
        return row

    def summary(self, sid):
        row = self.details(sid)
        lines = [row["status"] + "; no actions replayed."]
        if row["status"] == "UNKNOWN":
            lines.append(
                "Interrupted: inspect files and processes; command outcomes are unknown."
            )
        try:
            for event in self.db.execute(
                """SELECT kind,payload_json FROM events WHERE session_id=?
              AND kind IN ('task','answer','plan','step','result') ORDER BY sequence LIMIT 40""",
                (sid,),
            ):
                payload = json.loads(event["payload_json"])
                if not isinstance(payload, (dict, list)):
                    raise TypeError
                lines.append(
                    event["kind"] + ": " + json.dumps(payload, ensure_ascii=False)[:600]
                )
        except (TypeError, ValueError):
            raise Failure("Invalid session history. Do not replay actions.") from None
        for cp in self.db.execute(
            "SELECT id,relative_path,status FROM checkpoints WHERE session_id=?", (sid,)
        ):
            lines.append(f"checkpoint {cp['id']} {cp['relative_path']} {cp['status']}")
        return clean("\n".join(lines))

    def delete(self, sid, approve):
        self.summary(sid)
        if not approve(
            "Permanently delete local history and undo snapshots for " + sid + "?"
        ):
            raise Blocked("Deletion declined.")
        with self.db:
            self.db.execute(
                "DELETE FROM sessions WHERE id=? AND workspace=?", (sid, self.root)
            )

    def start(self, model, mode):
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        self.sid = f"{stamp}-{uuid4().hex[:8]}"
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
