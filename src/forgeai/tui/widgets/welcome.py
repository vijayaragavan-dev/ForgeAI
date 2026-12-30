"""Welcome panel shown at the top of the CyberForge timeline."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Vertical
from textual.message import Message

from ..brand import render_emblem, render_welcome_copy
from ..events import actionable_hint
from ..state import display_path, short_session
from ..themes.tokens import CyberPalette
from .base import Themed, rich_style

QUICK_ACTIONS: tuple[dict[str, object], ...] = (
    {
        "key": "explore",
        "label": "Explore a repository",
        "detail": "read-only map of structure, entry points and main pieces",
        "draft": (
            "Explore this repository: summarize its structure, key entry points, "
            "and how the main pieces fit together."
        ),
        "needs_workspace": False,
    },
    {
        "key": "explain",
        "label": "Explain existing code",
        "detail": "read-only walkthrough of the main module with file references",
        "draft": "Explain the main module in this repository step by step, with file references.",
        "needs_workspace": False,
    },
    {
        "key": "bug",
        "label": "Investigate a bug",
        "detail": "find the likely root cause with evidence; add your description",
        "draft": "Investigate this bug and identify the likely root cause with evidence: ",
        "needs_workspace": False,
    },
    {
        "key": "plan",
        "label": "Plan a feature",
        "detail": "starts /plan; read-only numbered plan, no edits",
        "draft": "/plan ",
        "needs_workspace": True,
    },
    {
        "key": "build",
        "label": "Build a new application",
        "detail": "starts /build; every plan, edit and command needs approval",
        "draft": "/build ",
        "needs_workspace": True,
    },
)
QUICK_ACTION_MAP = {str(item["key"]): item for item in QUICK_ACTIONS}


class QuickActionRow(Themed):
    """Focusable, clickable quick-start row that only fills the composer."""

    can_focus = True
    BINDINGS = (
        Binding("enter", "activate", "Fill composer", show=False),
        Binding("space", "activate", "Fill composer", show=False),
    )

    class Pressed(Message):
        def __init__(self, key: str) -> None:
            self.key = key
            super().__init__()

    def __init__(self, action: dict[str, object], **kwargs):
        self.action = action
        self.key = str(action["key"])
        kwargs.setdefault("id", f"quick-{self.key}")
        kwargs.setdefault("classes", "quick-action")
        super().__init__(self._build, **kwargs)

    def _needs_workspace(self) -> bool:
        return bool(self.action.get("needs_workspace"))

    def _build(self, palette: CyberPalette) -> Text:
        app = self.app
        ascii_only = bool(getattr(app, "ascii_only", False))
        try:
            has_workspace = bool(app.state.workspace_root)
        except Exception:  # noqa: BLE001 - render can run before mount
            has_workspace = False
        marker = ">" if ascii_only else "▸"
        out = Text()
        out.append(f" {marker} ", style=rich_style(palette, "copper", bold=True))
        out.append(
            str(self.action["label"]), style=rich_style(palette, "text", bold=True)
        )
        if self._needs_workspace() and not has_workspace:
            out.append("  [project required]", style=palette.warning)
        return out

    def action_activate(self) -> None:
        self.post_message(self.Pressed(self.key))

    def on_click(self) -> None:
        self.focus()
        self.action_activate()


class WelcomePanel(Vertical):
    """Brand hero, honest runtime summary, quick starts and key hints."""

    def compose(self) -> ComposeResult:
        yield Themed(self._hero, id="welcome-hero", classes="welcome-block")
        yield Themed(self._meta, id="welcome-meta", classes="welcome-block")
        yield Themed(
            self._quick_title, id="welcome-quick-title", classes="welcome-block"
        )
        with Grid(id="quick-actions"):
            for action in QUICK_ACTIONS:
                yield QuickActionRow(dict(action))
        yield Themed(self._hints, id="welcome-hints", classes="welcome-block")

    def refresh_all(self) -> None:
        for widget in self.query(Themed):
            widget.refresh()

    def _ascii(self) -> bool:
        return bool(getattr(self.app, "ascii_only", False))

    def _width(self) -> int:
        try:
            return int(self.app.size.width)
        except Exception:  # noqa: BLE001
            return 80

    def _content_width(self) -> int:
        width = self._width()
        if width >= 120:
            return width - 34 - 4 - 1
        if width >= 90:
            return width - 26 - 4 - 1
        if width >= 60:
            return width - 4 - 1
        return width - 2 - 1

    def _hero(self, palette: CyberPalette) -> Text:
        state = self.app.state
        version = state.version or "unknown"
        ascii_only = self._ascii()
        emblem = render_emblem(palette, ascii_only=ascii_only)
        copy = render_welcome_copy(palette, version, ascii_only=ascii_only)
        emblem_lines = emblem.split("\n")
        copy_lines = copy.split("\n")
        out = Text()
        if self._width() < 60:
            return copy
        emblem_width = max((line.cell_len for line in emblem_lines), default=0)
        copy_width = max((line.cell_len for line in copy_lines), default=0)
        if self._content_width() < emblem_width + 3 + copy_width:
            return copy
        rows = max(len(emblem_lines), len(copy_lines))
        for index in range(rows):
            left = emblem_lines[index] if index < len(emblem_lines) else Text("")
            right = copy_lines[index] if index < len(copy_lines) else Text("")
            out.append_text(left)
            if right.plain or index < len(emblem_lines):
                out.append(" " * max(3, emblem_width - left.cell_len + 3))
                out.append_text(right)
            if index + 1 < rows:
                out.append("\n")
        return out

    def _meta(self, palette: CyberPalette) -> Text:
        state = self.app.state
        info = state.info
        rows: list[tuple[str, Text]] = []

        workspace = Text()
        if state.workspace_display or state.workspace_root:
            path = display_path(state.workspace_display or state.workspace_root or "")
            name = state.workspace_name or ""
            if name and name not in path:
                workspace.append(name, style=rich_style(palette, "text", bold=True))
                workspace.append("  ·  ", style=palette.muted)
            workspace.append(path, style=palette.text)
        else:
            workspace.append("No project (general chat)", style=palette.text)
            workspace.append(
                "  ·  file and command tools disabled", style=palette.muted
            )
        rows.append(("WORKSPACE", workspace))

        model = Text()
        if state.model:
            model.append(state.model, style=rich_style(palette, "text", bold=True))
            caps = ", ".join(state.capabilities)
            if caps:
                model.append(f"  ·  {caps}", style=palette.secondary)
                if state.runtime == "ready" and "tools" not in state.capabilities:
                    model.append(
                        "  ·  chat-only: Build needs tools", style=palette.warning
                    )
            elif state.runtime != "ready":
                model.append("  ·  capabilities not reported", style=palette.muted)
        else:
            model.append("not selected", style=palette.secondary)
        rows.append(("MODEL", model))

        runtime = Text()
        if state.runtime == "ready":
            runtime.append(
                "Ollama ready", style=rich_style(palette, "success", bold=True)
            )
            runtime.append("  ·  local-only", style=palette.muted)
            if self._width() >= 76:
                runtime.append("  ·  cloud disabled", style=palette.muted)
        elif state.runtime == "unavailable":
            runtime.append(
                "Ollama unavailable at last check",
                style=rich_style(palette, "warning", bold=True),
            )
        else:
            runtime.append("not checked yet", style=palette.muted)
        rows.append(("RUNTIME", runtime))

        context = Text()
        if state.prior:
            context.append("read-only prior context loaded", style=palette.text)
            if state.session:
                context.append(
                    f"  ·  session {short_session(state.session)}", style=palette.muted
                )
        else:
            context.append("new session", style=palette.muted)
        if info is not None and state.context_budget:
            context.append(
                f"  ·  {state.context_budget:,} token budget", style=palette.muted
            )
        rows.append(("CONTEXT", context))

        out = Text()
        label_width = 12
        for index, (label, value) in enumerate(rows):
            if index:
                out.append("\n")
            out.append(
                f"{label:<{label_width}}", style=rich_style(palette, "muted", bold=True)
            )
            out.append_text(value)
        if state.runtime == "unavailable":
            out.append("\n")
            out.append(
                f"{'NEXT':<{label_width}}",
                style=rich_style(palette, "warning", bold=True),
            )
            out.append(
                actionable_hint(
                    state.runtime_detail or "local Ollama runtime unavailable"
                ),
                style=palette.secondary,
            )
        return out

    def _quick_title(self, palette: CyberPalette) -> Text:
        out = Text()
        out.append("QUICK START", style=rich_style(palette, "copper", bold=True))
        if self._width() >= 66:
            out.append(
                "  ·  Choose a prompt to edit before sending.",
                style=palette.muted,
            )
        return out

    def _hints(self, palette: CyberPalette) -> Text:
        width = self._width()
        out = Text()
        if width >= 60:
            if self.app.state.workspace_root:
                out.append("F5  ", style=rich_style(palette, "secondary", bold=True))
                out.append(
                    "Browse local sessions and resume in read-only Ask mode.",
                    style=palette.muted,
                )
            else:
                out.append(
                    "/workspace  ", style=rich_style(palette, "secondary", bold=True)
                )
                out.append("Open a project to use Plan and Build.", style=palette.muted)
        else:
            out.append(
                "Enter send · Ctrl+J newline · / commands\nF1 help · F2 sidebar · F5 sessions",
                style=palette.muted,
            )
        return out
