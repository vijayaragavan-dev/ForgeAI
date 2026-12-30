"""Workspace / model / runtime / session / task / cache reference sidebar."""

from __future__ import annotations

import textwrap

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import VerticalScroll

from ..events import elapsed_text, state_label
from ..state import display_path, short_session
from ..themes.tokens import CyberPalette
from .base import Themed, rich_style


def _section_title(palette: CyberPalette, title: str) -> Text:
    out = Text()
    out.append("| ", style=rich_style(palette, "copper", bold=True))
    out.append(title.upper(), style=rich_style(palette, "secondary", bold=True))
    return out


def _wrap(value: str, width: int) -> list[str]:
    value = str(value)
    if not value:
        return [""]
    return textwrap.wrap(
        value,
        width=max(4, width),
        break_long_words=True,
        break_on_hyphens=False,
        drop_whitespace=True,
    ) or [""]


def _row(
    out: Text,
    palette: CyberPalette,
    label: str,
    value: str,
    *,
    value_tone: str = "text",
    width: int = 30,
    compact: bool = False,
) -> None:
    if not out.plain.endswith("\n"):
        out.append("\n")
    if compact:
        prefix = f"{label[:6]:<6} "
    else:
        prefix = "  " + f"{label:<9} "
    style = getattr(palette, value_tone, palette.text)
    lines = _wrap(str(value), width - len(prefix))
    out.append(prefix, style=palette.muted)
    out.append(lines[0], style=style)
    for extra in lines[1:]:
        out.append("\n")
        out.append(" " * len(prefix))
        out.append(extra, style=style)


class _SidebarBlock(Themed):
    def __init__(self, builder, **kwargs):
        kwargs.setdefault("classes", "sidebar-block")
        super().__init__(builder, **kwargs)

    def _layout(self) -> tuple[bool, int]:
        """Return (compact, content width) for the docked 26-column sidebar."""
        try:
            compact = (
                getattr(self.parent, "id", None) == "sidebar"
                and 90 <= self.app.size.width < 120
            )
        except Exception:  # noqa: BLE001 - render can run before mount
            compact = False
        return compact, 22 if compact else 30


class WorkspaceBlock(_SidebarBlock):
    def __init__(self, **kwargs):
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        state = self.app.state
        compact, width = self._layout()
        out = _section_title(palette, "Workspace")
        name = state.workspace_name or (
            "No project" if not state.workspace_root else "Workspace"
        )
        out.append("\n")
        for index, line in enumerate(_wrap(name, width - 2)):
            if index:
                out.append("\n")
            out.append("  " + line, style=rich_style(palette, "text", bold=True))
        if state.workspace_root:
            out.append("\n")
            _row(
                out,
                palette,
                "path",
                display_path(state.workspace_root),
                value_tone="secondary",
                width=width,
                compact=compact,
            )
            branch = state.branch or "not readable"
            _row(
                out,
                palette,
                "branch",
                branch,
                value_tone="secondary" if state.branch else "muted",
                width=width,
                compact=compact,
            )
            summary = state.git_summary or "not read by UI"
            _row(
                out,
                palette,
                "status",
                summary,
                value_tone="muted",
                width=width,
                compact=compact,
            )
        else:
            out.append("\n")
            _row(
                out,
                palette,
                "scope",
                "general chat",
                value_tone="secondary",
                width=width,
                compact=compact,
            )
            _row(
                out,
                palette,
                "tools",
                "disabled" if compact else "files and commands disabled",
                value_tone="muted",
                width=width,
                compact=compact,
            )
        return out


class ModelBlock(_SidebarBlock):
    def __init__(self, **kwargs):
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        state = self.app.state
        compact, width = self._layout()
        out = _section_title(palette, "Model")
        out.append("\n")
        model_name = state.model or "not selected"
        for index, line in enumerate(_wrap(model_name, width - 2)):
            if index:
                out.append("\n")
            out.append("  " + line, style=rich_style(palette, "text", bold=True))
        out.append("\n")
        caps = ", ".join(state.capabilities) if state.capabilities else "not reported"
        _row(
            out,
            palette,
            "caps",
            caps,
            value_tone="secondary" if state.capabilities else "muted",
            width=width,
            compact=compact,
        )
        if state.runtime != "ready":
            compat, tone = "not verified", "warning"
        elif "tools" in state.capabilities:
            compat, tone = "advertised", "success"
        elif not state.capabilities:
            compat, tone = "unknown", "muted"
        else:
            compat, tone = "chat only", "warning"
        _row(
            out,
            palette,
            "tools",
            compat,
            value_tone=tone,
            width=width,
            compact=compact,
        )
        return out


class RuntimeBlock(_SidebarBlock):
    def __init__(self, **kwargs):
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        state = self.app.state
        compact, width = self._layout()
        out = _section_title(palette, "Runtime")
        out.append("\n")
        runtime = {
            "ready": ("Ollama ready", "success"),
            "unavailable": (
                "unavailable" if compact else "Ollama unavailable",
                "warning",
            ),
        }.get(state.runtime, ("not checked yet", "muted"))
        _row(
            out,
            palette,
            "state",
            runtime[0],
            value_tone=runtime[1],
            width=width,
            compact=compact,
        )
        _row(
            out,
            palette,
            "policy",
            "local-only",
            value_tone="secondary",
            width=width,
            compact=compact,
        )
        _row(
            out,
            palette,
            "addr" if compact else "endpoint",
            "127.0.0.1:11434",
            value_tone="muted",
            width=width,
            compact=compact,
        )
        if state.runtime_detail:
            for line in _wrap(state.runtime_detail, width - 2):
                out.append("\n  ")
                out.append(line, style=palette.warning)
        return out


class SessionBlock(_SidebarBlock):
    def __init__(self, **kwargs):
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        state = self.app.state
        compact, width = self._layout()
        out = _section_title(palette, "Session")
        out.append("\n")
        sid = state.active_session or state.session or "none"
        _row(
            out,
            palette,
            "id",
            short_session(sid),
            value_tone="secondary" if sid != "none" else "muted",
            width=width,
            compact=compact,
        )
        if state.restored_session:
            text = "restored · ASK" if compact else "restored read-only · ASK"
            _row(
                out,
                palette,
                "ctx" if compact else "context",
                text,
                value_tone="info",
                width=width,
                compact=compact,
            )
        elif state.prior:
            _row(
                out,
                palette,
                "ctx" if compact else "context",
                "prior context" if compact else "active prior context",
                value_tone="info",
                width=width,
                compact=compact,
            )
        else:
            _row(
                out,
                palette,
                "ctx" if compact else "context",
                "none",
                value_tone="muted",
                width=width,
                compact=compact,
            )
        _row(
            out,
            palette,
            "mode",
            state.mode.upper(),
            value_tone="copper",
            width=width,
            compact=compact,
        )
        budget = (
            f"{state.context_budget:,} tokens"
            if state.context_budget
            else "not reported"
        )
        _row(
            out,
            palette,
            "budget",
            budget,
            value_tone="muted",
            width=width,
            compact=compact,
        )
        return out


class TaskBlock(_SidebarBlock):
    def __init__(self, **kwargs):
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        state = self.app.state
        compact, width = self._layout()
        out = _section_title(palette, "Task")
        out.append("\n")
        _row(
            out,
            palette,
            "state",
            state_label(state.task_state),
            value_tone="secondary",
            width=width,
            compact=compact,
        )
        if state.task_started is not None:
            elapsed = elapsed_text(state.elapsed_seconds())
            if compact:
                elapsed += "" if state.task_active else " last"
            else:
                elapsed += "" if state.task_active else " (last task)"
            _row(
                out,
                palette,
                "time" if compact else "elapsed",
                elapsed,
                value_tone="secondary",
                width=width,
                compact=compact,
            )
        else:
            _row(
                out,
                palette,
                "time" if compact else "elapsed",
                "no task yet",
                value_tone="muted",
                width=width,
                compact=compact,
            )
        done_tools = sum(
            1
            for _phase, _name, status in state.tool_events
            if status not in ("pending", "running")
        )
        pending_tools = sum(
            1
            for _phase, _name, status in state.tool_events
            if status in ("pending", "running")
        )
        if state.tool_events:
            _row(
                out,
                palette,
                "tools",
                f"{done_tools} ended, {pending_tools} active",
                value_tone="secondary",
                width=width,
                compact=compact,
            )
        if state.waiting_approval:
            _row(
                out,
                palette,
                "gate" if compact else "approval",
                "pending",
                value_tone="warning",
                width=width,
                compact=compact,
            )
        if state.plan_steps:
            plan_value = (
                f"{len(state.plan_steps)} steps"
                if compact
                else f"{len(state.plan_steps)} steps reported"
            )
            _row(
                out,
                palette,
                "plan",
                plan_value,
                value_tone="secondary",
                width=width,
                compact=compact,
            )
        return out


class CacheBlock(_SidebarBlock):
    def __init__(self, **kwargs):
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        compact, width = self._layout()
        out = _section_title(palette, "Cache & policy")
        out.append("\n")
        _row(
            out,
            palette,
            "cache" if compact else "runtime",
            "last check",
            value_tone="muted",
            width=width,
            compact=compact,
        )
        _row(
            out,
            palette,
            "models",
            "local Ollama",
            value_tone="muted",
            width=width,
            compact=compact,
        )
        _row(
            out,
            palette,
            "cloud",
            "disabled",
            value_tone="muted",
            width=width,
            compact=compact,
        )
        return out


class SidebarPanel(VerticalScroll):
    """Honest, read-only presentation of observed engine state."""

    can_focus = True

    def __init__(self, **kwargs):
        kwargs.setdefault("classes", "sidebar-panel")
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        yield WorkspaceBlock(id="side-workspace")
        yield ModelBlock(id="side-model")
        yield RuntimeBlock(id="side-runtime")
        yield SessionBlock(id="side-session")
        yield TaskBlock(id="side-task")
        yield CacheBlock(id="side-cache")

    def refresh_all(self) -> None:
        for widget in self.query(Themed):
            widget.refresh(layout=True)
