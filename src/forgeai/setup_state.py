"""Private per-user setup and workspace bookkeeping, never inside a workspace."""

import os
from datetime import UTC, datetime
from pathlib import Path

from . import __version__, config
from .config import Blocked, clean, read_private_json, write_private_json

RECENTS_LIMIT = 10


def now():
    return datetime.now(UTC).isoformat()


def setup_complete():
    """Return True only for a valid schema-1 completion record."""
    try:
        payload = read_private_json(config.SETUP_FILE)
    except (Blocked, ValueError, OSError):
        return False
    return bool(
        isinstance(payload, dict)
        and payload.get("schema_version") == 1
        and payload.get("completed") is True
        and isinstance(payload.get("model"), str)
        and payload["model"].strip()
        and len(payload["model"]) <= 120
    )


def mark_setup_complete(settings):
    """Record completion only after the caller's required checks passed."""
    payload = {
        "schema_version": 1,
        "completed": True,
        "app_version": __version__,
        "model": settings.model,
        "completed_at": now(),
    }
    write_private_json(config.SETUP_FILE, payload)
    return payload


def _recent_key(value):
    return os.path.normcase(os.path.normpath(str(value)))


def load_recent_workspaces():
    try:
        payload = read_private_json(config.WORKSPACES_FILE)
    except (Blocked, ValueError, OSError):
        return []
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        return []
    items = payload.get("workspaces")
    if not isinstance(items, list):
        return []
    result = []
    seen = set()
    for item in items:
        if not isinstance(item, str) or not item or len(item) > 4096:
            continue
        if clean(item) != item:
            continue
        key = _recent_key(item)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
        if len(result) >= RECENTS_LIMIT:
            break
    return result


def remember_workspace(root):
    path = Path(root).resolve()
    entries = [
        item
        for item in load_recent_workspaces()
        if _recent_key(item) != _recent_key(path)
    ]
    entries.insert(0, str(path))
    payload = {"schema_version": 1, "workspaces": entries[:RECENTS_LIMIT]}
    try:
        write_private_json(config.WORKSPACES_FILE, payload)
    except (Blocked, OSError, ValueError):
        return False
    return True
