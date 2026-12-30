"""Compact branded header for the CyberForge shell."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal

from ..brand import render_header_brand
from ..state import UIState, display_path
from ..themes.tokens import CyberPalette
from .base import Themed


class HeaderBar(Horizontal):
    """One-row header: emblem + wordmark on the left, live context on the right."""

    def compose(self) -> ComposeResult:
        yield Themed(self._brand, id="header-brand")
        yield Themed(self._meta, id="header-meta")

    def _brand(self, palette: CyberPalette) -> Text:
        return render_header_brand(
            palette, ascii_only=self.app.ascii_only, compact=self.app.size.width < 90
        )

    def _meta(self, palette: CyberPalette) -> Text:
        app = self.app
        state: UIState = app.state
        width = app.size.width
        room = width - (2 if width < 60 else 4)
        if not 60 <= width < 90:
            room -= self._brand(palette).cell_len + 1
        workspace = state.workspace_name or display_path(
            state.workspace_display or "No project"
        )
        runtime = {"ready": "LOCAL-ONLY", "unavailable": "OFFLINE"}.get(
            state.runtime, "UNCHECKED"
        )
        for detail in (2, 1, 0):
            out = Text(no_wrap=True, overflow="ellipsis")
            if app.demo:
                out.append("SYNTHETIC DEMO   ", style=f"bold {palette.warning}")
            if width >= 60 and detail:
                if detail == 2:
                    out.append("WORKSPACE  ", style=palette.muted)
                out.append(workspace + "   ", style=f"bold {palette.text}")
            if detail == 2:
                out.append("MODEL  ", style=palette.muted)
            if detail or not app.demo:
                out.append(
                    (state.model or "not selected") + "   ",
                    style=f"bold {palette.text}",
                )
            if state.runtime == "ready":
                out.append(runtime, style=f"bold {palette.success}")
                if detail == 2:
                    out.append("   OLLAMA READY", style=palette.success)
            else:
                out.append(runtime, style=f"bold {palette.warning}")
            if out.cell_len <= room:
                break
        out.truncate(max(1, room), overflow="ellipsis")
        return out

    def refresh_content(self) -> None:
        for widget in self.query(Themed):
            widget.refresh()
