"""Shared widgets and Rich helpers for the CyberForge TUI."""

from __future__ import annotations

from collections.abc import Callable

from rich.text import Text
from textual.widgets import Static

from ..events import mode_label
from ..state import UIState
from ..themes.tokens import COPPER, CyberPalette

TONE_COLORS = {
    "copper": "copper",
    "accent": "copper",
    "highlight": "highlight",
    "muted_copper": "muted_copper",
    "text": "text",
    "secondary": "secondary",
    "muted": "muted",
    "success": "success",
    "error": "error",
    "warning": "warning",
    "info": "info",
}
SYMBOL_UNICODE = {
    "success": "✓",
    "error": "✖",
    "warning": "▲",
    "info": "●",
    "copper": "◆",
    "muted": "·",
}
SYMBOL_ASCII = {
    "success": "[OK]",
    "error": "[X]",
    "warning": "[!]",
    "info": "[i]",
    "copper": "[*]",
    "muted": "-",
}
STATE_SYMBOLS_UNICODE = {
    "IDLE": "○",
    "PLANNING": "◇",
    "EXECUTING": "◈",
    "AWAITING_APPROVAL": "▲",
    "VERIFYING": "◇",
    "COMPLETED": "✓",
    "FAILED": "✖",
    "BLOCKED": "■",
    "CANCELLED": "–",
}
STATE_SYMBOLS_ASCII = {
    "IDLE": "o",
    "PLANNING": "[~]",
    "EXECUTING": "[>]",
    "AWAITING_APPROVAL": "[!]",
    "VERIFYING": "[~]",
    "COMPLETED": "[OK]",
    "FAILED": "[X]",
    "BLOCKED": "[#]",
    "CANCELLED": "-",
}


def color(palette: CyberPalette, tone: str) -> str:
    return getattr(palette, TONE_COLORS.get(tone, "text"), palette.text)


def rich_style(palette: CyberPalette, tone: str = "text", *, bold: bool = False) -> str:
    value = color(palette, tone)
    return f"bold {value}" if bold else value


def tone_symbol(tone: str, ascii_only: bool = False) -> str:
    table = SYMBOL_ASCII if ascii_only else SYMBOL_UNICODE
    return table.get(tone, table["info"])


def state_symbol(state: str, ascii_only: bool = False) -> str:
    table = STATE_SYMBOLS_ASCII if ascii_only else STATE_SYMBOLS_UNICODE
    return table.get(str(state or "").upper(), "?" if ascii_only else "◇")


def state_tone(state: str) -> str:
    return {
        "IDLE": "muted",
        "PLANNING": "warning",
        "EXECUTING": "copper",
        "AWAITING_APPROVAL": "warning",
        "VERIFYING": "info",
        "COMPLETED": "success",
        "FAILED": "error",
        "BLOCKED": "warning",
        "CANCELLED": "warning",
    }.get(str(state or "").upper(), "muted")


class Themed(Static):
    """Static whose Rich content is rebuilt from the active palette.

    All colours come from the live ``app.palette`` so theme switches repaint
    without restarting the screen or duplicating text.
    """

    def __init__(self, builder: Callable[[CyberPalette], Text] | None = None, **kwargs):
        kwargs.setdefault("markup", False)
        super().__init__("", **kwargs)
        self._builder = builder

    def set_builder(self, builder: Callable[[CyberPalette], Text] | None) -> None:
        self._builder = builder
        self.refresh()

    def render(self) -> Text:
        if self._builder is None:
            return Text("")
        try:
            palette = self.app.palette
        except Exception:  # noqa: BLE001 - render can run before mount
            palette = COPPER
        return self._builder(palette)


def mode_chip_text(
    palette: CyberPalette, mode: str, *, active: bool, ascii_only: bool = False
) -> Text:
    label = str(mode or "ask").upper()
    marker = ">" if ascii_only else "▸"
    text = Text()
    if active:
        text.append(
            f"{marker} {label}", style=f"bold {palette.on_accent} on {palette.copper}"
        )
    else:
        text.append(f"  {label}", style=palette.muted)
    return text


def mode_summary_text(palette: CyberPalette, mode: str, state: UIState) -> Text:
    key = str(mode or "ask").lower()
    out = Text()
    out.append(f"{key}", style=rich_style(palette, "copper", bold=True))
    out.append(f" · {mode_label(key)}", style=palette.muted)
    return out
