"""Shared modal base, labels and small Rich builders for CyberForge dialogs."""

from __future__ import annotations

from rich.text import Text
from textual.binding import Binding
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Input

from ..themes.tokens import CyberPalette
from ..widgets.base import rich_style, tone_symbol


class SearchInput(Input):
    """Single-line search field that forwards Up/Down to a result list."""

    class Navigate(Message):
        def __init__(self, direction: int) -> None:
            self.direction = direction
            super().__init__()

    def __init__(self, **kwargs):
        kwargs.setdefault("compact", True)
        super().__init__(**kwargs)

    def on_key(self, event) -> None:
        if event.key in ("down", "up"):
            event.stop()
            event.prevent_default()
            self.post_message(self.Navigate(1 if event.key == "down" else -1))
            return


def safe_ascii(app) -> bool:
    return bool(getattr(app, "ascii_only", False))


def dialog_title(
    palette: CyberPalette, title: str, right: str = "", *, ascii_only: bool = False
) -> Text:
    out = Text(no_wrap=True, overflow="ellipsis")
    mark = "[*]" if ascii_only else "◆"
    out.append(f"{mark} ", style=rich_style(palette, "copper", bold=True))
    out.append(title.upper(), style=rich_style(palette, "copper", bold=True))
    if right:
        out.append("   ")
        out.append(f"[{right}]", style=rich_style(palette, "muted_copper", bold=True))
    return out


def key_value_text(
    palette: CyberPalette, rows: list[tuple[str, str]], *, label_width: int = 14
) -> Text:
    out = Text()
    for index, (label, value) in enumerate(rows):
        if index:
            out.append("\n")
        if label:
            out.append(
                f"{label:<{label_width}}", style=rich_style(palette, "muted", bold=True)
            )
        out.append(str(value), style=palette.text)
    return out


def warning_line(
    palette: CyberPalette, text: str, *, ascii_only: bool = False, tone: str = "warning"
) -> Text:
    out = Text()
    out.append(
        f"{tone_symbol(tone, ascii_only)} ", style=rich_style(palette, tone, bold=True)
    )
    out.append(str(text), style=palette.secondary)
    return out


class CyberModal(ModalScreen):
    """ModalScreen with Esc -> safe cancel and a predictable default result."""

    DEFAULT_RESULT = None
    MODAL_CLASS = ""

    BINDINGS = (Binding("escape", "cancel", "Cancel", show=False),)

    def __init__(self, *args, **kwargs):
        classes = kwargs.pop("classes", "")
        base = "cyber-modal"
        if self.MODAL_CLASS:
            base += " " + self.MODAL_CLASS
        if classes:
            base += " " + classes
        super().__init__(*args, classes=base, **kwargs)

    def negative_result(self):
        """Safe result used by Escape, Ctrl+C, Ctrl+Q or app close."""
        return self.DEFAULT_RESULT

    def action_cancel(self) -> None:
        self.dismiss(self.negative_result())

    def flash(self, message: str, seconds: float = 3.0) -> None:
        """Transient message for modal-local validation hints."""
        setter = getattr(self, "set_flash", None)
        if callable(setter):
            setter(message)
            return

    def on_resize(self, event) -> None:
        handler = getattr(self, "handle_resize", None)
        if callable(handler):
            handler(event)
