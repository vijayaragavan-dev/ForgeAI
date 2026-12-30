"""Bottom status bar: honest task state, elapsed time, follow mode and keys."""

from __future__ import annotations

import time

from rich.text import Text

from ..events import ACTIVE_STATES, TERMINAL_STATES, elapsed_text, state_label
from ..themes.tokens import CyberPalette
from .base import Themed, rich_style, state_symbol, state_tone


class StatusBar(Themed):
    """One-line persistent status bar."""

    def __init__(self, **kwargs):
        super().__init__(self._render_status, **kwargs)

    def _render_status(self, palette: CyberPalette) -> Text:
        app = self.app
        state = app.state
        width = app.size.width
        ascii_only = bool(getattr(app, "ascii_only", False))
        out = Text(no_wrap=True, overflow="ellipsis")
        task_state = str(state.task_state or "IDLE").upper()
        tone = state_tone(task_state)
        symbol = state_symbol(task_state, ascii_only)
        label = state_label(task_state).upper()
        if task_state in ACTIVE_STATES and state.task_started:
            elapsed = elapsed_text(max(0.0, time.monotonic() - state.task_started))
            label = f"{label} {elapsed}"
        out.append(f" {symbol} ", style=rich_style(palette, tone, bold=True))
        out.append(
            label,
            style=rich_style(
                palette,
                tone,
                bold=task_state in TERMINAL_STATES or task_state in ACTIVE_STATES,
            ),
        )

        if not getattr(app, "timeline_follow", True):
            out.append("  ")
            out.append("SCROLL PAUSED", style=rich_style(palette, "info", bold=True))
            if width >= 70:
                out.append(" · Ctrl+End follow", style=palette.muted)

        flash = str(getattr(app, "flash_text", "") or "").strip()
        if flash:
            out.append("  │  ", style=palette.muted)
            out.append(flash, style=palette.text)

        shortcuts = []
        if width >= 110:
            shortcuts = [
                "F1 Help",
                "F2 Sidebar",
                "F3 Models",
                "F4 Mode",
                "F5 Sessions",
                "Ctrl+P Commands",
            ]
        elif width >= 84:
            shortcuts = ["F1 Help", "F2 Panel", "F3 Models", "F5 Sessions"]
        elif width >= 56:
            shortcuts = ["F1 ?", "F2 Panel", "Ctrl+P"]
        else:
            shortcuts = ["F1 Help", "Ctrl+Q Exit"]
        if not flash and not state.waiting_approval:
            while shortcuts and out.cell_len + len("  ".join(shortcuts)) + 4 > width:
                shortcuts.pop()
            tail = "  ".join(shortcuts) + "  "
            out.append(
                tail.rjust(max(0, width - out.cell_len)), style=palette.secondary
            )
        if out.cell_len > width > 1:
            out.truncate(width, overflow="ellipsis", pad=False)
        return out

    def update_bar(self) -> None:
        self.refresh()
