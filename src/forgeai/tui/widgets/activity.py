"""Expandable tool-activity row for the conversation timeline."""

from __future__ import annotations

from rich.text import Text
from textual.binding import Binding

from ..events import (
    clean,
    tool_action_label,
    tool_diagnostics,
    tool_preview_lines,
    tool_status_tone,
    ui_tool_status,
)
from ..themes.tokens import CyberPalette
from .base import Themed, rich_style, tone_symbol

MAX_COLLAPSED_LINES = 2


class ToolActivity(Themed):
    """Compact status row; expandable (Enter/Space/click) to full tool output."""

    can_focus = True
    BINDINGS = (
        Binding("enter", "toggle", "Toggle details", show=False),
        Binding("space", "toggle", "Toggle details", show=False),
    )

    def __init__(self, name: str, **kwargs):
        self.tool_name = clean(str(name or "tool"))
        self.status = "Pending"
        self.raw_status = "pending"
        self.output = ""
        self.exit_code = None
        self.tests_passed = 0
        self.duration = 0.0
        self.path = ""
        self.checkpoint = ""
        self.verbose = False
        self.expanded = False
        kwargs.setdefault("classes", "card tool-activity")
        super().__init__(self._build, **kwargs)
        self.add_class("tone-warning")

    # -- state updates -------------------------------------------------
    def set_phase(self, phase: str) -> None:
        self.raw_status = str(phase or "pending").lower()
        self.status = ui_tool_status(self.raw_status, self.output)
        self._sync_tone()
        if self.is_mounted:
            self.refresh()

    def complete(self, result) -> None:
        self.raw_status = str(getattr(result, "status", "") or "unknown").lower()
        self.output = clean(str(getattr(result, "output", "") or ""))
        self.status = ui_tool_status(self.raw_status, self.output)
        self.exit_code = getattr(result, "exit_code", None)
        self.tests_passed = int(getattr(result, "tests_passed", 0) or 0)
        self.duration = float(getattr(result, "duration", 0) or 0)
        self.path = clean(str(getattr(result, "path", "") or ""))
        self.checkpoint = clean(str(getattr(result, "checkpoint", "") or ""))
        name = getattr(result, "name", None)
        if name:
            self.tool_name = clean(str(name))
        self._sync_tone()
        if self.is_mounted:
            self.refresh(layout=True)

    def _sync_tone(self) -> None:
        for tone in ("success", "error", "warning", "info", "copper", "muted"):
            self.remove_class(f"tone-{tone}")
        tone = tool_status_tone(self.status)
        if tone == "muted":
            tone = "info"
        self.add_class(f"tone-{tone}")

    # -- interaction ---------------------------------------------------
    def action_toggle(self) -> None:
        self.expanded = not self.expanded
        self.refresh(layout=True)
        self.app.on_timeline_layout_changed()

    def on_click(self) -> None:
        self.focus()
        self.action_toggle()

    # -- rendering -----------------------------------------------------
    def _target(self) -> str:
        if self.path:
            return self.path
        return ""

    def _build(self, palette: CyberPalette) -> Text:
        ascii_only = bool(getattr(self.app, "ascii_only", False))
        tone = tool_status_tone(self.status)
        if tone == "muted":
            tone = "info"
        symbol = tone_symbol(tone, ascii_only)
        out = Text()
        out.append(f"{symbol} ", style=rich_style(palette, tone, bold=True))
        out.append(self.status, style=rich_style(palette, tone, bold=True))
        out.append("  ")
        out.append(
            tool_action_label(self.tool_name),
            style=rich_style(palette, "text", bold=False),
        )
        target = self._target()
        if target:
            out.append("  ")
            out.append(target, style=rich_style(palette, "copper", bold=True))
        detail_parts = []
        if self.exit_code is not None:
            detail_parts.append(f"exit {self.exit_code}")
        if self.tests_passed:
            detail_parts.append(f"tests passed: {self.tests_passed}")
        if self.status == "Failed" and self.raw_status == "timeout":
            detail_parts.append("timed out")
        if self.duration:
            detail_parts.append(f"{self.duration:.2f}s")
        detail = "  ".join(detail_parts)
        if detail:
            out.append(f"  ·  {detail}", style=palette.secondary)

        if self.status not in ("Pending", "Running"):
            marker = "[-]" if ascii_only else "▾"
            label = "hide details" if self.expanded else "details"
            if not self.expanded:
                marker = "[+]" if ascii_only else "▸"
            out.append("  ")
            out.append(f"{marker} {label}", style=palette.muted)

        output_lines = self.output.splitlines()
        if self.expanded:
            diagnostics = tool_diagnostics(self)
            if diagnostics:
                out.append("\n  ")
                out.append("tool " + self.tool_name, style=palette.muted)
                out.append("  ·  " + diagnostics, style=palette.muted)
            if output_lines:
                for line in output_lines:
                    out.append("\n  ")
                    out.append(line, style=palette.text)
            else:
                out.append("\n  (no output reported)")
            return out

        if self.status in ("Pending", "Running"):
            return out
        preview, _omitted, _where = tool_preview_lines(
            self.tool_name, self.raw_status, self.output
        )
        if not preview:
            return out
        shown = preview[:MAX_COLLAPSED_LINES]
        for line in shown:
            out.append("\n  ")
            out.append(line, style=palette.secondary)
        remaining = len(output_lines) - len(shown)
        if remaining > 0:
            word = "line" if remaining == 1 else "lines"
            out.append(
                f"\n  ... {remaining} more {word} · Enter expands full output",
                style=palette.muted,
            )
        return out
