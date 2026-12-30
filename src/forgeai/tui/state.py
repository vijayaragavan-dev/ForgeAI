"""UI state containers and read-only workspace facts."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..config import clean, linked
from ..ui import MODE_LABELS, StatusInfo, TerminalUI, _short_session

MODE_ORDER = ("ask", "plan", "build")


@dataclass
class UIState:
    """Presentation-only state; never authoritative for engine decisions."""

    info: StatusInfo | None = None
    mode: str = "ask"
    model: str = ""
    version: str = ""
    runtime: str = "unknown"
    capabilities: tuple[str, ...] = ()
    runtime_detail: str = ""
    workspace_display: str = ""
    workspace_root: str | None = None
    workspace_name: str = ""
    branch: str = ""
    git_summary: str = ""
    git_error: str = ""
    git_checked: bool = False
    session: str = ""
    active_session: str = ""
    prior: bool = False
    restored_session: str = ""
    context_budget: int = 0
    verbose: bool = False
    theme: str = "copper"
    task_state: str = "IDLE"
    task_reason: str = ""
    task_started: float | None = None
    task_finished: float | None = None
    task_active: bool = False
    busy: bool = False
    reading: bool = False
    setup_active: bool = False
    stream_active: bool = False
    waiting_approval: bool = False
    has_conversation: bool = False
    plan_steps: list[str] = field(default_factory=list)
    tool_events: list[tuple[str, str, str]] = field(default_factory=list)
    follow: bool = True
    size: tuple[int, int] = (0, 0)

    def apply_info(self, info: StatusInfo) -> None:
        """Refresh presentation fields from a real StatusInfo event."""
        self.info = info
        self.mode = clean(str(info.mode or "ask")).lower() or "ask"
        self.model = clean(str(info.model))
        self.version = clean(str(info.version))
        self.runtime = clean(str(info.runtime or "unknown"))
        self.capabilities = tuple(clean(str(c)) for c in info.capabilities)
        self.runtime_detail = clean(str(info.detail or ""))
        self.workspace_display = clean(str(info.workspace or ""))
        self.session = clean(str(info.session or ""))
        self.prior = bool(info.prior)
        self.context_budget = int(info.context or 0)
        self.verbose = bool(info.verbose)
        self.theme = clean(str(info.theme or "copper"))

    def elapsed_seconds(self) -> float:
        """Real elapsed time for the current or last task, never invented."""
        if self.task_started is None:
            return 0.0
        end = self.task_finished if self.task_finished is not None else time.monotonic()
        return max(0.0, end - self.task_started)

    def is_working(self) -> bool:
        return bool(self.busy or self.task_active)


@dataclass(frozen=True)
class WorkspaceFacts:
    root: str | None
    name: str
    branch: str = ""
    summary: str = ""
    error: str = ""


def _read_branch(root: Path) -> str:
    """Read the checked-out branch from .git/HEAD without invoking Git.

    Presentation metadata only. Linked or non-regular .git entries are ignored
    rather than followed, and oversized/malformed files are rejected.
    """
    git_dir = root / ".git"
    try:
        if linked(git_dir) or not git_dir.is_dir():
            return ""
        head = git_dir / "HEAD"
        if linked(head) or not head.is_file() or head.stat().st_size > 4096:
            return ""
        raw = head.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""
    prefix = "ref: refs/heads/"
    if raw.startswith(prefix):
        return clean(raw[len(prefix) :][:80])
    if raw and all(ch in "0123456789abcdefABCDEF" for ch in raw[:40]):
        return "detached " + clean(raw[:12])
    return ""


def workspace_facts(root: str | None) -> WorkspaceFacts:
    """Read-only workspace facts for the sidebar.

    The UI is not allowed to call the engine's Workspace/git helpers. Only the
    directory name and the branch name from .git/HEAD are read locally; change
    status stays unfabricated and is available through the engine's /diff flow.
    """
    if not root:
        return WorkspaceFacts(
            None,
            "No project",
            summary="General chat; file and command tools disabled",
        )
    path = Path(root)
    name = path.name or str(path)
    branch = _read_branch(path)
    git_dir = path / ".git"
    try:
        is_git = git_dir.is_dir() and not linked(git_dir)
    except OSError:
        is_git = False
    if not is_git:
        return WorkspaceFacts(str(path), name, summary="unavailable")
    return WorkspaceFacts(
        str(path),
        name,
        branch=branch,
        summary="use /diff",
    )


def short_session(sid: str, width: int = 40) -> str:
    value = clean(str(sid or ""))
    if not value:
        return "none"
    if len(value) <= 16 or width >= 40:
        return value
    return _short_session(value, 40)


def friendly_time(value) -> str:
    return TerminalUI._friendly_time(value)


def status_rows(info: StatusInfo, theme: str) -> list[tuple[str, str]]:
    runtime = clean(info.runtime)
    if info.detail:
        runtime += f" - {clean(info.detail)}"
    caps = ", ".join(clean(c) for c in info.capabilities) or "none"
    mode = clean(info.mode)
    label = MODE_LABELS.get(mode, "mode")
    rows = [
        ("Workspace", clean(str(info.workspace))),
        ("Mode", f"{mode} ({label})"),
        ("Model", clean(info.model)),
        ("Runtime", runtime),
        ("Capabilities", caps),
        ("Endpoint", "http://127.0.0.1:11434 (cloud disabled, local-only)"),
        ("Prior context", "active (recent task or /resume)" if info.prior else "none"),
    ]
    if info.session:
        rows.append(("Session", clean(info.session)))
    if info.context:
        rows.append(("Context window", f"{info.context} tokens (configured budget)"))
    rows.append(
        ("Display", f"{clean(theme)} | verbose: {'on' if info.verbose else 'off'}")
    )
    if info.last_task:
        rows.append(("Last task", clean(info.last_task)))
    return rows


def display_path(path: str, home: str | None = None) -> str:
    """Do not leak the user's home directory in welcome/sidebar displays."""
    text = clean(str(path or ""))
    base = os.path.expanduser("~") if home is None else home
    if base and text.lower().startswith(base.lower()):
        tail = text[len(base) :]
        return "~" + tail
    return text
