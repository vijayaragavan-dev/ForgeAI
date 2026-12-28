"""Presentation layer for a readable, safe terminal experience.

Nothing in this module grants authority. Approvals still go through the tool
registry's single callback and require the exact confirmation text.
"""

import json
import os
import re
import shutil
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import typer
from platformdirs import user_data_path
from rich import box
from rich.console import Console, Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from . import __version__
from .config import Blocked, clean, linked

MIN_RICH_WIDTH = 40
SIMPLE_WIDTH = 76
LIVE_INTERVAL = 0.08
DIFF_VIEW_LIMIT = 240
DIFF_PAGE_LINES = 120
BRAND_TAGLINE = "Local intelligence. Your control."
BRAND_UNICODE = (
    "╔═╗ ╔═╗ ╦═╗ ╔═╗ ╔═╗ ╔═╗ ╦",
    "╠╣  ║ ║ ╠╦╝ ║ ╦ ║╣  ╠═╣ ║",
    "╚   ╚═╝ ╩╚═ ╚═╝ ╚═╝ ╩ ╩ ╩",
)
BRAND_ASCII = (
    "+===+ +===+ +===+ +===+ +===+ +===+ +===+",
    "| F | | O | | R | | G | | E | | A | | I |",
    "+===+ +===+ +===+ +===+ +===+ +===+ +===+",
)
COMMANDS = (
    "/ask",
    "/plan",
    "/build",
    "/model",
    "/workspace",
    "/status",
    "/sessions",
    "/resume",
    "/forget",
    "/diff",
    "/undo",
    "/clear",
    "/commands",
    "/theme",
    "/verbose",
    "/doctor",
    "/about",
    "/help",
    "/exit",
    "/quit",
)
COMMANDS_WITH_ARGS = {
    "/ask",
    "/plan",
    "/build",
    "/model",
    "/workspace",
    "/resume",
    "/forget",
    "/undo",
    "/theme",
    "/verbose",
}
MAX_HISTORY_BYTES = 1_000_000
HELP_TEXT = """Modes
  /ask, /plan, /build [task]   Switch mode; ask/plan are read-only; optionally run a task
  /build TASK                   Plan, then approve each exact change or command
Conversation
  /status                       Show workspace, mode, model, runtime, context and session
  /model [name:tag]             List installed local models or select one (session-only)
  /workspace [path]             Switch project workspace or continue without a project
  /diff                         Show read-only Git status/diff for visible files
  /clear                        Clear active conversation context (history is kept)
  /commands                     Compact command reference
  /theme [dark|light|plain]     Choose a local color theme (NO_COLOR stays plain)
  /verbose [on|off]             Toggle full diagnostics and verbatim approval payloads
  /doctor                       Re-check local runtime, model and terminal readiness
  /about                        Show version, license and local-only information
  /help                         Show this help
  /exit, /quit                  Leave ForgeAI
Sessions
  /sessions                     List recent sessions in this workspace
  /resume ID [task]             Load session context or continue it as read-only Ask
  /forget ID                    Delete a session and its undo data after confirmation
Build recovery
  /undo ID                      Preview and undo an unchanged checkpoint (Build only)
Keys and display
  Enter sends | Ctrl+J or Esc then Enter inserts a newline
  Up/Down history | Tab completes commands | Ctrl+C cancels | Ctrl+D exits on empty
  Plain fallback input: one line per Enter; Ctrl+C cancels, Ctrl+D exits on empty
  Themes: /theme dark|light|plain; NO_COLOR, FORGEAI_REDUCED_COLOR, FORGEAI_ASCII respected"""
COMMAND_HELP = (
    ("/ask [task]", "switch to read-only Q&A; optionally run a task"),
    ("/plan [task]", "switch to read-only planning; optionally propose steps"),
    ("/build [task]", "switch to approval-gated Build; optionally run a task"),
    ("/status", "show workspace, mode, model, runtime, context and session"),
    ("/model [name:tag]", "list installed models or select one for this session"),
    ("/workspace [path]", "switch project workspace or continue without a project"),
    ("/diff", "read-only Git status or diff for visible workspace files"),
    ("/sessions", "list recent local sessions in this workspace"),
    ("/resume ID [task]", "load session context read-only or continue as Ask"),
    ("/forget ID", "delete one session after exact confirmation"),
    ("/undo ID", "preview and reverse an unchanged checkpoint (Build only)"),
    ("/clear", "clear active context; terminal scrollback and history stay"),
    ("/commands", "compact command reference"),
    ("/theme [dark|light|plain]", "change local display theme; NO_COLOR stays plain"),
    ("/verbose [on|off]", "full tool diagnostics and verbatim approval payloads"),
    ("/doctor", "re-check Ollama, model, workspace and terminal readiness"),
    ("/about", "version, license, tagline and local-only details"),
    ("/help", "full help with modes, sessions and keys"),
    ("/exit, /quit", "leave ForgeAI safely"),
)
READ_TOOLS = {"list_files", "read_file", "search_code", "git_status", "git_diff"}
MODE_LABELS = {
    "ask": "read-only",
    "plan": "read-only plan",
    "build": "approvals required",
}
MODE_DESCRIPTIONS = {
    "ask": "Ask: read-only questions and workspace reads. No file edits or commands.",
    "plan": "Plan: read-only numbered planning. No file edits or commands.",
    "build": (
        "Build: a plan and every exact file change or command require separate "
        "explicit approval."
    ),
}
TOOL_STATUSES = {"ok": "green", "error": "red", "denied": "yellow", "timeout": "red"}
UI_STATUSES = (
    "Pending",
    "Running",
    "Completed",
    "Failed",
    "Rejected",
    "Cancelled",
    "Blocked",
)
PALETTES = {
    "dark": {
        "brand": "bold bright_cyan",
        "accent": "bold cyan",
        "muted": "#a8b6c8",
        "user": "bold bright_blue",
        "assistant": "bold bright_magenta",
        "success": "bold green",
        "warning": "bold yellow",
        "error": "bold red",
        "added": "green",
        "removed": "red",
        "hunk": "cyan",
        "border": "cyan",
        "code_theme": "ansi_dark",
    },
    "light": {
        "brand": "bold blue",
        "accent": "bold blue",
        "muted": "#445264",
        "user": "bold blue",
        "assistant": "bold magenta",
        "success": "bold green",
        "warning": "bold dark_orange3",
        "error": "bold red",
        "added": "green",
        "removed": "red",
        "hunk": "blue",
        "border": "blue",
        "code_theme": "ansi_light",
    },
}
LEXERS = {
    ".py": "python",
    ".pyw": "python",
    ".json": "json",
    ".jsonc": "json",
    ".toml": "toml",
    ".md": "markdown",
    ".markdown": "markdown",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".ps1": "powershell",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "jsx",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "scss",
    ".sql": "sql",
    ".xml": "xml",
    ".ini": "ini",
    ".cfg": "ini",
    ".rs": "rust",
    ".go": "go",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".txt": "text",
    ".diff": "diff",
    ".patch": "diff",
}


@dataclass(frozen=True)
class StatusInfo:
    version: str
    workspace: str
    mode: str
    model: str
    runtime: str
    capabilities: tuple[str, ...] = ()
    detail: str = ""
    prior: bool = False
    session: str = ""
    context: int = 0
    theme: str = "dark"
    verbose: bool = False
    last_task: str = ""


def format_size(size):
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1000 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1000
    return f"{size} B"


def _format_elapsed(seconds):
    seconds = max(0.0, float(seconds))
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes}m {rest:02d}s"


def _env_flag(name):
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def _default_theme():
    value = os.environ.get("FORGEAI_THEME", "").strip().lower()
    if value in ("dark", "light"):
        return value
    background = os.environ.get("COLORFGBG", "").split(";")[-1].strip()
    return "light" if background in ("7", "15") else "dark"


def _supports_unicode(stream):
    if _env_flag("FORGEAI_ASCII"):
        return False
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        "╔═╗║─│◆•".encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


def _short_session(sid, width=100):
    sid = clean(str(sid or ""))
    if not sid or len(sid) <= 12 or width >= 100:
        return sid
    return "…" + sid[-8:]


def _lexer_for_path(path):
    name = Path(clean(str(path or ""))).name.lower()
    if name in ("dockerfile", "containerfile"):
        return "docker"
    suffix = Path(name).suffix.lower()
    return LEXERS.get(suffix, "text")


def _highlight_rows(lines, path, theme):
    """Highlight one visible slice per hunk. Never drop or rewrite source text."""
    source = [line.text.expandtabs(4) for line in lines]
    content = "\n".join(source)
    if content.strip() and len(content) <= 32_768 and _lexer_for_path(path) != "text":
        try:
            syntax = Syntax(
                content, _lexer_for_path(path), theme=theme, background_color="default"
            )
            rows = syntax.highlight(content).split("\n", allow_blank=True)
            if len(rows) >= len(source) and all(
                rows[i].plain == text for i, text in enumerate(source)
            ):
                return rows[: len(source)]
        except Exception:  # noqa: BLE001 - fall back to a literal preview
            return [Text(text) for text in source]
    return [Text(text) for text in source]


def format_metrics(report):
    parts = []
    elapsed_raw = getattr(report, "elapsed", None)
    elapsed = float(elapsed_raw or 0.0)
    if elapsed_raw is not None and elapsed >= 0:
        parts.append(f"elapsed {_format_elapsed(elapsed)}")
    generated = prompt = 0
    duration_ns = timed_tokens = 0
    for usage in getattr(report, "usage", ()) or ():
        if not isinstance(usage, dict):
            continue
        count = usage.get("eval_count")
        if isinstance(count, int) and count > 0:
            generated += count
        prompt_count = usage.get("prompt_eval_count")
        if isinstance(prompt_count, int) and prompt_count > 0:
            prompt += prompt_count
        duration = usage.get("eval_duration")
        if (
            isinstance(count, int)
            and count > 0
            and isinstance(duration, (int, float))
            and duration > 0
        ):
            timed_tokens += count
            duration_ns += duration
    if generated:
        token_text = f"{generated} generated tokens"
        if prompt:
            token_text += f", {prompt} prompt"
        parts.append(token_text)
    if generated and timed_tokens == generated and duration_ns > 0:
        parts.append(f"{generated / (duration_ns / 1_000_000_000):.1f} tok/s")
    results = list(getattr(report, "results", ()) or ())
    if results:
        parts.append(f"{len(results)} tool call{'s' if len(results) != 1 else ''}")
    failures = sum(
        1
        for r in results
        if getattr(r, "status", "") in ("error", "timeout", "denied", "invalid")
    )
    if failures:
        parts.append(f"{failures} tool issue{'s' if failures != 1 else ''}")
    retries = int(getattr(report, "retries", 0) or 0)
    if retries:
        parts.append(f"{retries} retr{'y' if retries == 1 else 'ies'}")
    return ", ".join(parts)


def _outcome_hint(state, reason):
    text = clean(str(reason or "")).lower()
    if state == "COMPLETED":
        return "Review the evidence above and use /diff or /status for current state."
    if "unexpected model protocol" in text:
        return "Use a smaller prompt or another installed model with native tools."
    if state == "CANCELLED":
        return (
            "Interrupted. Inspect files and recorded effects before resuming; "
            "command outcomes may be unknown."
        )
    if "model missing" in text or "no local models" in text:
        return (
            "Run forgeai models, then select an installed model with /model NAME:TAG. "
            "No model is downloaded automatically."
        )
    if "ollama" in text or "native tool" in text or "requires native tool" in text:
        return (
            "Start local Ollama with OLLAMA_NO_CLOUD=1, verify forgeai doctor, "
            "then select a model advertising tools for Build."
        )
    if (
        "generation limit" in text
        or "ended before completion" in text
        or "incomplete" in text
    ):
        return (
            "No partial tool calls were used. Retry with a smaller single-step request."
        )
    if (
        "conflict" in text
        or "changed since approval" in text
        or "changed after preview" in text
    ):
        return "Review /diff and preserve user edits before retrying."
    if "timed out" in text or "timeout" in text or "deadline" in text:
        return "Inspect files and processes before retrying; command outcomes may be unknown."
    if "declined" in text or "rejected" in text:
        return "No changes were applied for the declined action. Adjust scope or retry if intended."
    if (
        "partial" in text
        or "failed" in text
        or "tests" in text
        or "no verified file changes" in text
    ):
        return "Inspect the reported failing output and current files before retrying."
    if "repeated action" in text or "step budget" in text:
        return "Inspect recorded effects with /diff and /sessions; retry with a narrower task."
    return "Inspect the reason above and current files before retrying."


def _actionable_hint(message):
    text = clean(str(message or "")).lower()
    if "another forgeai process" in text or "owns this workspace" in text:
        return "Close the other ForgeAI session using this workspace, then retry."
    if "private state" in text or "private forgeai" in text:
        return (
            "Choose a project folder outside ForgeAI's private state, or continue "
            "without a project for general chat with workspace tools disabled."
        )
    if any(
        marker in text
        for marker in (
            "workspace",
            "user home",
            "project folder",
            "application files",
        )
    ):
        return (
            "Choose a valid project folder with /workspace, or continue without a "
            "project for general chat with workspace tools disabled."
        )
    if (
        "ollama" in text
        or "http " in text
        or "start local" in text
        or "connection" in text
    ):
        return (
            "Start local Ollama with OLLAMA_NO_CLOUD=1 and cloud mode disabled, "
            "then run forgeai doctor. No model download was attempted."
        )
    if "model catalog" in text or "model missing" in text or "no local models" in text:
        return (
            "Run forgeai models to see installed local models, then use /model NAME:TAG. "
            "ForgeAI never downloads a model automatically."
        )
    if (
        "lacks native tools" in text
        or "requires native tool" in text
        or "chat-only" in text
    ):
        return "Use Ask or Plan with this model, or select a model advertising tools with /model."
    if (
        "generation limit" in text
        or "ended before completion" in text
        or "incomplete" in text
    ):
        return "No partial tool calls were used. Retry with a smaller, single-step request."
    if "configuration" in text or "config" in text or "toml" in text:
        return "Check .forgeai.toml and user configuration values; no changes were applied."
    if (
        "invalid tool" in text
        or "invalid plan" in text
        or "unknown or invalid option" in text
    ):
        return (
            "No action was executed. Simplify the request or check the value and retry."
        )
    if (
        "declined" in text
        or "denied" in text
        or "not permitted" in text
        or "read-only" in text
    ):
        return "Nothing was approved for that action. Review scope and use Build only if intended."
    if (
        "conflict" in text
        or "changed since" in text
        or "changed after" in text
        or "stale" in text
    ):
        return "Review current files and /diff before retrying; existing changes were preserved."
    if "exited" in text or "test" in text or "failed" in text or "failure" in text:
        return "Inspect the output and workspace state, fix the cause, then retry once."
    if "timed out" in text or "timeout" in text or "deadline" in text:
        return "The limit stopped it. Inspect files and processes; command outcomes may be unknown."
    if "interactive terminal" in text or "non-tty" in text or "not a terminal" in text:
        return (
            "Run ForgeAI in an interactive terminal for approvals, undo and history "
            "deletion. Ask and Plan work with forgeai run in scripts."
        )
    if "another forgeai process" in text or "owns this workspace" in text:
        return "Close the other ForgeAI session using this workspace, then retry."
    if "context budget" in text:
        return "Use a shorter task or /clear active context before retrying."
    if "history" in text or "sqlite" in text or "locked" in text:
        return "Close another ForgeAI session on this workspace and check local state permissions."
    if "git" in text or "worktree" in text:
        return "Run /diff from a regular Git worktree root with readable files."
    if "interrupt" in text or "cancel" in text:
        return "Inspect recorded effects before resuming; rerun only if safe."
    if (
        "permission" in text
        or "workspace" in text
        or "path" in text
        or "filesystem" in text
    ):
        return "Check workspace paths, permissions and local state outside ForgeAI, then retry."
    return "Review the message above. Inspect /status and /diff before retrying."


def _render_toolbar_text(info, width=None):
    if not isinstance(info, StatusInfo):
        return clean(str(info or ""))
    mode = clean(info.mode).upper() or "ASK"
    model = clean(info.model) or "no model"
    runtime = clean(info.runtime) or "unknown"
    parts = [mode, model, f"local {runtime}"]
    if info.session:
        parts.append(f"session {_short_session(info.session)}")
    if info.prior:
        parts.append("context loaded")
    if info.context:
        parts.append(f"ctx budget {info.context}")
    if info.verbose:
        parts.append("verbose")
    full = " | ".join(parts) + "  ::  Enter send | Ctrl+J newline | /help"
    if width is None or len(full) < width:
        return full
    short = f"{mode} | {model} | local {runtime}"
    if width < len(short) + 10:
        short = f"{mode} | {runtime}"
    for option in (
        f" | #{clean(info.session)[-8:]}" if info.session else "",
        " | verbose" if info.verbose else "",
        " | Enter send | Ctrl+J newline",
    ):
        if len(short + option) + 9 < width:
            short += option
    return (short + " | /help")[: width - 1]


def _parse_unified_diff(text):
    files = []
    current = None
    hunk = None
    old_line = new_line = 0
    git_paths = False

    def new_file():
        item = _DiffFile(path="")
        files.append(item)
        return item

    for raw in text.splitlines():
        line = raw.rstrip("\r")
        if line.startswith("diff --git "):
            current = new_file()
            hunk = None
            git_paths = True
            rest = line[len("diff --git ") :]
            if " b/" in rest:
                old_part, new_part = rest.split(" b/", 1)
                current.old_path = _diff_path(old_part)
                current.new_path = _diff_path("b/" + new_part)
            else:
                current.path = _diff_path(rest)
            current.path = current.new_path or current.old_path or current.path
            continue
        # File content can itself begin with "++ " or "-- ". Once a hunk
        # is open, classify its lines before interpreting any file headers.
        if hunk is None and line.startswith("--- "):
            if current is None:
                current = new_file()
            current.old_path = _diff_path(line[4:], git_paths)
            current.path = current.path or current.old_path
            hunk = None
            continue
        if hunk is None and line.startswith("+++ "):
            if current is None:
                current = new_file()
            current.new_path = _diff_path(line[4:], git_paths)
            if current.new_path:
                current.path = current.new_path
            hunk = None
            continue
        match = re.match(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if match:
            if current is None:
                current = new_file()
            hunk = _DiffHunk(header=line)
            current.hunks.append(hunk)
            old_line, new_line = int(match.group(1)), int(match.group(2))
            continue
        if hunk is not None:
            if line.startswith("+"):
                hunk.lines.append(_DiffLine("+", None, new_line, line[1:]))
                current.added += 1
                new_line += 1
                continue
            if line.startswith("-"):
                hunk.lines.append(_DiffLine("-", old_line, None, line[1:]))
                current.removed += 1
                old_line += 1
                continue
            if line.startswith(" "):
                hunk.lines.append(_DiffLine(" ", old_line, new_line, line[1:]))
                old_line += 1
                new_line += 1
                continue
            if line.startswith("\\"):
                hunk.lines.append(_DiffLine("\\", None, None, line[1:].strip()))
                continue
            if line == "":
                hunk.lines.append(_DiffLine(" ", old_line, new_line, ""))
                old_line += 1
                new_line += 1
                continue
            hunk = None
        if current is not None and (
            line.startswith(("Binary files ", "GIT binary patch"))
        ):
            current.binary = True
    return [f for f in files if f.path or f.hunks or f.binary]


def _diff_path(raw, git_paths=True):
    value = raw.split("\t")[0].strip()
    if value in ("/dev/null", ""):
        return ""
    if git_paths and value.startswith(("a/", "b/")):
        value = value[2:]
    return clean(value)


def _diff_total(files):
    return sum(len(hunk.lines) for item in files for hunk in item.hunks)


def _diff_summary(files):
    if not files:
        return "(no parsed diff)"
    total_added = sum(item.added for item in files)
    total_removed = sum(item.removed for item in files)
    count = len(files)
    return f"{count} file{'s' if count != 1 else ''} changed, +{total_added} -{total_removed}"


@dataclass
class _DiffLine:
    tag: str
    old_no: int | None
    new_no: int | None
    text: str


@dataclass
class _DiffHunk:
    header: str
    lines: list[_DiffLine] = field(default_factory=list)


@dataclass
class _DiffFile:
    path: str
    old_path: str = ""
    new_path: str = ""
    added: int = 0
    removed: int = 0
    binary: bool = False
    hunks: list[_DiffHunk] = field(default_factory=list)


@dataclass
class _Proposal:
    kind: str
    raw: str
    title: str
    path: str = ""
    diff: str = ""
    before: str = ""
    after: str = ""
    steps: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    command: dict = field(default_factory=dict)
    key: str = ""
    identifier: str = ""
    message: str = ""
    warnings: list[str] = field(default_factory=list)


def _default_history_path():
    return user_data_path("ForgeAI", appauthor=False) / "prompt_history"


def _safe_history(path):
    """Return a private append-only FileHistory or a memory-only fallback."""
    from prompt_toolkit.history import FileHistory, InMemoryHistory

    if path is None:
        return InMemoryHistory()

    class SafeFileHistory(FileHistory):
        def load_history_strings(self):
            try:
                if Path(self.filename).stat().st_size > MAX_HISTORY_BYTES:
                    return
                for string in super().load_history_strings():
                    text = clean(string)
                    if text.strip():
                        yield text
            except (OSError, ValueError):
                return

        def store_string(self, string):
            try:
                target = Path(self.filename)
                if os.path.lexists(target) and (
                    linked(target)
                    or not target.is_file()
                    or target.stat().st_nlink != 1
                    or target.stat().st_size >= MAX_HISTORY_BYTES
                ):
                    return
                text = clean(string)
                if not text.strip():
                    return
                stamp = datetime.now()
                payload = b"".join(
                    [f"\n# {stamp}\n".encode()]
                    + [
                        ("+" + line + "\n").encode("utf-8", "replace")
                        for line in text.split("\n")
                    ]
                )
                current = target.stat().st_size if os.path.lexists(target) else 0
                if current + len(payload) > MAX_HISTORY_BYTES:
                    return
                flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW
                descriptor = os.open(target, flags, 0o600)
                with os.fdopen(descriptor, "ab") as stream:
                    stream.write(payload)
            except (OSError, ValueError):
                return

    try:
        target = Path(path)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if linked(target.parent) or not target.parent.is_dir():
            return InMemoryHistory()
        if os.path.lexists(target):
            if (
                linked(target)
                or not target.is_file()
                or target.stat().st_nlink != 1
                or target.stat().st_size > MAX_HISTORY_BYTES
            ):
                return InMemoryHistory()
        else:
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            os.close(descriptor)
        if os.name != "nt":
            target.parent.chmod(0o700)
            target.chmod(0o600)
        return SafeFileHistory(str(target))
    except (OSError, ValueError, Blocked):
        return InMemoryHistory()


def _make_completer():
    from prompt_toolkit.completion import Completer, Completion

    class SlashCompleter(Completer):
        def get_completions(self, document, complete_event):
            text = document.text_before_cursor
            if not text.startswith("/") or "\n" in text or " " in text:
                return
            for command in sorted(COMMANDS):
                if command.startswith(text.lower()):
                    yield Completion(command, start_position=-len(text))

    return SlashCompleter()


class PromptInput:
    """prompt-toolkit input with multiline editing, history and safe keys."""

    def __init__(
        self,
        *,
        plain=False,
        history_path=None,
        input=None,
        output=None,
        status_provider=None,
        theme="dark",
    ):
        from prompt_toolkit import PromptSession
        from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
        from prompt_toolkit.history import DummyHistory
        from prompt_toolkit.key_binding import KeyBindings
        from prompt_toolkit.styles import Style

        self.plain = plain
        self.theme = theme if theme in ("dark", "light") else "dark"
        self.status_provider = status_provider
        keys = KeyBindings()

        @keys.add("c-m")
        def accept(event):
            event.current_buffer.validate_and_handle()

        @keys.add("c-j")
        def newline(event):
            event.current_buffer.insert_text("\n")

        @keys.add("escape", "enter")
        def alt_newline(event):
            event.current_buffer.insert_text("\n")

        @keys.add("tab")
        def complete(event):
            buffer = event.current_buffer
            if buffer.complete_state:
                buffer.complete_next()
                return
            text = buffer.text
            if not text.startswith("/"):
                buffer.insert_text("    ")
                return
            if any(c in text for c in " \n\t\r"):
                return
            matches = [c for c in COMMANDS if c.startswith(text.lower())]
            if not matches:
                return
            if len(matches) == 1:
                completed = matches[0] + (
                    " " if matches[0] in COMMANDS_WITH_ARGS else ""
                )
                buffer.text = completed
                buffer.cursor_position = len(completed)
                return
            prefix = os.path.commonprefix(matches)
            if len(prefix) > len(text):
                buffer.text = prefix
                buffer.cursor_position = len(prefix)
                return
            buffer.start_completion(select_first=False)

        if plain:
            styles = {
                "prompt": "",
                "prompt.ask": "",
                "prompt.plan": "",
                "prompt.build": "",
                "prompt.continuation": "",
                "bottom-toolbar": "",
            }
        else:
            light = self.theme == "light"
            styles = {
                "prompt": "bold ansiblue" if light else "bold ansicyan",
                "prompt.ask": "bold ansigreen",
                "prompt.plan": "bold ansiyellow",
                "prompt.build": "bold ansimagenta",
                "prompt.continuation": "dim",
                "bottom-toolbar": (
                    "fg:#4b5563 bg:#f3f4f6" if light else "fg:#9ca3af bg:#111827"
                ),
            }
        style = Style.from_dict(styles)
        continuation = "… " if not plain and not _env_flag("FORGEAI_ASCII") else "... "

        def make(
            *, multiline, history, completer=None, auto_suggest=None, toolbar=None
        ):
            return PromptSession(
                multiline=multiline,
                key_bindings=keys,
                history=history,
                completer=completer,
                complete_while_typing=False,
                erase_when_done=multiline,
                auto_suggest=auto_suggest,
                style=style,
                prompt_continuation=continuation if multiline else None,
                bottom_toolbar=toolbar,
                input=input,
                output=output,
            )

        self.main = make(
            multiline=True,
            history=_safe_history(history_path),
            completer=_make_completer(),
            auto_suggest=AutoSuggestFromHistory(),
            toolbar=self._toolbar if status_provider is not None else None,
        )
        # No recall of a previous consent, plan edit or model selection.
        self.auxiliary = make(multiline=False, history=DummyHistory())

    def _toolbar(self):
        if self.status_provider is None:
            return ""
        try:
            value = self.status_provider()
        except Exception:  # noqa: BLE001 - a status line must never break input
            return ""
        return clean(str(value or ""))

    def read(self, prompt, *, multiline=False, use_history=True):
        if multiline:
            if self.plain:
                message = prompt
            else:
                label = prompt.strip().split(">", 1)[0].strip().lower()
                style_class = (
                    f"class:prompt.{label}"
                    if label in ("ask", "plan", "build")
                    else "class:prompt"
                )
                message = [(style_class, prompt)]
            return self.main.prompt(message)
        return self.auxiliary.prompt(prompt)


class TerminalUI:
    def __init__(
        self,
        *,
        plain=None,
        console=None,
        stdout=None,
        stdin=None,
        input_func=None,
        history=True,
        history_path=None,
        width=None,
        force_prompt_toolkit=None,
        theme=None,
        verbose=False,
        ascii_only=None,
    ):
        self.stdout = stdout or sys.stdout
        self.stdin = stdin or sys.stdin
        self._stdout_tty = self._tty(self.stdout)
        env_plain = (
            "NO_COLOR" in os.environ
            or os.environ.get("TERM") == "dumb"
            or _env_flag("FORGEAI_REDUCED_COLOR")
        )
        theme_env = os.environ.get("FORGEAI_THEME", "").strip().lower()
        self._console_explicit = console is not None
        self._env_forces_plain = (
            env_plain
            or theme_env == "plain"
            or (not self._stdout_tty and not self._console_explicit)
        )
        if plain is None:
            plain = self._env_forces_plain
        chosen = (theme or theme_env or "").strip().lower()
        self._plain_forbidden = bool(
            self._env_forces_plain or plain or chosen == "plain"
        )
        self.plain = bool(plain) or self._env_forces_plain or chosen == "plain"
        if chosen in ("dark", "light"):
            self.theme = chosen
        else:
            self.theme = _default_theme()
        if console is not None:
            self.console = console
        elif self.plain:
            self.console = Console(
                file=self.stdout,
                no_color=True,
                color_system=None,
                highlight=False,
                markup=False,
                emoji=False,
                soft_wrap=True,
                width=100000,
            )
        else:
            self.console = Console(
                file=self.stdout,
                highlight=False,
                markup=False,
                emoji=False,
                safe_box=True,
                width=width,
            )
        self._width_override = width
        self._input = input_func or input
        self._force_prompt = force_prompt_toolkit
        self._persist_history = history
        self._history_path = (
            Path(history_path) if history_path is not None else _default_history_path()
        )
        self.ascii_only = (
            _env_flag("FORGEAI_ASCII") if ascii_only is None else bool(ascii_only)
        ) or not _supports_unicode(self.stdout)
        self.verbose = bool(verbose)
        self._prompt_input = None
        self._prompt_disabled = False
        self._stream_active = False
        self._stream_buffer = ""
        self._stream_started = 0.0
        self._plain_needs_newline = False
        self._live = None
        self._live_failed = False
        self._last_live = 0.0
        self._planning_shown = False
        self._last_metrics = ""
        self._last_info = None
        self._status_provider = None
        self._cancel_event = threading.Event()

    @staticmethod
    def _tty(stream):
        try:
            return bool(stream.isatty())
        except (AttributeError, ValueError):
            return False

    @property
    def width(self):
        if self._width_override is not None:
            return self._width_override
        if self.plain and not self._console_explicit:
            return max(20, shutil.get_terminal_size().columns)
        return max(20, self.console.width)

    def _palette(self):
        return PALETTES.get(self.theme, PALETTES["dark"])

    def _style(self, name):
        if self.plain:
            return ""
        return self._palette().get(name, "")

    def _out(self, text=""):
        if self.plain:
            typer.echo(clean(text), file=self.stdout)
        else:
            self.console.print(Text(clean(text)))

    def status_line(self, label, detail=""):
        """Print one honest setup/runtime status update without invented values."""
        label = clean(str(label or "")).strip() or "Checking"
        detail = clean(str(detail or "")).strip()
        if self.plain:
            self._out(f"[{label}]" + (f" {detail}" if detail else ""))
            return
        style_name = {
            "Ready": "success",
            "Not installed": "warning",
            "Downloading": "accent",
            "Installing": "accent",
            "Starting": "accent",
            "Waiting for approval": "warning",
            "Failed": "error",
            "Cancelled": "warning",
        }.get(label, "accent")
        self.console.print(
            Text.assemble(
                (f"[{label}]", self._style(style_name)),
                (f" {detail}" if detail else "", ""),
            )
        )

    def onboarding(self, version, title, detail=""):
        """Concise branded setup or recovery heading."""
        version = clean(str(version))
        title = clean(str(title)).strip()
        detail = clean(str(detail)).strip()
        if self.plain:
            self._out(f"ForgeAI {version} | experimental preview | local-only")
            self._out(title)
            if detail:
                self._out(detail)
            return
        body = [Text(title, style="bold")]
        if detail:
            body.append(Text(detail, style=self._style("muted")))
        if self.width >= 56:
            self.console.print(
                Panel(
                    Group(*body),
                    title=f"ForgeAI {version} | experimental preview | local-only",
                    border_style=self._style("border"),
                    box=box.ASCII if self.ascii_only else box.ROUNDED,
                    padding=(0, 1),
                )
            )
        else:
            for line in (
                f"ForgeAI {version} | experimental preview | local-only",
                *body,
            ):
                self.console.print(line if isinstance(line, Text) else Text(line))
        self.console.print()

    def choose(self, title, options, *, intro="", allow_cancel=True):
        """Show a numbered menu of valid choices only; return the selected key.

        Returns ``None`` for explicit cancel, EOF, ``0`` or an empty answer.
        The UI never performs an action; the caller decides what to do.
        """
        normalized = []
        for option in options:
            if isinstance(option, (tuple, list)):
                if len(option) == 3:
                    key, label, detail = option
                elif len(option) == 2:
                    key, label = option
                    detail = ""
                else:
                    continue
            else:
                key, label, detail = option, str(option), ""
            normalized.append((str(key), clean(str(label)), clean(str(detail))))
        if not normalized:
            return None
        title = clean(str(title)).strip()
        intro = clean(str(intro)).strip()
        if self.plain:
            self._out(title)
            if intro:
                self._out(intro)
            for index, (_key, label, detail) in enumerate(normalized, 1):
                self._out(f"  {index}. {label}" + (f" - {detail}" if detail else ""))
        else:
            self.console.print(Text(title, style=self._style("accent")))
            if intro:
                self.console.print(Text(intro, style=self._style("muted")))
            for index, (_key, label, detail) in enumerate(normalized, 1):
                self.console.print(
                    Text.assemble(
                        (f"  {index}. ", self._style("accent")),
                        (label, "bold"),
                        (f" - {detail}" if detail else "", self._style("muted")),
                    )
                )
        prompt = f"Select [1-{len(normalized)}]"
        prompt += " (0 cancels): " if allow_cancel else ": "
        while True:
            try:
                raw = self.read(prompt, multiline=False, use_history=False)
            except EOFError:
                return None
            if raw is None:
                return None
            answer = clean(str(raw)).strip().lower()
            if answer in ("", "0", "cancel", "q"):
                return None
            if answer.isdigit():
                number = int(answer)
                if 1 <= number <= len(normalized):
                    return normalized[number - 1][0]
            if self.plain:
                self._out(
                    f"Enter a number from 1 to {len(normalized)}"
                    + (", or 0 to cancel." if allow_cancel else ".")
                )
            else:
                self.console.print(
                    Text(
                        f"Enter a number from 1 to {len(normalized)}"
                        + (", or 0 to cancel." if allow_cancel else "."),
                        style=self._style("warning"),
                    )
                )

    def confirm(self, question):
        """Ask a clear yes/no consent question; default is No."""
        answer = self.read(
            f"{clean(str(question))} [y/N]: ", multiline=False, use_history=False
        )
        return clean(str(answer or "")).strip().lower() in ("y", "yes")

    def ask_path(self, prompt):
        """Read one path verbatim (outer whitespace trimmed, spaces preserved)."""
        answer = self.read(prompt, multiline=False, use_history=False)
        return clean(str(answer or "")).strip()

    def diagnostics(self, lines):
        """Render read-only diagnostic lines."""
        if self.plain:
            self._out("Diagnostics")
            for line in lines:
                self._out(f"  {clean(str(line))}")
            return
        self.console.print(Text("Diagnostics", style=self._style("accent")))
        for line in lines:
            self.console.print(
                Text(f"  {clean(str(line))}", style=self._style("muted"))
            )
        self.console.print()

    def _can_prompt(self):
        if self._force_prompt is not None:
            return bool(self._force_prompt)
        return (
            self._tty(self.stdin)
            and self._tty(self.stdout)
            and os.environ.get("TERM") != "dumb"
        )

    def _reset_prompt_input(self):
        self._prompt_input = None
        if self._force_prompt is None:
            self._prompt_disabled = False

    def set_theme(self, name):
        """Switch display theme. NO_COLOR, reduced color and non-TTY stay plain."""
        requested = clean(str(name or "")).strip().lower()
        if requested not in ("dark", "light", "plain"):
            return (
                False,
                f"Usage: /theme dark|light|plain (current: {'plain' if self.plain else self.theme}).",
            )
        if requested == "plain":
            self.plain = True
            if not self._console_explicit:
                self.console = Console(
                    file=self.stdout,
                    no_color=True,
                    color_system=None,
                    highlight=False,
                    markup=False,
                    emoji=False,
                    soft_wrap=True,
                    width=100000,
                )
            self._reset_prompt_input()
            return (
                True,
                "Theme: plain (no color; status is always shown by text labels).",
            )
        if self._plain_forbidden:
            return (
                False,
                (
                    "Theme unchanged: plain mode is active because of --no-color, color=false, "
                    "NO_COLOR, FORGEAI_REDUCED_COLOR, FORGEAI_THEME=plain, TERM=dumb "
                    "or non-TTY output."
                ),
            )
        self.plain = False
        self.theme = requested
        if not self._console_explicit:
            self.console = Console(
                file=self.stdout,
                highlight=False,
                markup=False,
                emoji=False,
                safe_box=True,
                width=self._width_override,
            )
        self._reset_prompt_input()
        return True, f"Theme: {requested} (local colors; status labels stay explicit)."

    def set_verbose(self, enabled):
        self.verbose = bool(enabled)
        return self.verbose

    def cancel(self):
        """Request cancellation at the next model/tool checkpoint."""
        self._cancel_event.set()

    def cancelled(self):
        return self._cancel_event.is_set()

    def reset_cancel(self):
        self._cancel_event.clear()

    @property
    def last_metrics(self):
        return self._last_metrics

    def set_status_provider(self, provider):
        self._status_provider = provider

    def _toolbar_text(self):
        if self._status_provider is not None:
            try:
                info = self._status_provider()
            except Exception:  # noqa: BLE001 - toolbar never breaks the prompt
                info = None
            if info is not None:
                return _render_toolbar_text(
                    info, self.width if self._stdout_tty else None
                )
        if self._last_info is not None:
            return _render_toolbar_text(self._last_info)
        return "ASK | /help for commands | Enter sends | Ctrl+J newline"

    def _ensure_prompt_input(self):
        if self._prompt_disabled:
            return None
        if self._prompt_input is None:
            if not self._can_prompt():
                self._prompt_disabled = True
                return None
            try:
                self._prompt_input = PromptInput(
                    plain=self.plain,
                    history_path=(
                        self._history_path if self._persist_history else None
                    ),
                    status_provider=self._toolbar_text,
                    theme=self.theme,
                )
            except Exception:  # noqa: BLE001 - unsupported console drivers vary by OS
                self._prompt_disabled = True
                return None
        return self._prompt_input

    def read(self, prompt, *, multiline=False, use_history=True):
        prompt_input = self._ensure_prompt_input()
        if prompt_input is None:
            return self._input(prompt)
        try:
            return prompt_input.read(
                prompt, multiline=multiline, use_history=use_history
            )
        except OSError:
            self._prompt_disabled = True
            return self._input(prompt)

    def begin_task(self):
        self.end_stream()
        self._planning_shown = False
        self._live_failed = False
        self._last_metrics = ""
        self._cancel_event.clear()

    def _markdown(self, text):
        try:
            return Markdown(
                text,
                code_theme=self._palette()["code_theme"],
                hyperlinks=False,
            )
        except Exception:  # noqa: BLE001 - presentation fallback must stay readable
            return Text(text)

    def _stream_label(self, partial=False):
        return (
            "Assistant (unverified, partial)" if partial else "Assistant (unverified)"
        )

    def _stream_renderable(self, partial=False):
        label = Text(self._stream_label(partial), style=self._style("assistant"))
        if self._stream_started:
            elapsed = time.monotonic() - self._stream_started
            label.append(f"  {_format_elapsed(elapsed)}", style=self._style("muted"))
        return Group(label, self._markdown(self._stream_buffer))

    def _stop_live(self):
        live, self._live = self._live, None
        if live is not None:
            try:
                live.stop()
            except Exception:  # noqa: BLE001 - presentation must not fail a task
                return

    def stream(self, chunk):
        text = clean(chunk)
        if not text:
            return
        if self.plain:
            if not self._stream_active:
                self._stream_active = True
                typer.echo("Assistant (unverified):", file=self.stdout)
            typer.echo(text, nl=False, file=self.stdout)
            self._plain_needs_newline = not text.endswith("\n")
            return
        if not self._stream_active:
            self._stream_active = True
            self._stream_buffer = ""
            self._last_live = 0.0
            self._stream_started = time.monotonic()
        self._stream_buffer += text
        self._refresh_live()

    def _refresh_live(self, activity=None):
        # Render only when there is new information, never on a background timer.
        if (
            not self._live_failed
            and self.console.is_terminal
            and self.width >= MIN_RICH_WIDTH
        ):
            now = time.monotonic()
            try:
                if self._live is None:
                    self._live = Live(
                        activity if activity is not None else self._stream_renderable(),
                        console=self.console,
                        transient=True,
                        auto_refresh=False,
                    )
                    self._live.start(refresh=True)
                    self._last_live = now
                elif activity is None and now - self._last_live >= LIVE_INTERVAL:
                    self._live.update(self._stream_renderable(), refresh=True)
                    self._last_live = now
            except Exception:  # noqa: BLE001 - fall back to final rendered output
                self._stop_live()
                self._live_failed = True

    def end_stream(self, cancelled=False):
        if self.plain:
            if self._stream_active and cancelled:
                if self._plain_needs_newline:
                    typer.echo("", file=self.stdout)
                typer.echo("[response interrupted]", file=self.stdout)
            elif self._stream_active and self._plain_needs_newline:
                typer.echo("", file=self.stdout)
            self._stream_active = False
            self._plain_needs_newline = False
            return
        self._stop_live()
        text, self._stream_buffer = self._stream_buffer, ""
        active, self._stream_active = self._stream_active, False
        if not active or not text:
            return
        label = self._stream_label(cancelled)
        self.console.print(
            Group(Text(label, style=self._style("assistant")), self._markdown(text))
        )
        self.console.print()

    def state(self, state, reason=""):
        if state == "EXECUTING" and not self.plain:
            self._refresh_live(
                Text("Working locally...  Ctrl+C cancels", style=self._style("muted"))
            )
            return
        if not self._stream_active:
            self._stop_live()
        if state == "PLANNING" and not self._planning_shown:
            self._planning_shown = True
            self._activity("Planning locally...")
        elif state == "VERIFYING":
            self._activity("Verifying local evidence...")

    def _activity(self, text):
        if self.plain:
            self._out(text)
        else:
            self.console.print(Text(clean(text), style=self._style("muted")))

    @staticmethod
    def _is_plan(text):
        lines = [line for line in text.splitlines() if line.strip()]
        return bool(lines) and all(re.match(r"^\d+\.\s+\S", line) for line in lines)

    @staticmethod
    def _tool_preview(name, status, output):
        lines = output.splitlines()
        if not lines:
            return [], 0, "head"
        if name in READ_TOOLS and status == "ok":
            limit = 12
            return lines[:limit], max(0, len(lines) - limit), "head"
        if len(lines) <= 40:
            return lines, 0, "all"
        if status == "error" or name == "run_tests":
            limit = 30
            return lines[-limit:], max(0, len(lines) - limit), "tail"
        limit = 20
        return lines[:limit], max(0, len(lines) - limit), "head"

    @staticmethod
    def _ui_tool_status(raw):
        value = str(raw or "").strip().lower()
        if value in ("ok", "completed", "complete", "success"):
            return "Completed"
        if value in ("error", "failed", "failure", "timeout"):
            return "Failed"
        if value in ("denied", "rejected"):
            return "Rejected"
        if value in ("invalid", "blocked"):
            return "Blocked"
        if value in ("cancelled", "canceled"):
            return "Cancelled"
        if value == "running":
            return "Running"
        if value in ("pending", "requested"):
            return "Pending"
        return "Blocked"

    def _tool_style_name(self, ui_status):
        return {
            "Completed": "success",
            "Failed": "error",
            "Rejected": "warning",
            "Blocked": "error",
            "Cancelled": "muted",
            "Pending": "warning",
            "Running": "accent",
        }.get(ui_status, "accent")

    def _render_tool_line(self, ui_status, name, detail=""):
        if self.plain:
            self._out(f"{ui_status}: {name}" + (f"  ({detail})" if detail else ""))
        else:
            line = Text()
            line.append(
                f"{ui_status}:", style=self._style(self._tool_style_name(ui_status))
            )
            line.append(" ", style=self._style("muted"))
            line.append(clean(name), style=self._style("accent"))
            if detail:
                line.append(f"  {clean(detail)}", style=self._style("muted"))
            self.console.print(line)

    def tool_event(self, phase, name, result=None):
        phase = str(phase or "").lower()
        name = clean(str(name or "tool"))
        if phase in ("pending", "running", "cancelled"):
            label = {
                "pending": "Pending",
                "running": "Running",
                "cancelled": "Cancelled",
            }[phase]
            self._render_tool_line(label, name)
            return
        if phase != "done" or result is None:
            return
        self.end_stream()
        raw_status = str(getattr(result, "status", "") or "")
        output = clean(str(getattr(result, "output", "") or ""))
        ui_status = self._ui_tool_status(raw_status)
        if raw_status == "denied":
            lowered = output.lower()
            ui_status = "Rejected" if "declin" in lowered else "Blocked"
        detail_parts = []
        exit_code = getattr(result, "exit_code", None)
        if exit_code is not None:
            detail_parts.append(f"exit {exit_code}")
        tests_passed = int(getattr(result, "tests_passed", 0) or 0)
        if tests_passed:
            detail_parts.append(f"tests passed: {tests_passed}")
        if ui_status == "Failed" and raw_status == "timeout":
            detail_parts.append("timed out")
        self._render_tool_line(
            ui_status, getattr(result, "name", name), "  ".join(detail_parts)
        )
        diagnostics = []
        duration = getattr(result, "duration", 0)
        if duration:
            diagnostics.append(f"duration={float(duration):.3f}s")
        path = getattr(result, "path", None)
        if path:
            diagnostics.append(f"path={clean(str(path))}")
        checkpoint = getattr(result, "checkpoint", None)
        if checkpoint:
            diagnostics.append(f"checkpoint={clean(str(checkpoint))}")
        if self.verbose and diagnostics:
            self._render_diagnostics("  ".join(diagnostics))
        if self.verbose:
            lines = output.splitlines()
            limit = 400
            if len(lines) > limit:
                lines = lines[:limit] + [
                    f"... {len(output.splitlines()) - limit} more lines in verbose view"
                ]
            self._render_tool_output(
                lines, 0, "all" if len(output.splitlines()) <= limit else "head"
            )
        else:
            preview, omitted, where = self._tool_preview(
                getattr(result, "name", name), raw_status, output
            )
            self._render_tool_output(preview, omitted, where)

    def _render_diagnostics(self, text):
        if self.plain:
            self._out("  diagnostics: " + clean(text))
        else:
            self.console.print(
                Text("  diagnostics: " + clean(text), style=self._style("muted"))
            )

    def _render_tool_output(self, preview, omitted, where):
        if not preview and not omitted:
            return
        if self.plain:
            if omitted and where == "tail":
                self._out(f"  ... {omitted} earlier lines omitted ...")
            for line in preview:
                self._out("  " + line)
            if omitted and where == "head":
                self._out(f"  ... {omitted} more lines omitted ...")
            return
        if preview and omitted and where == "tail":
            self.console.print(
                Text(
                    f"  ... {omitted} earlier lines omitted ...",
                    style=self._style("muted"),
                )
            )
        if preview:
            self.console.print(Text("\n".join("  " + line for line in preview)))
        if preview and omitted and where == "head":
            self.console.print(
                Text(
                    f"  ... {omitted} more lines omitted ...",
                    style=self._style("muted"),
                )
            )

    def notify(self, message):
        text = clean(message).rstrip("\n")
        self.end_stream()
        if not text.strip():
            return
        if self._is_plan(text):
            self._render_plan(text)
            return
        prefix = re.match(r"^(Requested|Pending|Running|Cancelled):\s*([a-z_]+)$", text)
        if prefix:
            phase = prefix.group(1).lower()
            label = {
                "requested": "Pending",
                "pending": "Pending",
                "running": "Running",
                "cancelled": "Cancelled",
            }[phase]
            self._render_tool_line(label, prefix.group(2))
            return
        match = re.match(
            r"^([a-z_]+): (ok|error|denied|timeout|invalid|pending|running|cancelled|blocked|completed|failed|rejected)\n?(.*)$",
            text,
            re.DOTALL,
        )
        if match:
            name, raw_status, output = match.group(1), match.group(2), match.group(3)
            self.tool_event(
                "done",
                name,
                SimpleNamespace(
                    name=name,
                    status=raw_status,
                    output=output,
                    exit_code=None,
                    tests_passed=0,
                    duration=0,
                    path=None,
                    checkpoint=None,
                ),
            )
            return
        if self.plain:
            self._out(text)
        else:
            style = (
                self._style("warning")
                if text.startswith(("Empty model", "Controller:"))
                else ""
            )
            self.console.print(Text(text, style=style))

    def _render_plan(
        self, text, title="Proposed plan", footer="No changes have been made."
    ):
        steps = [
            match.group(1)
            for line in text.splitlines()
            if (match := re.match(r"^\s*\d+\.\s+(.*)$", line))
        ]
        if not steps:
            steps = [line.strip() for line in text.splitlines() if line.strip()]
        files = self._plan_files(steps)
        planned = ", ".join(files) if files else "none named in the plan steps"
        if self.plain:
            self._out(title)
            for index, step in enumerate(steps, 1):
                self._out(f"{index}. {step}")
            self._out(f"Planned files: {planned}")
            self._out(footer)
            return
        body_parts = [
            Text(title, style=self._style("accent")),
            Text(""),
            Text("\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1))),
            Text(""),
            Text(f"Planned files: {planned}", style=self._style("muted")),
            Text(footer, style=self._style("muted")),
        ]
        body = Group(*body_parts)
        if self.width >= 56:
            self.console.print(
                Panel(
                    body,
                    border_style=self._style("border"),
                    box=box.ASCII if self.ascii_only else box.ROUNDED,
                    padding=(0, 1),
                )
            )
            self.console.print()
        else:
            for part in body_parts:
                self.console.print(part)

    @staticmethod
    def _plan_files(steps):
        pattern = re.compile(
            r"(?<![\w./\\-])(?:[\w.-]+[\\/])*[\w.-]+\.(?:py|pyw|txt|md|toml|json|ya?ml|"
            r"ini|cfg|js|mjs|cjs|jsx|ts|tsx|css|html|htm|sh|bash|ps1|sql|rs|go|java|c|h|cpp)\b"
        )
        found = []
        seen = set()
        for step in steps:
            for match in pattern.findall(clean(str(step))):
                value = match.replace("\\", "/").rstrip(".,;:)")
                while value.startswith("./"):
                    value = value[2:]
                if not value or value.startswith("/") or ".." in Path(value).parts:
                    continue
                key = value.casefold()
                if key not in seen:
                    seen.add(key)
                    found.append(value)
        return found

    def edit_plan(self, steps):
        self.end_stream()
        shown = "\n".join(f"{i}. {clean(str(step))}" for i, step in enumerate(steps, 1))
        self._render_plan(
            shown,
            title="Plan draft",
            footer="Send a replacement below, or keep this draft for the approval step.",
        )
        answer = self.read(
            "Replacement plan (steps separated by |, Enter keeps this draft, "
            "Ctrl+C cancels): ",
            multiline=False,
            use_history=False,
        )
        if not answer:
            return steps
        return [step.strip() for step in answer.split("|")]

    @staticmethod
    def _parse_preview_text(text):
        first, _, rest = text.partition("\n")
        meta = {}
        diff = rest
        if first.startswith("{") and first.endswith("}"):
            try:
                loaded = json.loads(first)
                if isinstance(loaded, dict):
                    meta = loaded
            except (ValueError, TypeError):
                meta = {}
                diff = text
        else:
            diff = text
        return meta, diff

    @staticmethod
    def _parse_proposal(action):
        raw = clean(action).rstrip("\n")
        if raw.startswith("Plan:\n"):
            try:
                steps = json.loads(raw[len("Plan:\n") :])
            except (ValueError, TypeError):
                steps = None
            if isinstance(steps, list) and all(isinstance(s, str) for s in steps):
                files = TerminalUI._plan_files(steps)
                return _Proposal(
                    kind="plan",
                    raw=raw,
                    title="Approve plan",
                    steps=steps,
                    files=files,
                    warnings=[
                        "Approving a plan does not itself edit files or run commands.",
                        "Every later file change or command requires its own exact approval.",
                    ],
                )
        if raw.startswith("Undo "):
            first, _, rest = raw.partition("\n")
            meta, diff = TerminalUI._parse_preview_text(rest)
            name = clean(str(meta.get("file", "")))
            return _Proposal(
                kind="undo",
                raw=raw,
                title="Undo recorded file change",
                path=name,
                diff=diff,
                before=clean(str(meta.get("before") or "")),
                after=clean(str(meta.get("after") or "")),
                key=clean(first[len("Undo ") :].strip()),
                warnings=[
                    "Restores the previous content only if the file still matches the checkpoint.",
                    "A conflict preserves your current file and does not overwrite it.",
                ],
            )
        if raw.startswith("Runs with your privileges"):
            _, _, rest = raw.partition("\n")
            try:
                payload = json.loads(rest)
            except (ValueError, TypeError):
                payload = None
            if isinstance(payload, dict) and isinstance(payload.get("argv"), list):
                return _Proposal(
                    kind="command",
                    raw=raw,
                    title="Run local command",
                    command=payload,
                    warnings=[
                        "Runs a local process with your user privileges.",
                        "May access files outside the workspace and use the network.",
                        "The command, working directory, timeout and script hash are revalidated after approval.",
                    ],
                )
        delete_match = re.match(
            r"^Permanently delete local history and undo snapshots for (.+)\?$", raw
        )
        if delete_match:
            return _Proposal(
                kind="delete",
                raw=raw,
                title="Forget local session",
                identifier=clean(delete_match.group(1)),
                message=raw,
                warnings=[
                    "Permanently deletes this session's local history and undo snapshots.",
                    "Cannot be undone. Workspace files are not changed.",
                ],
            )
        config_match = re.match(r"^Create (.+?) with:\n(.*)$", raw, re.DOTALL)
        if config_match:
            return _Proposal(
                kind="config",
                raw=raw,
                title="Create local configuration",
                path=clean(config_match.group(1)),
                message=clean(config_match.group(2)),
                warnings=[
                    "Creates a new local configuration file; existing files are never overwritten.",
                    "Review the path and content below.",
                ],
            )
        if raw.startswith("Ask local Ollama to download "):
            return _Proposal(
                kind="download",
                raw=raw,
                title="Download model with local Ollama",
                message=raw,
                warnings=[
                    "Uses the network through local Ollama and writes model weights to its model directory.",
                    "ForgeAI will not download models automatically during chat.",
                ],
            )
        first, _, rest = raw.partition("\n")
        if first.startswith("{") and first.endswith("}"):
            try:
                meta = json.loads(first)
            except (ValueError, TypeError):
                meta = None
            if isinstance(meta, dict) and {"file", "before", "after"} <= set(meta):
                name = clean(str(meta.get("file", "")))
                before, after = meta.get("before"), meta.get("after")
                if before is None and after is not None:
                    title = "Create file"
                elif after is None:
                    title = "Delete file"
                else:
                    title = "Modify file"
                diff_text = rest
                if diff_text.startswith(("--- ", "diff --git")):
                    return _Proposal(
                        kind="file",
                        raw=raw,
                        title=title,
                        path=name,
                        diff=diff_text,
                        before=clean(str(before)) if before is not None else "",
                        after=clean(str(after)) if after is not None else "",
                        warnings=[
                            "Changes only this relative workspace file after approval.",
                            "The preview must still match immediately before replacement, or the write aborts.",
                        ],
                    )
        return _Proposal(
            kind="generic",
            raw=raw,
            title="Approve requested action",
            message=raw,
            warnings=["Review this exact request carefully before approving."],
        )

    @staticmethod
    def _approval_diff_summary(proposal):
        if not proposal.diff:
            return ""
        files = _parse_unified_diff(proposal.diff)
        if not files:
            return f"{len(proposal.diff.splitlines())} diff lines"
        return _diff_summary(files)

    def _render_approval_plain(self, proposal, page_start, first):
        diff_lines = proposal.diff.splitlines()
        total = len(diff_lines) if proposal.diff else 0
        end = min(total, page_start + DIFF_PAGE_LINES) if total else 0
        if first:
            typer.echo("\n--- ForgeAI approval request ---", file=self.stdout)
            self._out(f"Action: {proposal.title}")
            if proposal.kind == "plan":
                self._out("Steps (exact approved order):")
                for index, step in enumerate(proposal.steps, 1):
                    self._out(f"  {index}. {clean(step)}")
                self._out(
                    "Planned files: "
                    + (
                        ", ".join(proposal.files)
                        if proposal.files
                        else "none named in steps"
                    )
                )
            if proposal.path:
                self._out(f"Path: {proposal.path}")
            if proposal.kind in ("file", "undo"):
                self._out(f"Before SHA-256: {proposal.before or '(absent)'}")
                self._out(f"After SHA-256: {proposal.after or '(absent)'}")
                if proposal.key:
                    self._out(f"Checkpoint: {proposal.key}")
                self._out(f"Diff: {self._approval_diff_summary(proposal)}")
            if proposal.kind == "command":
                payload = proposal.command
                self._out(
                    "Command argv: "
                    + clean(json.dumps(payload.get("argv", []), ensure_ascii=True))
                )
                self._out(f"Working directory: {clean(str(payload.get('cwd', '')))}")
                self._out(
                    f"Timeout limit: {clean(str(payload.get('timeout', 'default')))} seconds"
                )
                self._out(
                    "Script SHA-256: "
                    + clean(
                        str(payload.get("script_sha256") or "(not a script invocation)")
                    )
                )
            if proposal.kind in ("delete", "config", "download", "generic"):
                self._out(f"Requested action: {proposal.message}")
            for warning in proposal.warnings:
                self._out(f"Warning: {clean(warning)}")
            if self.verbose:
                self._out("Exact callback payload (verbatim):")
                self._out(proposal.raw)
            self._out("Decision options:")
            self._out("  [1] Approve exact action (type yes; 1 asks for confirmation)")
            self._out("  [2] Reject (type no or 2; Enter and other input reject)")
            self._out("  [3] Cancel task (type cancel or 3, or Ctrl+C)")
        if proposal.diff:
            if page_start == 0:
                self._out(f"Full change ({end} of {total} diff lines):")
            else:
                self._out(
                    f"Full change continued (lines {page_start + 1}-{end} of {total}):"
                )
            for line in diff_lines[page_start:end]:
                self._out(line)
        return end, total

    def _render_approval_rich(self, proposal, page_start, first):
        if first:
            self.console.print()
            if self.width >= 32:
                self.console.print(
                    Rule(
                        "Approval required",
                        characters="-" if self.ascii_only else "─",
                        style=self._style("warning"),
                        align="left",
                    )
                )
            else:
                self.console.print(
                    Text("Approval required", style=self._style("warning"))
                )
            self.console.print(Text(proposal.title, style=self._style("accent")))
            if proposal.kind == "plan":
                self.console.print(
                    Text(
                        "Steps (exact approved order; no files changed yet):",
                        style=self._style("muted"),
                    )
                )
                for index, step in enumerate(proposal.steps, 1):
                    self.console.print(
                        Text.assemble(
                            (f"  {index}. ", self._style("accent")), clean(step)
                        )
                    )
                self.console.print(
                    Text(
                        "Planned files: "
                        + (
                            ", ".join(proposal.files)
                            if proposal.files
                            else "none named in steps"
                        ),
                        style=self._style("muted"),
                    )
                )
            if proposal.path:
                self.console.print(
                    Text.assemble(
                        ("Path: ", self._style("muted")),
                        clean(proposal.path),
                    )
                )
            if proposal.kind in ("file", "undo"):
                self.console.print(
                    Text.assemble(
                        ("Before SHA-256: ", self._style("muted")),
                        proposal.before or "(absent)",
                    )
                )
                self.console.print(
                    Text.assemble(
                        ("After SHA-256: ", self._style("muted")),
                        proposal.after or "(absent)",
                    )
                )
                if proposal.key:
                    self.console.print(
                        Text.assemble(
                            ("Checkpoint: ", self._style("muted")), proposal.key
                        )
                    )
                self.console.print(
                    Text.assemble(
                        ("Diff: ", self._style("muted")),
                        self._approval_diff_summary(proposal),
                    )
                )
            if proposal.kind == "command":
                payload = proposal.command
                self.console.print(
                    Text.assemble(
                        ("Command argv: ", self._style("muted")),
                        clean(json.dumps(payload.get("argv", []), ensure_ascii=True)),
                    )
                )
                self.console.print(
                    Text.assemble(
                        ("Working directory: ", self._style("muted")),
                        clean(str(payload.get("cwd", ""))),
                    )
                )
                self.console.print(
                    Text.assemble(
                        ("Timeout limit: ", self._style("muted")),
                        f"{clean(str(payload.get('timeout', 'default')))} seconds",
                    )
                )
                self.console.print(
                    Text.assemble(
                        ("Script SHA-256: ", self._style("muted")),
                        clean(
                            str(
                                payload.get("script_sha256")
                                or "(not a script invocation)"
                            )
                        ),
                    )
                )
            if proposal.kind in ("delete", "config", "download", "generic"):
                self.console.print(
                    Text.assemble(
                        ("Requested action: ", self._style("muted")),
                        proposal.message,
                    )
                )
            for warning in proposal.warnings:
                self.console.print(
                    Text.assemble(
                        ("Warning: ", self._style("warning")),
                        clean(warning),
                    )
                )
            if self.verbose:
                self.console.print(
                    Text(
                        "Exact callback payload (verbatim):", style=self._style("muted")
                    )
                )
                self.console.print(Text(proposal.raw))
            self.console.print(Text("Decision options:", style=self._style("muted")))
            self.console.print(
                Text(
                    "  [1] Approve exact action (type yes; 1 asks for confirmation)\n"
                    "  [2] Reject (type no or 2; Enter and other input reject)\n"
                    "  [3] Cancel task (type cancel or 3, or Ctrl+C)",
                    style=self._style("muted"),
                )
            )
        parsed_diff = _parse_unified_diff(proposal.diff) if proposal.diff else []
        total = (
            _diff_total(parsed_diff)
            if parsed_diff
            else len(proposal.diff.splitlines())
            if proposal.diff
            else 0
        )
        shown = page_start
        if proposal.diff:
            label = (
                f"Full change ({page_start + 1}-{min(total, page_start + DIFF_PAGE_LINES)} of {total}):"
                if total > DIFF_PAGE_LINES
                else f"Full change ({total} diff lines):"
            )
            self.console.print(Text(label, style=self._style("muted")))
            shown, total = self._render_diff_rich(
                proposal.diff, limit=DIFF_PAGE_LINES, start=page_start
            )
            if shown < total:
                self.console.print(
                    Text(
                        f"Diff paused after {shown} of {total} lines; type more for the next page.",
                        style=self._style("muted"),
                    )
                )
            elif page_start > 0:
                self.console.print(
                    Text(
                        f"End of full diff ({total} lines).", style=self._style("muted")
                    )
                )
        return shown, total

    @staticmethod
    def _decision_prompt(remaining=0, has_more=False):
        if has_more:
            return (
                f"Type more to review {remaining} remaining lines before approval "
                "[Enter rejects / 3 cancels]: "
            )
        return "Decision [yes Approve / Enter Reject / 3 Cancel]: "

    def approve(self, action):
        self.end_stream()
        proposal = self._parse_proposal(action)
        page_start = 0
        first = True
        while True:
            if self.plain:
                shown, total = self._render_approval_plain(proposal, page_start, first)
            else:
                shown, total = self._render_approval_rich(proposal, page_start, first)
            has_more = shown < total
            prompt = self._decision_prompt(total - shown if has_more else 0, has_more)
            while True:
                answer = self.read(prompt, multiline=False, use_history=False)
                if answer is None:
                    answer = ""
                if answer in ("more", "m"):
                    if has_more:
                        page_start = shown
                        first = False
                        break
                    self._out("End of diff; decide with yes, no/2, or cancel/3.")
                    continue
                if answer in ("3", "cancel"):
                    raise KeyboardInterrupt
                if has_more and answer in ("yes", "1"):
                    self._out("Review the remaining lines with more before approving.")
                    continue
                if answer == "1":
                    answer = self.read(
                        "Approve this exact action? Type yes: ", use_history=False
                    )
                    if answer in ("3", "cancel"):
                        raise KeyboardInterrupt
                return answer == "yes"

    def _render_diff_rich(self, text, *, limit=None, start=0):
        files = _parse_unified_diff(text)
        if not files:
            lines = text.splitlines()
            total = len(lines)
            end = total if limit is None else min(total, start + limit)
            for index in range(start, end):
                line = lines[index]
                if line.startswith("@@"):
                    style = self._style("hunk")
                elif line.startswith("+"):
                    style = self._style("added")
                elif line.startswith("-"):
                    style = self._style("removed")
                elif line.startswith(("--- ", "+++ ", "diff --git", "index ")):
                    style = self._style("accent")
                else:
                    style = ""
                self.console.print(Text(line, style=style))
            return end, total
        total = _diff_total(files)
        end = total if limit is None else min(total, start + limit)
        theme = self._palette()["code_theme"]
        offset = 0
        for item in files:
            count = sum(len(hunk.lines) for hunk in item.hunks)
            if (count and (offset >= end or offset + count <= start)) or (
                not count and start
            ):
                offset += count
                continue
            label = "Modified"
            if not item.old_path and item.new_path:
                label = "Added"
            elif item.old_path and not item.new_path:
                label = "Deleted"
            self.console.print(
                Text.assemble(
                    (label + " ", self._style("accent")),
                    (item.path or "(unknown file)", "bold"),
                    (f"  +{item.added} -{item.removed}", self._style("muted")),
                )
            )
            if item.binary:
                self.console.print(
                    Text(
                        "  Binary file changed; content not shown.",
                        style=self._style("muted"),
                    )
                )
            for hunk in item.hunks:
                lo, hi = max(0, start - offset), max(0, end - offset)
                offset += len(hunk.lines)
                visible = hunk.lines[lo:hi]
                if not visible:
                    continue
                self.console.print(Text(hunk.header, style=self._style("hunk")))
                codes = _highlight_rows(visible, item.path, theme)
                for line, code in zip(visible, codes, strict=True):
                    if line.tag == "\\":
                        self.console.print(
                            Text(f"       \\ {line.text}", style=self._style("muted"))
                        )
                        continue
                    number = line.old_no if line.tag == "-" else line.new_no
                    style = {"+": "added", "-": "removed"}.get(line.tag, "muted")
                    row = Text.assemble(
                        (f"{number:>4} {line.tag}", self._style(style)), code
                    )
                    self.console.print(row)
        return end, total

    def _status_text(self, info):
        runtime = clean(info.runtime)
        if info.detail:
            runtime += f" - {clean(info.detail)}"
        caps = ", ".join(clean(c) for c in info.capabilities) or "none"
        return runtime, caps

    def _mode_label(self, mode):
        return f"{mode} ({MODE_LABELS.get(mode, 'mode')})"

    def _mode_style(self, mode):
        return {"ask": "success", "plan": "warning", "build": "assistant"}.get(
            mode, "accent"
        )

    def mode_banner(self, mode):
        label = clean(str(mode or "ask")).lower()
        description = MODE_DESCRIPTIONS.get(label, "")
        if self.plain:
            self._out(f"Mode set to {label}.")
            self._out(description)
            self._out("Switching modes never approves actions or weakens permissions.")
            return
        self.console.print()
        if self.width >= 48:
            self.console.print(
                Rule(
                    f"Mode set to {label}  |  {MODE_LABELS.get(label, '')}",
                    characters="-" if self.ascii_only else "─",
                    style=self._style(self._mode_style(label)),
                    align="left",
                )
            )
        else:
            self.console.print(
                Text(
                    f"Mode set to {label} | {MODE_LABELS.get(label, '')}",
                    style=self._style(self._mode_style(label)),
                )
            )
        self.console.print(Text(description, style=self._style("muted")))
        self.console.print(
            Text(
                "Switching modes never approves actions or weakens permissions.",
                style=self._style("muted"),
            )
        )
        self.console.print()

    def _brand_lines(self, width):
        if self.ascii_only:
            if width >= max(len(line) for line in BRAND_ASCII) + 2:
                return BRAND_ASCII
            return ("ForgeAI",)
        if width >= max(len(line) for line in BRAND_UNICODE) + 2:
            return BRAND_UNICODE
        return ("ForgeAI",)

    def welcome(self, info):
        self._last_info = info
        runtime, caps = self._status_text(info)
        workspace = clean(str(info.workspace))
        mode = self._mode_label(info.mode)
        version = clean(info.version)
        if self.plain:
            self._out(f"ForgeAI {version} | experimental preview | local-only")
            self._out(BRAND_TAGLINE)
            self._out(f"Workspace: {workspace}")
            status = f"{mode} | {clean(info.model)} | {runtime}"
            if info.runtime == "ready":
                status += f" [{caps}]"
            if info.prior:
                status += " | prior context loaded"
            self._out(status)
            if info.runtime != "ready":
                self._out(
                    "Next: "
                    + _actionable_hint(
                        info.detail or "local Ollama runtime unavailable"
                    )
                )
            self._out(
                "/help for commands | /commands quick reference | "
                "Enter sends | Ctrl+J newline | Ctrl+C cancels"
            )
            self._out(
                "/exit or Ctrl+D on empty exits | /theme dark|light|plain | /doctor checks local runtime"
            )
            return
        brand = self._brand_lines(self.width)
        for line in brand:
            self.console.print(Text(line, style=self._style("brand")))
        self.console.print(Text(BRAND_TAGLINE, style=self._style("accent")))
        title = Text()
        title.append("ForgeAI ", style=self._style("brand"))
        title.append(version, style=self._style("muted"))
        title.append("  experimental preview  local-only", style=self._style("muted"))
        where = Text()
        where.append("Workspace  ", style=self._style("muted"))
        where.append(workspace)
        line = Text()
        line.append(mode, style="bold")
        line.append("  |  ")
        line.append(clean(info.model), style="bold")
        line.append("  |  ")
        line.append(
            "Ollama " + runtime,
            style=self._style("success")
            if info.runtime == "ready"
            else self._style("warning"),
        )
        if info.runtime == "ready":
            line.append(f"  [{caps}]", style=self._style("muted"))
        if info.prior:
            line.append("  |  prior context loaded", style=self._style("muted"))
        hints = Text(
            "/help for commands | /commands | Enter sends | Ctrl+J newline | "
            "Ctrl+C cancels | /exit exits",
            style=self._style("muted"),
        )
        parts = [title, where, line, hints]
        if info.runtime != "ready":
            parts.append(
                Text(
                    "Next: "
                    + _actionable_hint(
                        info.detail or "local Ollama runtime unavailable"
                    ),
                    style=self._style("warning"),
                )
            )
        body = Group(*parts)
        if self.width >= 56:
            self.console.print(
                Panel(
                    body,
                    border_style=self._style("border"),
                    box=box.ASCII if self.ascii_only else box.ROUNDED,
                    padding=(0, 1),
                )
            )
        else:
            for part in parts:
                self.console.print(part)
        self.console.print()

    def status(self, info):
        self._last_info = info
        runtime, caps = self._status_text(info)
        workspace = clean(str(info.workspace))
        mode = self._mode_label(info.mode)
        model = clean(info.model)
        prior = "active (recent task or /resume)" if info.prior else "none"
        display_theme = "plain" if self.plain else self.theme
        endpoint = "http://127.0.0.1:11434 (cloud disabled, local-only)"
        last_task = clean(info.last_task) or self._last_metrics
        session = clean(info.session)
        if self.plain:
            self._out(f"Workspace: {workspace}")
            self._out(f"Mode: {mode}")
            self._out(f"Model: {model}")
            self._out(f"Runtime: {runtime}")
            self._out(f"Capabilities: {caps}")
            self._out(f"Endpoint: {endpoint}")
            self._out(f"Active prior context: {prior}")
            if session:
                self._out(f"Session: {session}")
            if info.context:
                self._out(f"Context window: {info.context} tokens")
            self._out(
                f"Display: {display_theme} | verbose: {'on' if self.verbose else 'off'}"
            )
            if last_task:
                self._out(f"Last task: {last_task}")
            return
        self.console.print(Text("Status", style=self._style("accent")))
        rows = [
            ("Workspace", workspace, ""),
            ("Mode", mode, ""),
            ("Model", model, ""),
            (
                "Runtime",
                runtime,
                self._style("success")
                if info.runtime == "ready"
                else self._style("warning"),
            ),
            ("Capabilities", caps, ""),
            ("Endpoint", endpoint, ""),
            ("Prior context", prior, ""),
        ]
        if session:
            rows.append(("Session", session, ""))
        if info.context:
            rows.append(("Context window", f"{info.context} tokens", ""))
        rows.append(("Display", display_theme, ""))
        if last_task:
            rows.append(("Last task", last_task, ""))
        if self.width >= 48:
            grid = Table.grid(padding=(0, 2))
            grid.add_column(style=self._style("muted"))
            grid.add_column()
            for label, value, style in rows:
                grid.add_row(label, Text(value, style=style))
            self.console.print(grid)
        else:
            for label, value, style in rows:
                self.console.print(
                    Text.assemble((f"{label}  ", self._style("muted")), (value, style))
                )
        self.console.print(
            Text(
                f"Version {clean(info.version)} | Python "
                f"{sys.version_info.major}.{sys.version_info.minor} | Verbose "
                f"{'on' if self.verbose else 'off'}",
                style=self._style("muted"),
            )
        )
        self.console.print()

    @staticmethod
    def _model_fields(model):
        name = clean(str(getattr(model, "name", "")))
        family = " ".join(
            part
            for part in (
                clean(str(getattr(model, "family", ""))),
                clean(str(getattr(model, "parameters", ""))),
            )
            if part
        )
        caps = ", ".join(clean(str(c)) for c in getattr(model, "capabilities", ()))
        quant = clean(str(getattr(model, "quantization", ""))) or "-"
        return (
            name,
            format_size(getattr(model, "size", 0)),
            quant,
            family or "-",
            caps or "-",
        )

    @staticmethod
    def _model_compat(model):
        caps = tuple(str(c) for c in getattr(model, "capabilities", ()) or ())
        if not caps:
            return "Capabilities not reported; verify before Build."
        if "tools" not in caps:
            return "Chat-only: Build needs tools; Ask and Plan work."
        suffix = " (thinking reported)" if "thinking" in caps else ""
        return f"Native tools advertised{suffix}. Verify Build results."

    def models(self, infos, current):
        if not infos:
            self._out(
                "No local models found. Install a model with Ollama, then run forgeai setup."
            )
            return
        current = clean(str(current))
        rows = [(model, self._model_fields(model)) for model in infos]
        if self.plain:
            self._out("Installed local models (* = current):")
            for index, (model, (name, size, quant, family, caps)) in enumerate(rows, 1):
                mark = "*" if name == current else " "
                compat = self._model_compat(model)
                self._out(
                    f"{index:>2}. {mark} {name} | {size} | {quant} | {family} | {caps} | {compat}"
                )
            self._print_model_footer(infos, current)
            return
        if self.width < SIMPLE_WIDTH:
            self.console.print(
                Text(
                    "Installed local models (* = current)", style=self._style("accent")
                )
            )
            for index, (model, (name, size, quant, family, caps)) in enumerate(rows, 1):
                mark = "*" if name == current else " "
                self.console.print(
                    Text(
                        f"{index:>2}. {mark} {name}",
                        style="bold" if mark == "*" else "",
                    )
                )
                self.console.print(
                    Text(
                        f"    {size} | {quant} | {family} | {caps}",
                        style=self._style("muted"),
                    )
                )
                self.console.print(
                    Text(f"    {self._model_compat(model)}", style=self._style("muted"))
                )
            self._print_model_footer(infos, current)
            self.console.print()
            return
        table = Table(
            title="Installed local models (* = current)",
            title_justify="left",
            box=None,
            header_style="bold",
            pad_edge=False,
        )
        for column in ("", "Model", "Size", "Quant", "Family / params", "Capabilities"):
            table.add_column(column, overflow="fold")
        for index, (_model, (name, size, quant, family, caps)) in enumerate(rows, 1):
            table.add_row(
                f"{index:>2}. {'*' if name == current else ' '}",
                Text(name, style="bold" if name == current else ""),
                Text(size),
                Text(quant),
                Text(family),
                Text(caps),
            )
        self.console.print(table)
        for model, (name, *_rest) in rows:
            if name == current or "tools" not in tuple(
                getattr(model, "capabilities", ()) or ()
            ):
                self.console.print(
                    Text(
                        f"{name}: {self._model_compat(model)}",
                        style=self._style("muted"),
                    )
                )
        self._print_model_footer(infos, current)
        self.console.print()

    def _print_model_footer(self, infos, current):
        names = {clean(str(getattr(model, "name", ""))) for model in infos}
        if current and current not in names:
            message = (
                f"Current model {current} is not in the installed catalog; select an "
                "installed name:tag with /model NAME:TAG."
            )
            if self.plain:
                self._out(message)
            else:
                self.console.print(Text(message, style=self._style("warning")))
        current_model = next(
            (m for m in infos if clean(str(getattr(m, "name", ""))) == current), None
        )
        if current_model is not None and "tools" not in tuple(
            getattr(current_model, "capabilities", ()) or ()
        ):
            message = (
                f"Current model {current} is chat-only: Ask and Plan work; Build needs "
                "an installed model advertising tools."
            )
            if self.plain:
                self._out(message)
            else:
                self.console.print(Text(message, style=self._style("warning")))
        footer = (
            "Selection is session-only. No model is downloaded automatically; "
            "use forgeai setup --download if you explicitly want the guided default download."
        )
        if self.plain:
            self._out(footer)
        else:
            self.console.print(Text(footer, style=self._style("muted")))

    def pick_model(self, infos, current, *, show_list=True):
        if show_list:
            self.models(infos, current)
        if not infos or not self._can_prompt():
            return None
        answer = self.read(
            "Select model number or installed name:tag (Enter keeps current; no download starts): ",
            multiline=False,
            use_history=False,
        )
        value = clean(str(answer or "")).strip()
        if not value:
            return None
        if value.isdecimal():
            index = int(value) - 1 if len(value) <= 10 else -1
            if 0 <= index < len(infos):
                return clean(str(infos[index].name))
            self.error(
                f"Choose a number from 1 to {len(infos)}.",
                hint="Model unchanged; no download was started.",
            )
            return None
        for model in infos:
            name = clean(str(model.name))
            if name.casefold() == value.casefold():
                return name
        self.error(
            f"Model {value} is not installed in the local Ollama catalog.",
            hint="Model unchanged. Install or select an installed name:tag; ForgeAI never downloads automatically.",
        )
        return None

    @staticmethod
    def _friendly_time(value):
        raw = clean(str(value or "")).strip()
        if not raw:
            return ""
        try:
            stamp = datetime.fromisoformat(raw)
            if stamp.tzinfo is not None:
                stamp = stamp.astimezone(UTC)
            return stamp.strftime("%Y-%m-%d %H:%M UTC")
        except ValueError:
            return raw

    def sessions(self, rows, workspace=None):
        if not rows:
            self._out("No sessions in this workspace.")
            return
        entries = [
            (
                clean(str(row["id"])),
                clean(str(row["mode"] or "")),
                clean(str(row["model"] or "")),
                clean(str(row["status"] or "")),
                self._friendly_time(row["updated_at"]),
            )
            for row in rows
        ]
        footer = (
            "Local history only. /resume loads context read-only and never replays "
            "approved actions; /forget deletes one session after exact confirmation."
        )
        if self.plain:
            self._out("Sessions in this workspace, newest first:")
            if workspace:
                self._out(f"Workspace: {clean(str(workspace))}")
            for sid, mode, model, status, updated in entries:
                self._out(f"{sid} | {mode} | {model} | {status} | {updated}")
            self._out(footer)
            return
        if self.width < 92:
            self.console.print(
                Text("Sessions in this workspace", style=self._style("accent"))
            )
            if workspace:
                self.console.print(
                    Text.assemble(
                        ("Workspace  ", self._style("muted")), clean(str(workspace))
                    )
                )
            for sid, mode, model, status, updated in entries:
                line = Text()
                line.append(sid, style="bold")
                line.append(
                    f" | {mode} / {model} | {status} | {updated}",
                    style=self._style("muted"),
                )
                self.console.print(line)
            self.console.print(Text(footer, style=self._style("muted")))
            self.console.print()
            return
        if workspace:
            self.console.print(
                Text.assemble(
                    ("Workspace  ", self._style("muted")), clean(str(workspace))
                )
            )
        table = Table(
            title="Sessions in this workspace",
            title_justify="left",
            box=None,
            header_style="bold",
            pad_edge=False,
        )
        for column in ("Session", "Mode", "Model", "Status", "Updated (UTC)"):
            table.add_column(column, overflow="fold")
        for sid, mode, model, status, updated in entries:
            table.add_row(
                Text(sid), Text(mode), Text(model), Text(status), Text(updated)
            )
        self.console.print(table)
        self.console.print(Text(footer, style=self._style("muted")))
        self.console.print()

    @staticmethod
    def _format_session_summary(summary):
        lines = []
        for raw in clean(str(summary or "")).splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("task: "):
                try:
                    payload = json.loads(line[6:])
                except (ValueError, TypeError):
                    payload = None
                if isinstance(payload, dict) and isinstance(payload.get("text"), str):
                    lines.append("Task: " + payload["text"][:500])
                    continue
            if line.startswith("answer: "):
                try:
                    payload = json.loads(line[8:])
                except (ValueError, TypeError):
                    payload = None
                if isinstance(payload, dict) and isinstance(payload.get("text"), str):
                    lines.append("Answer: " + payload["text"][:500])
                    continue
            if line.startswith("plan: "):
                try:
                    payload = json.loads(line[6:])
                except (ValueError, TypeError):
                    payload = None
                if isinstance(payload, list):
                    steps = "; ".join(
                        f"{index}. {clean(str(step))}"
                        for index, step in enumerate(payload, 1)
                    )
                    lines.append("Plan: " + steps[:600])
                    continue
            if line.startswith("result: "):
                try:
                    payload = json.loads(line[8:])
                except (ValueError, TypeError):
                    payload = None
                if isinstance(payload, dict):
                    lines.append(
                        "Result: "
                        + clean(str(payload.get("name", "tool")))
                        + " "
                        + clean(str(payload.get("status", "")))
                    )
                    continue
            if line.startswith("checkpoint "):
                parts = line.split(" ", 3)
                if len(parts) == 4:
                    lines.append(
                        f"Checkpoint: {clean(parts[1])} {clean(parts[2])} ({clean(parts[3])})"
                    )
                    continue
            if line.startswith("step: "):
                try:
                    payload = json.loads(line[6:])
                except (ValueError, TypeError):
                    payload = None
                if isinstance(payload, dict):
                    lines.append(
                        f"Step {clean(str(payload.get('step', '?')))}: "
                        f"{clean(str(payload.get('status', '')))}"
                    )
                    continue
            lines.append(line[:700])
        return lines

    def session_summary(
        self, sid, summary, *, mode="", model="", status="", workspace=""
    ):
        self.end_stream()
        lines = self._format_session_summary(summary)
        meta_parts = []
        if mode:
            meta_parts.append(clean(str(mode)))
        if model:
            meta_parts.append(clean(str(model)))
        if status:
            meta_parts.append(clean(str(status)))
        meta = " | ".join(meta_parts)
        notice = (
            "No actions, approvals or side effects are replayed from session history."
        )
        if self.plain:
            self._out(f"Session {clean(str(sid))}")
            if meta:
                self._out(f"Details: {meta}")
            if workspace:
                self._out(f"Workspace: {clean(str(workspace))}")
            self._out("Read-only context preview:")
            for line in lines or ["(no recorded context preview)"]:
                self._out("  " + line)
            self._out(notice)
            return
        self.console.print(
            Text(f"Session {clean(str(sid))}", style=self._style("accent"))
        )
        if meta:
            self.console.print(Text(f"Details  {meta}", style=self._style("muted")))
        if workspace:
            self.console.print(Text(f"Workspace  {clean(str(workspace))}"))
        self.console.print(
            Text("Read-only context preview:", style=self._style("muted"))
        )
        if lines:
            self.console.print(Text("\n".join("  " + line for line in lines)))
        else:
            self.console.print(
                Text("  (no recorded context preview)", style=self._style("muted"))
            )
        self.console.print(Text(notice, style=self._style("muted")))
        self.console.print()

    def diff(self, status, output):
        text = clean(output)
        if self.plain:
            self._out(f"Git ({clean(status)}):")
            if not text.strip():
                self._out("(no output)")
                return
            files = _parse_unified_diff(text)
            if files:
                self._out(f"Summary: {_diff_summary(files)}")
            self._out(text)
            return
        self.console.print(Text(f"Git ({clean(status)})", style=self._style("accent")))
        if not text.strip():
            self.console.print(Text("(no output)", style=self._style("muted")))
            self.console.print()
            return
        files = _parse_unified_diff(text)
        if files:
            self.console.print(
                Text(f"Summary  {_diff_summary(files)}", style=self._style("muted"))
            )
        shown, total = self._render_diff_rich(text, limit=DIFF_VIEW_LIMIT)
        if shown < total:
            self.console.print(
                Text(
                    f"... diff truncated after {shown} of {total} lines; "
                    "run git diff in your terminal for the full patch.",
                    style=self._style("muted"),
                )
            )
        self.console.print()

    @staticmethod
    def _changes_line(report):
        applied = []
        command_seen = False
        for result in getattr(report, "results", ()) or ():
            name = str(getattr(result, "name", ""))
            if getattr(result, "exit_code", None) is not None or name in (
                "run_command",
                "run_tests",
            ):
                command_seen = True
            path = getattr(result, "path", None)
            if path and name == "restore_checkpoint" and result.status == "ok":
                applied.append(f"{clean(str(path))} (restored)")
            elif path and getattr(result, "checkpoint", None):
                applied.append(
                    f"{clean(str(path))} (undo {clean(str(result.checkpoint))})"
                )
        if applied:
            return "Recorded file changes: " + "; ".join(applied)
        if command_seen:
            return "No file edits recorded by ForgeAI; commands may have other effects."
        return "No file changes recorded by ForgeAI."

    def evidence(self, report, *, general=False):
        self.end_stream()
        text = clean(report.evidence())
        metrics = format_metrics(report)
        if metrics:
            self._last_metrics = metrics
        state = str(getattr(report, "state", ""))
        changes = (
            "No project: file and command tools were disabled."
            if general
            else self._changes_line(report)
        )
        hint = _outcome_hint(state, getattr(report, "reason", ""))
        if general and state == "COMPLETED":
            hint = (
                "General chat only. Use /workspace to open or create a project; "
                "/help lists commands."
            )
        if self.plain:
            typer.echo("\n" + text, file=self.stdout)
            self._out(f"Changes: {changes}")
            if metrics:
                self._out(f"Metrics: {metrics}")
            self._out(f"Next: {hint}")
            return
        style = {
            "COMPLETED": "success",
            "BLOCKED": "warning",
            "CANCELLED": "warning",
            "FAILED": "error",
        }.get(state, "accent")
        self.console.print()
        if self.width >= 32:
            self.console.print(
                Rule(
                    "Result",
                    style=self._style(style),
                    align="left",
                    characters="-" if self.ascii_only else "─",
                )
            )
        else:
            self.console.print(Text(f"Result: {state}", style=self._style(style)))
        self.console.print(Text(text))
        if not any(
            getattr(result, "path", None) for result in getattr(report, "results", ())
        ):
            self.console.print(
                Text.assemble(("Changes  ", self._style("muted")), changes)
            )
        if metrics:
            self.console.print(
                Text.assemble(("Metrics  ", self._style("muted")), metrics)
            )
        self.console.print(Text.assemble(("Next  ", self._style("muted")), hint))
        self.console.print()

    def help(self):
        if self.plain:
            self._out(HELP_TEXT)
            return
        lines = HELP_TEXT.splitlines()
        for line in lines:
            if not line.startswith(" "):
                self.console.print(Text(line, style=self._style("accent")))
            elif line.lstrip().startswith("/"):
                command, _, rest = line.strip().partition("  ")
                self.console.print(
                    Text.assemble(
                        ("  " + command, "bold"),
                        ("  " + rest.strip() if rest.strip() else "", ""),
                    )
                )
            else:
                self.console.print(Text(line, style=self._style("muted")))
        self.console.print(
            Text(
                "Use /commands for a compact list, /theme dark|light|plain, "
                "/verbose on|off, /doctor for local checks.",
                style=self._style("muted"),
            )
        )
        self.console.print()

    def commands(self):
        if self.plain:
            self._out("Commands (details with /help):")
            for command, description in COMMAND_HELP:
                self._out(f"  {command:<28} {description}")
            return
        self.console.print(
            Text("Commands (details with /help)", style=self._style("accent"))
        )
        for command, description in COMMAND_HELP:
            self.console.print(
                Text.assemble(
                    ("  " + command.ljust(28), self._style("accent")),
                    description,
                )
            )
        self.console.print()

    def session_header(self, sid, mode, model):
        sid = clean(str(sid))
        text = f"Session {sid} | {clean(str(mode))} / {clean(str(model))}"
        if self.plain:
            typer.echo(text, file=self.stdout)
        else:
            self.console.print(Text(text, style=self._style("muted")))

    def user(self, task, mode=""):
        text = clean(str(task))
        header = "You" + (f" ({clean(str(mode))})" if mode else "")
        if self.plain:
            self._out(header + ":")
            for line in text.splitlines() or [""]:
                self._out("  " + line)
            return
        label = Text(header, style=self._style("user"))
        self.console.print(label)
        body = "\n".join("  " + line for line in (text.splitlines() or [""]))
        self.console.print(Text(body))
        self.console.print()

    def info(self, text):
        if self.plain:
            self._out(text)
        else:
            self.console.print(Text(clean(text), style=self._style("accent")))

    def success(self, text):
        if self.plain:
            self._out(text)
        else:
            self.console.print(Text(clean(text), style=self._style("success")))

    def error(self, text, hint=None):
        message = clean(str(text)).strip()
        advice = clean(hint) if hint is not None else _actionable_hint(message)
        if self.plain:
            self._out(f"Error: {message}")
            if advice:
                self._out(f"Next: {advice}")
        else:
            self.console.print(Text(f"Error: {message}", style=self._style("error")))
            if advice:
                self.console.print(Text(f"Next: {advice}", style=self._style("muted")))

    def about(self, info=None):
        if info is not None:
            self._last_info = info
        version = clean(info.version) if info is not None else clean(__version__)
        workspace = clean(str(info.workspace)) if info is not None else ""
        if self.plain:
            self._out(f"ForgeAI {version} | experimental preview | local-only")
            self._out(BRAND_TAGLINE)
            self._out(
                "Original local-first terminal coding agent with explicit permissions."
            )
            self._out("License: MIT. No cloud inference, API keys or telemetry.")
            self._out(
                "Inference endpoint: http://127.0.0.1:11434 (cloud must be disabled)."
            )
            if workspace:
                self._out(f"Workspace: {workspace}")
            self._out("Source: https://github.com/vijayaragavan-dev/ForgeAI")
            return
        for line in self._brand_lines(min(self.width, 100)):
            self.console.print(Text(line, style=self._style("brand")))
        self.console.print(Text(BRAND_TAGLINE, style=self._style("accent")))
        self.console.print(
            Text(
                f"ForgeAI {version} | experimental preview | local-only",
                style="bold",
            )
        )
        self.console.print(
            Text(
                "Original local-first terminal coding agent with explicit permissions.\n"
                "License: MIT. No cloud inference, API keys or telemetry.\n"
                "Inference endpoint: http://127.0.0.1:11434 (cloud must be disabled).",
                style=self._style("muted"),
            )
        )
        if workspace:
            self.console.print(
                Text.assemble(("Workspace  ", self._style("muted")), workspace)
            )
        self.console.print(
            Text(
                "Source  https://github.com/vijayaragavan-dev/ForgeAI",
                style=self._style("muted"),
            )
        )
        self.console.print()

    def doctor(self, info, checks=None):
        self._last_info = info
        runtime, caps = self._status_text(info)
        if checks is None:
            checks = []
            runtime_state = "ok" if info.runtime == "ready" else "fail"
            checks.append(("Local Ollama + model", runtime_state, runtime))
            checks.append(
                (
                    "Model capabilities",
                    "ok"
                    if "tools" in info.capabilities
                    else ("warn" if info.runtime == "ready" else "fail"),
                    caps
                    + (
                        ""
                        if "tools" in info.capabilities
                        else " | Build needs tools; Ask and Plan remain available"
                    ),
                )
            )
            checks.append(
                (
                    "Cloud-disabled local endpoint",
                    "ok" if info.runtime == "ready" else "warn",
                    "http://127.0.0.1:11434 | "
                    + (
                        "cloud-disabled metadata verified"
                        if info.runtime == "ready"
                        else "not verified while runtime unavailable"
                    ),
                )
            )
            checks.append(("Workspace", "ok", clean(str(info.workspace))))
            checks.append(
                (
                    "Terminal",
                    "ok" if not self.plain else "warn",
                    (
                        f"{self.width} columns | theme {'plain' if self.plain else self.theme} | "
                        f"{'plain/no-color' if self.plain else 'local color'} | verbose {'on' if self.verbose else 'off'}"
                    ),
                )
            )
            checks.append(
                (
                    "Python",
                    "ok",
                    f"{sys.version_info.major}.{sys.version_info.minor} | ForgeAI {clean(info.version)}",
                )
            )
        markers = {"ok": "OK", "warn": "WARN", "fail": "FAIL"}
        if self.plain:
            self._out("ForgeAI doctor (interactive):")
            for label, state, detail in checks:
                self._out(
                    f"[{markers.get(state, 'WARN')}] {clean(label)} - {clean(detail)}"
                )
            if info.runtime != "ready":
                self._out(
                    "Next: "
                    + _actionable_hint(
                        info.detail or "local Ollama runtime unavailable"
                    )
                )
            else:
                self._out(
                    "Next: local checks completed; no automatic changes were made."
                )
            return
        self.console.print(Text("ForgeAI doctor", style=self._style("accent")))
        for label, state, detail in checks:
            style_name = {"ok": "success", "warn": "warning", "fail": "error"}.get(
                state, "warning"
            )
            marker = markers.get(state, "WARN")
            self.console.print(
                Text.assemble(
                    (f"[{marker}] ", self._style(style_name)),
                    (clean(label), "bold"),
                    ("  " + clean(detail), self._style("muted")),
                )
            )
        if info.runtime != "ready":
            self.console.print(
                Text(
                    "Next: "
                    + _actionable_hint(
                        info.detail or "local Ollama runtime unavailable"
                    ),
                    style=self._style("warning"),
                )
            )
        else:
            self.console.print(
                Text(
                    "Next: local checks completed; no automatic changes were made.",
                    style=self._style("muted"),
                )
            )
        self.console.print()
