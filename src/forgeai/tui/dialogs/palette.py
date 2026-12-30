"""Searchable command palette backed only by the real slash-command registry."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from ..events import COMMAND_CATALOG, CommandEntry, filter_commands
from ..themes.tokens import CyberPalette
from ..widgets.base import Themed, rich_style
from .base import CyberModal, SearchInput, dialog_title, safe_ascii


class _PaletteTitle(Themed):
    def render(self) -> Text:
        return self.screen.build_title(self.app.palette)  # type: ignore[attr-defined]


class _PaletteDetail(Themed):
    def render(self) -> Text:
        return self.screen.build_detail(self.app.palette)  # type: ignore[attr-defined]


class _PaletteFooter(Themed):
    def render(self) -> Text:
        return self.screen.build_footer(self.app.palette)  # type: ignore[attr-defined]


class CommandPalette(CyberModal):
    """Every entry is a real command from the shared registry."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "palette-modal"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.entries: list[CommandEntry] = []

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card palette-card"):
            yield _PaletteTitle(classes="dialog-title", markup=False)
            yield SearchInput(
                placeholder="Search commands by name or description",
                id="palette-search",
                classes="dialog-search",
            )
            yield OptionList(
                id="palette-list", compact=True, markup=False, classes="palette-list"
            )
            yield _PaletteDetail(classes="palette-detail", markup=False)
            yield _PaletteFooter(classes="dialog-footer", markup=False)

    def on_mount(self) -> None:
        self._apply_filter("")
        self.query_one("#palette-search", SearchInput).focus()

    def _apply_filter(self, query: str) -> None:
        self.entries = filter_commands(query)
        popup = self.query_one("#palette-list", OptionList)
        popup.clear_options()
        palette = self.app.palette
        for index, entry in enumerate(self.entries):
            label = Text(no_wrap=True, overflow="ellipsis")
            label.append(
                f" {entry.name:<11}", style=rich_style(palette, "copper", bold=True)
            )
            if entry.args:
                label.append(f" {entry.args:<10}", style=palette.muted)
            else:
                label.append(f" {'':<10}", style=palette.muted)
            label.append("  " + entry.description, style=palette.secondary)
            popup.add_option(Option(label, id=f"cmd-{index}"))
        if self.entries:
            popup.highlighted = 0
        self._refresh_detail()

    def _selected(self) -> CommandEntry | None:
        if not self.entries:
            return None
        popup = self.query_one("#palette-list", OptionList)
        index = popup.highlighted
        if index is None or index < 0 or index >= len(self.entries):
            return self.entries[0]
        return self.entries[index]

    def _refresh_detail(self) -> None:
        self.query_one(_PaletteDetail).refresh()

    # -- rendering -----------------------------------------------------
    def build_title(self, palette: CyberPalette) -> Text:
        out = dialog_title(
            palette,
            "Command palette",
            f"{len(COMMAND_CATALOG)} commands",
            ascii_only=safe_ascii(self.app),
        )
        return out

    def build_detail(self, palette: CyberPalette) -> Text:
        entry = self._selected()
        out = Text(no_wrap=True, overflow="ellipsis")
        if entry is None:
            out.append(
                "No registered command matches this search.",
                style=rich_style(palette, "warning", bold=True),
            )
            return out
        out.append("USAGE  ", style=rich_style(palette, "muted", bold=True))
        out.append(entry.usage, style=rich_style(palette, "copper", bold=True))
        out.append("   ")
        if entry.insert_only:
            out.append(
                "INSERTS INTO COMPOSER", style=rich_style(palette, "info", bold=True)
            )
        else:
            out.append("RUN COMMAND", style=rich_style(palette, "secondary", bold=True))
        out.append("\n")
        out.append(entry.description, style=palette.secondary)
        return out

    def build_footer(self, palette: CyberPalette) -> Text:
        width = self.app.size.width
        if width >= 80:
            text = "Type to filter · Up/Down navigate · Enter choose · Esc close"
        elif width >= 56:
            text = "Type to filter · Up/Down · Enter choose · Esc close"
        else:
            text = "Type · Enter · Esc close"
        return Text(text, style=palette.muted, no_wrap=True, overflow="ellipsis")

    # -- events --------------------------------------------------------
    def on_input_changed(self, event: SearchInput.Changed) -> None:
        if event.input.id == "palette-search":
            self._apply_filter(event.value)

    def on_input_submitted(self, event: SearchInput.Submitted) -> None:
        if event.input.id != "palette-search":
            return
        event.stop()
        self._choose_selected()

    def on_search_input_navigate(self, event: SearchInput.Navigate) -> None:
        event.stop()
        popup = self.query_one("#palette-list", OptionList)
        if not self.entries:
            return
        current = popup.highlighted if popup.highlighted is not None else 0
        popup.highlighted = max(
            0, min(len(self.entries) - 1, current + event.direction)
        )
        popup.scroll_to_highlight()
        self._refresh_detail()

    def on_option_list_option_highlighted(
        self, event: OptionList.OptionHighlighted
    ) -> None:
        if event.option_list.id == "palette-list":
            self._refresh_detail()

    def _choose_selected(self) -> None:
        entry = self._selected()
        if entry is not None:
            self.dismiss(entry)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id != "palette-list":
            return
        event.stop()
        index = event.option_index
        if 0 <= index < len(self.entries):
            self.dismiss(self.entries[index])
