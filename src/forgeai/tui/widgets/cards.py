"""Conversation timeline cards: messages, notices, plans, evidence and setup."""

from __future__ import annotations

import time

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Markdown

from ...ui import clean
from ..events import (
    actionable_hint,
    elapsed_text,
    outcome_hint,
    session_summary_lines,
    state_label,
)
from ..themes.tokens import CyberPalette
from .base import Themed, rich_style, state_symbol, state_tone, tone_symbol


def _safe_ascii(app) -> bool:
    return bool(getattr(app, "ascii_only", False))


class UserMessage(Vertical):
    """A user prompt with its requested mode."""

    def __init__(self, text: str, mode: str = "", **kwargs):
        self.text_value = str(text or "")
        self.mode = str(mode or "")
        kwargs.setdefault("classes", "card user-message")
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        yield Themed(self._label, classes="card-label")
        yield Themed(self._body, classes="card-body")

    def _label(self, palette: CyberPalette) -> Text:
        out = Text()
        marker = ">" if self._safe_ascii() else "▸"
        out.append(f"{marker} YOU", style=rich_style(palette, "copper", bold=True))
        if self.mode:
            out.append(
                f"  ·  {self.mode.upper()}",
                style=rich_style(palette, "secondary", bold=True),
            )
        return out

    def _safe_ascii(self) -> bool:
        try:
            return _safe_ascii(self.app)
        except Exception:  # noqa: BLE001
            return False

    def _body(self, palette: CyberPalette) -> Text:
        return Text(self.text_value, style=palette.text)


class AssistantMessage(Vertical):
    """A finalized assistant response rendered as sanitized Markdown."""

    def __init__(self, text: str, *, cancelled: bool = False, **kwargs):
        self.text_value = str(text or "")
        self.cancelled = bool(cancelled)
        kwargs.setdefault("classes", "card assistant-message")
        if self.cancelled:
            self.add_class("interrupted")
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        yield Themed(self._label, classes="card-label")
        yield Markdown(self.text_value, open_links=False, classes="assistant-markdown")

    def _label(self, palette: CyberPalette) -> Text:
        ascii_only = _safe_ascii(self.app)
        out = Text()
        out.append(
            f"{tone_symbol('copper', ascii_only)} ",
            style=rich_style(palette, "copper", bold=True),
        )
        out.append("ASSISTANT", style=rich_style(palette, "copper", bold=True))
        if self.cancelled:
            out.append(
                "  (unverified, partial) · interrupted",
                style=rich_style(palette, "warning", bold=True),
            )
        else:
            out.append("  (unverified)", style=palette.muted)
        return out


class StreamingMessage(Vertical):
    """An in-progress assistant response labelled unverified/partial."""

    def __init__(self, **kwargs):
        kwargs.setdefault("classes", "card assistant-message streaming")
        super().__init__(**kwargs)
        self.text_value = ""
        self.elapsed = 0.0
        self.finalized = False
        self.cancelled = False
        self._stream = None
        self._started_at = time.monotonic()

    def compose(self) -> ComposeResult:
        yield Themed(self._label, classes="card-label streaming-label")
        yield Markdown("", open_links=False, classes="assistant-markdown")

    def _label(self, palette: CyberPalette) -> Text:
        ascii_only = _safe_ascii(self.app)
        out = Text()
        out.append(
            f"{tone_symbol('copper', ascii_only)} ",
            style=rich_style(palette, "copper", bold=True),
        )
        out.append("ASSISTANT", style=rich_style(palette, "copper", bold=True))
        if self.finalized and not self.cancelled:
            out.append("  (unverified)", style=palette.muted)
            out.append(f"  ·  {elapsed_text(self.elapsed)}", style=palette.muted)
        elif self.cancelled:
            out.append(
                "  (unverified, partial) · interrupted",
                style=rich_style(palette, "warning", bold=True),
            )
        else:
            out.append(
                "  (unverified, partial)",
                style=rich_style(palette, "warning", bold=True),
            )
        return out

    @property
    def label_widget(self) -> Themed:
        return self.query_one(Themed)

    async def write(self, chunk: str) -> None:
        if not chunk or self.finalized:
            return
        if self._stream is None:
            self._stream = Markdown.get_stream(self.query_one(Markdown))
        self.text_value += chunk
        await self._stream.write(chunk)

    async def finish(self, *, cancelled: bool = False) -> None:
        if self.finalized:
            return
        self.elapsed = time.monotonic() - self._started_at
        self.finalized = True
        self.cancelled = bool(cancelled)
        if self._stream is not None:
            try:
                await self._stream.stop()
            except Exception:  # noqa: BLE001 - presentation must not fail a task
                self._stream = None
        self.label_widget.refresh()
        self.add_class("stream-finished")
        if self.cancelled:
            self.add_class("interrupted")


class NoticeCard(Themed):
    """Compact informational card used for status, errors, modes and setup notices."""

    def __init__(
        self,
        text: str,
        *,
        title: str = "",
        tone: str = "info",
        hint: str = "",
        detail_lines: list[str] | None = None,
        compact: bool = False,
        **kwargs,
    ):
        self.text_value = str(text or "")
        self.title = str(title or "")
        self.tone = tone
        self.hint = str(hint or "")
        self.detail_lines = list(detail_lines or [])
        classes = kwargs.pop("classes", "")
        classes = f"card notice-card tone-{tone} compact-card" + (
            f" {classes}" if classes else ""
        )
        kwargs.setdefault("classes", classes)
        self._markup_off = True
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        ascii_only = _safe_ascii(self.app)
        symbol = tone_symbol(self.tone, ascii_only)
        style_tone = (
            self.tone
            if self.tone in ("success", "error", "warning", "info", "copper")
            else "info"
        )
        out = Text()
        out.append(f"{symbol} ", style=rich_style(palette, style_tone, bold=True))
        if self.title:
            out.append(
                self.title.upper(), style=rich_style(palette, style_tone, bold=True)
            )
            if self.text_value:
                out.append("  ")
        out.append(
            self.text_value,
            style=palette.text if self.tone == "error" else palette.secondary,
        )
        for line in self.detail_lines:
            out.append("\n  ")
            out.append(line, style=palette.secondary)
        if self.hint:
            out.append("\n  Next  ", style=palette.muted)
            out.append(self.hint, style=palette.secondary)
        return out


def error_card(text: str, hint: str | None = None) -> NoticeCard:
    message = str(text or "").strip()
    advice = str(hint).strip() if hint is not None else actionable_hint(message)
    return NoticeCard(message, title="Error", tone="error", hint=advice)


class EvidenceCard(Themed):
    """Terminal outcome: evidence, changes, metrics and honest next hint."""

    def __init__(self, report, *, general: bool = False, **kwargs):
        self.state = str(getattr(report, "state", "") or "").upper()
        self.reason = str(getattr(report, "reason", "") or "")
        self.evidence_text = clean(str(report.evidence() or "")).strip()
        self.affected = clean(", ".join(getattr(report, "affected", ()) or ()))
        self.general = bool(general)
        self.tone = state_tone(self.state) if self.state != "IDLE" else "info"
        if self.tone == "muted":
            self.tone = "info"
        self.changes = (
            "No project: file and command tools were disabled."
            if self.general
            else _changes_text(report)
        )
        self.metrics = _metrics_text(report)
        hint = outcome_hint(self.state, self.reason)
        if self.general and self.state == "COMPLETED":
            hint = (
                "General chat only. Use /workspace to open or create a project; "
                "/help lists commands."
            )
        self.hint = hint
        kwargs.setdefault("classes", f"card evidence-card tone-{self.tone}")
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        ascii_only = _safe_ascii(self.app)
        out = Text()
        out.append(
            f"{state_symbol(self.state or 'IDLE', ascii_only)} ",
            style=rich_style(palette, self.tone, bold=True),
        )
        out.append("RESULT", style=rich_style(palette, self.tone, bold=True))
        out.append("  ·  ", style=palette.muted)
        out.append(
            state_label(self.state or "IDLE"),
            style=rich_style(palette, self.tone, bold=True),
        )
        if self.evidence_text:
            out.append("\n")
            out.append(self.evidence_text, style=palette.text)
        if self.affected:
            out.append("\nScope    ", style=rich_style(palette, "muted", bold=True))
            out.append(self.affected, style=palette.secondary)
        out.append("\n")
        out.append("Changes  ", style=rich_style(palette, "muted", bold=True))
        out.append(self.changes, style=palette.secondary)
        if self.metrics:
            out.append("\n")
            out.append("Metrics  ", style=rich_style(palette, "muted", bold=True))
            out.append(self.metrics, style=palette.secondary)
        out.append("\n")
        out.append("Next     ", style=rich_style(palette, "muted", bold=True))
        out.append(self.hint, style=palette.secondary)
        return out


def _changes_text(report) -> str:
    from ...ui import TerminalUI

    return TerminalUI._changes_line(report)


def _metrics_text(report) -> str:
    from ...ui import format_metrics

    return format_metrics(report)


class PlanCard(Themed):
    """Informational proposed-plan card; approval stays in the explicit dialog."""

    def __init__(
        self,
        steps: list[str],
        *,
        title: str = "Proposed plan",
        files: list[str] | None = None,
        footer: str = "A plan grants no permission to edit files or run commands.",
        objective: str = "",
        **kwargs,
    ):
        self.steps = [str(step) for step in steps]
        self.title = title
        self.files = list(files or [])
        self.footer = footer
        self.objective = str(objective or "")
        kwargs.setdefault("classes", "card plan-card")
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        ascii_only = _safe_ascii(self.app)
        out = Text()
        out.append(
            f"{tone_symbol('copper', ascii_only)} ",
            style=rich_style(palette, "copper", bold=True),
        )
        out.append(self.title.upper(), style=rich_style(palette, "copper", bold=True))
        if self.objective:
            out.append("\n")
            out.append("Objective  ", style=rich_style(palette, "muted", bold=True))
            out.append(self.objective, style=palette.text)
        out.append("\n")
        out.append("Steps", style=rich_style(palette, "muted", bold=True))
        for index, step in enumerate(self.steps, 1):
            out.append("\n")
            out.append(
                f"  {index:>2}. ", style=rich_style(palette, "copper", bold=True)
            )
            out.append(step, style=palette.text)
        out.append("\n")
        out.append(
            "Files named in steps  ", style=rich_style(palette, "muted", bold=True)
        )
        out.append(
            ", ".join(self.files) if self.files else "none named in steps",
            style=palette.secondary,
        )
        if self.footer:
            out.append("\n")
            out.append(self.footer, style=palette.muted)
        return out


class SessionSummaryCard(Themed):
    """Read-only session context preview shown by /resume."""

    def __init__(
        self,
        sid: str,
        summary: str,
        *,
        mode: str = "",
        model: str = "",
        status: str = "",
        workspace: str = "",
        **kwargs,
    ):
        self.sid = str(sid or "")
        self.lines = session_summary_lines(summary)
        self.mode = str(mode or "")
        self.model = str(model or "")
        self.status = str(status or "")
        self.workspace = str(workspace or "")
        kwargs.setdefault("classes", "card session-card")
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        meta = " | ".join(part for part in (self.mode, self.model, self.status) if part)
        out = Text()
        out.append("SESSION ", style=rich_style(palette, "copper", bold=True))
        out.append(self.sid, style=rich_style(palette, "text", bold=True))
        if self.mode:
            out.append(
                "  ·  RESTORED READ-ONLY CONTEXT · ASK",
                style=rich_style(palette, "info", bold=True),
            )
        if meta:
            out.append("\n")
            out.append("Details  ", style=rich_style(palette, "muted", bold=True))
            out.append(meta, style=palette.secondary)
        if self.workspace:
            out.append("\n")
            out.append("Workspace  ", style=rich_style(palette, "muted", bold=True))
            out.append(self.workspace, style=palette.secondary)
        out.append("\n")
        out.append(
            "Read-only context preview", style=rich_style(palette, "muted", bold=True)
        )
        for line in self.lines or ["(no recorded context preview)"]:
            out.append("\n  ")
            out.append(line, style=palette.text)
        out.append("\n")
        out.append(
            "No actions, approvals or side effects are replayed from session history.",
            style=palette.muted,
        )
        return out


class SetupCard(Vertical):
    """Startup/setup/recovery card: title, detail and honest status lines."""

    def __init__(self, version: str, title: str, detail: str = "", **kwargs):
        kwargs.setdefault("classes", "card setup-card")
        super().__init__(**kwargs)
        self.version = str(version or "")
        self.title = str(title or "")
        self.detail = str(detail or "")
        self.entries: list[tuple[str, str]] = []

    def compose(self) -> ComposeResult:
        yield Themed(self._heading, classes="setup-heading")
        yield Themed(self._log, classes="setup-log")

    def update_onboarding(self, version: str, title: str, detail: str = "") -> None:
        self.version = str(version or self.version)
        self.title = str(title or self.title)
        self.detail = str(detail or "")
        if self.is_mounted:
            self.query_one(".setup-heading", Themed).refresh()

    def add_status(self, label: str, detail: str = "") -> None:
        self.entries.append((str(label or "Checking"), str(detail or "")))
        self.entries = self.entries[-40:]
        if self.is_mounted:
            self.query_one(".setup-log", Themed).refresh()

    def _heading(self, palette: CyberPalette) -> Text:
        ascii_only = _safe_ascii(self.app)
        mark = "[F]" if ascii_only else "◆"
        out = Text()
        out.append(f"{mark} FORGEAI", style=rich_style(palette, "copper", bold=True))
        out.append("  CYBERFORGE", style=rich_style(palette, "muted_copper", bold=True))
        out.append(
            f"  ·  {self.version or 'unknown'} | experimental preview | local-only",
            style=palette.muted,
        )
        out.append("\n")
        out.append(self.title, style=rich_style(palette, "text", bold=True))
        if self.detail:
            out.append("\n")
            out.append(self.detail, style=palette.secondary)
        return out

    def _log(self, palette: CyberPalette) -> Text:
        out = Text()
        for index, (label, detail) in enumerate(self.entries):
            if index:
                out.append("\n")
            tone = {
                "Ready": "success",
                "Failed": "error",
                "Cancelled": "warning",
                "Waiting for approval": "warning",
            }.get(label, "copper")
            out.append(f"[{label}]", style=rich_style(palette, tone, bold=True))
            if detail:
                out.append("  " + detail, style=palette.secondary)
        return out


class ActivityNote(Themed):
    """One-line engine phase note (planning, verifying, awaiting approval)."""

    def __init__(self, text: str, *, tone: str = "info", **kwargs):
        self.text_value = str(text or "")
        self.tone = tone
        kwargs.setdefault("classes", f"card activity-note tone-{tone}")
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        ascii_only = _safe_ascii(self.app)
        out = Text()
        out.append(
            f"{tone_symbol(self.tone, ascii_only)} ",
            style=rich_style(palette, self.tone, bold=True),
        )
        out.append(self.text_value, style=palette.secondary)
        return out
