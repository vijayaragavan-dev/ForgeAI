"""Diff before approval, compare again before replacement."""

import difflib
import json
import os
import stat
import tempfile
from pathlib import Path

from .config import Blocked
from .workspace import CAP, digest, text


def current(repo, name):
    file = repo.path(name, missing=True)
    return repo.read(name) if file.exists() else None


def encoded(before, content):
    if before:
        if b"\r\n" in before:
            content = content.replace("\r\n", "\n").replace("\n", "\r\n")
        if before.startswith(b"\xef\xbb\xbf"):
            return content.encode("utf-8-sig")
    return content.encode()


def preview(name, before, after):
    lines = [
        text(d).splitlines(keepends=True) if d is not None else []
        for d in (before, after)
    ]
    diff = difflib.unified_diff(
        *lines,
        fromfile=name if before is not None else "/dev/null",
        tofile=name if after is not None else "/dev/null",
    )
    return (
        json.dumps({"file": name, "before": digest(before), "after": digest(after)})
        + "\n"
        + "".join(
            line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
            for line in diff
        )
    )


def replace(repo, name, before, after):
    target = repo.path(name, missing=True)
    if after is None:
        if current(repo, name) != before:
            raise Blocked("Undo conflict.")
        target.unlink()
        return
    with tempfile.NamedTemporaryFile(
        "wb", dir=target.parent, prefix=".forge-", suffix=".tmp", delete=False
    ) as stream:
        temp = Path(stream.name)
        try:
            stream.write(after)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if current(repo, name) != before or temp.read_bytes() != after:
            raise Blocked("File changed during write.")
        if before is None:
            os.link(temp, target)  # never replace an unexpected creation
        else:
            temp.chmod(stat.S_IMODE(target.stat().st_mode) & 0o777)
            os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def change(repo, store, name, expected, content, approve, old=None):
    before = current(repo, name)
    if digest(before) != expected:
        raise Blocked("Stale or missing file hash. Read the file again.")
    if old is not None:
        if before is None or text(before).count(old) != 1:
            raise Blocked("Edit must match exactly once.")
        content = text(before).replace(old, content, 1)
    after = encoded(before, content)
    if len(after) > CAP or before == after:
        raise Blocked("Oversize or unchanged write.")
    proposal = preview(name, before, after)
    if not approve(proposal):
        raise Blocked("Write declined.")
    if current(repo, name) != before:
        raise Blocked("File changed after preview.")
    key = store.snapshot(name, digest(before), digest(after), before)
    replace(repo, name, before, after)
    store.mark(key, "applied")
    return key


def undo(repo, store, key, approve):
    row = store.checkpoint(key)
    name = row["relative_path"]
    before = row["snapshot"]
    after = current(repo, name)
    if (
        after is None
        or digest(after) != row["after_hash"]
        or digest(before) != row["before_hash"]
    ):
        raise Blocked("Checkpoint conflict; user changes preserved.")
    if not approve("Undo " + key + "\n" + preview(name, after, before)):
        raise Blocked("Undo declined.")
    store.mark(key, "restoring")
    replace(repo, name, after, before)
    store.mark(key, "restored")
    return name
