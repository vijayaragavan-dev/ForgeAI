"""Searchable installed local-model selector.

Displays only fields extracted from ``ModelInfo`` by the adapter; it never
downloads, installs or auto-selects anything.
"""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from ..themes.tokens import CyberPalette
from ..widgets.base import Themed, rich_style, tone_symbol
from .base import CyberModal, SearchInput, dialog_title, safe_ascii


class _ModelTitle(Themed):
    def render(self) -> Text:
        return self.screen.build_title(self.app.palette)  # type: ignore[attr-defined]


class _ModelDetails(Themed):
    def render(self) -> Text:
        return self.screen.build_details(self.app.palette)  # type: ignore[attr-defined]


class _ModelFooter(Themed):
    def render(self) -> Text:
        return self.screen.build_footer(self.app.palette)  # type: ignore[attr-defined]


class ModelSelector(CyberModal):
    """Searchable list of installed models with real metadata only."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "model-modal"

    def __init__(
        self, models: list[dict], current: str, runtime: str = "ready", **kwargs
    ):
        super().__init__(**kwargs)
        self.models = list(models or [])
        self.current = str(current or "")
        self.runtime = str(runtime or "unknown")
        self.matches: list[dict] = []

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card model-card"):
            yield _ModelTitle(classes="dialog-title", markup=False)
            yield SearchInput(
                placeholder="Filter installed models…",
                id="model-search",
                classes="dialog-search",
            )
            with Horizontal(classes="model-panes"):
                yield OptionList(
                    id="model-list", compact=True, markup=False, classes="model-list"
                )
                with VerticalScroll(id="model-details-scroll", classes="detail-scroll"):
                    yield _ModelDetails(classes="detail-body", markup=False)
            yield _ModelFooter(classes="dialog-footer", markup=False)

    def on_mount(self) -> None:
        self._apply_filter("")
        self.query_one("#model-search", SearchInput).focus()

    # -- filtering -----------------------------------------------------
    def _matches(self, item: dict, needle: str) -> bool:
        if not needle:
            return True
        haystack = " ".join(
            str(item.get(key, "") or "")
            for key in ("name", "size", "quant", "family", "caps")
        ).lower()
        return needle in haystack

    def _apply_filter(self, query: str) -> None:
        needle = str(query or "").strip().lower()
        self.matches = [item for item in self.models if self._matches(item, needle)]
        popup = self.query_one("#model-list", OptionList)
        popup.clear_options()
        palette = self.app.palette
        for position, item in enumerate(self.matches):
            label = Text(no_wrap=True, overflow="ellipsis")
            marker = "*" if item.get("name") == self.current else " "
            label.append(f" {marker} ", style=rich_style(palette, "copper", bold=True))
            label.append(
                str(item.get("name", "")), style=rich_style(palette, "text", bold=True)
            )
            label.append(
                f"   {item.get('size', 'size not reported')}", style=palette.secondary
            )
            caps = str(item.get("caps", "") or "caps not reported")
            label.append(f"   {caps}", style=palette.muted)
            if item.get("research"):
                label.append(
                    "   [RESEARCH ONLY]",
                    style=rich_style(palette, "warning", bold=True),
                )
            popup.add_option(Option(label, id=f"model-{position}"))
        if self.matches:
            highlight = 0
            for position, item in enumerate(self.matches):
                if item.get("name") == self.current:
                    highlight = position
                    break
            popup.highlighted = highlight
            if popup.has_focus:
                popup.scroll_to_highlight()
        self._refresh_details()

    def _selected(self) -> dict | None:
        if not self.matches:
            return None
        popup = self.query_one("#model-list", OptionList)
        index = popup.highlighted
        if index is None or index < 0 or index >= len(self.matches):
            index = 0
        return self.matches[index]

    def _refresh_details(self) -> None:
        self.query_one(_ModelDetails).refresh(layout=True)

    # -- rendering -----------------------------------------------------
    def build_title(self, palette: CyberPalette) -> Text:
        ascii_only = safe_ascii(self.app)
        out = dialog_title(
            palette,
            "Select local model",
            "session only · never auto-downloaded",
            ascii_only=ascii_only,
        )
        out.append("\n")
        out.append("Installed  ", style=rich_style(palette, "muted", bold=True))
        out.append(
            f"{len(self.models)} listed by local Ollama", style=palette.secondary
        )
        out.append("   Current  ", style=rich_style(palette, "muted", bold=True))
        out.append(
            self.current or "not selected", style=rich_style(palette, "text", bold=True)
        )
        out.append("   Runtime  ", style=rich_style(palette, "muted", bold=True))
        out.append(self.runtime, style=palette.secondary)
        return out

    def build_details(self, palette: CyberPalette) -> Text:
        item = self._selected()
        ascii_only = safe_ascii(self.app)
        if item is None:
            out = Text()
            if self.models:
                out.append(
                    "No installed local model matches this search.\n",
                    style=rich_style(palette, "warning", bold=True),
                )
                out.append(
                    "Clear the search or press Esc to cancel. No download starts.",
                    style=palette.muted,
                )
            else:
                out.append(
                    "No local models found.\n",
                    style=rich_style(palette, "warning", bold=True),
                )
                out.append(
                    "Install a model with Ollama, then run forgeai setup. "
                    "Nothing is downloaded automatically.",
                    style=palette.secondary,
                )
            return out
        out = Text()
        out.append("DETAILS", style=rich_style(palette, "muted_copper", bold=True))
        out.append(
            "  " + str(item.get("name", "")),
            style=rich_style(palette, "text", bold=True),
        )
        out.append("\n")
        for label, value in item.get("details", []):
            out.append(f"{label!s:<16}", style=rich_style(palette, "muted", bold=True))
            tone = palette.text
            if label == "Research-only" and str(value).lower().startswith("yes"):
                tone = palette.warning
            elif label == "Current" and str(value).lower().startswith("yes"):
                tone = palette.success
            elif label == "Tool calls" and "chat-only" in str(value):
                tone = palette.warning
            out.append(str(value), style=tone)
            out.append("\n")
        if item.get("research"):
            out.append("\n")
            out.append(
                f"{tone_symbol('warning', ascii_only)} ",
                style=rich_style(palette, "warning", bold=True),
            )
            out.append(
                "GPT-OSS is research-only. Select a different installed model.",
                style=palette.secondary,
            )
        return out

    def build_footer(self, palette: CyberPalette) -> Text:
        width = self.app.size.width
        out = Text(no_wrap=True, overflow="ellipsis")
        if width >= 84:
            text = "Type to search  ·  Up/Down navigate  ·  Enter select  ·  Esc cancel"
        elif width >= 56:
            text = "Type to filter · Enter select · Esc cancel"
        else:
            text = "Enter select · Esc cancel"
        out.append(text, style=palette.muted)
        return out

    # -- events --------------------------------------------------------
    def on_input_changed(self, event: SearchInput.Changed) -> None:
        if event.input.id == "model-search":
            self._apply_filter(event.value)

    def on_input_submitted(self, event: SearchInput.Submitted) -> None:
        if event.input.id != "model-search":
            return
        event.stop()
        self._select_highlighted()

    def on_search_input_navigate(self, event: SearchInput.Navigate) -> None:
        event.stop()
        popup = self.query_one("#model-list", OptionList)
        if not self.matches:
            return
        current = popup.highlighted if popup.highlighted is not None else 0
        new_index = max(0, min(len(self.matches) - 1, current + event.direction))
        popup.highlighted = new_index
        popup.scroll_to_highlight()
        self._refresh_details()

    def on_option_list_option_highlighted(
        self, event: OptionList.OptionHighlighted
    ) -> None:
        if event.option_list.id == "model-list":
            self._refresh_details()

    def _select_highlighted(self) -> None:
        item = self._selected()
        if item is not None and not item.get("research"):
            self.dismiss(str(item.get("name", "")))
        elif item is not None:
            self.query_one("#model-details-scroll").scroll_end(animate=False)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id != "model-list":
            return
        event.stop()
        if 0 <= event.option_index < len(self.matches):
            event.option_list.highlighted = event.option_index
            self._select_highlighted()
