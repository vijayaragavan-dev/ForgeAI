"""Local session browser: metadata, read-only resume, forget, workspace, new task.

The browser never touches storage. It receives only the rows the controller
already read (``ui.sessions(rows, workspace)``) and returns an action which
the app turns into a real slash command handled by the same controller.
"""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, OptionList
from textual.widgets.option_list import Option

from ...ui import clean
from ..state import display_path, friendly_time
from ..themes.tokens import CyberPalette
from ..widgets.base import Themed, rich_style, tone_symbol
from .base import CyberModal, SearchInput, dialog_title, safe_ascii


def _value(row, key: str, default: str = "") -> str:
    try:
        value = row[key]
    except (KeyError, IndexError, TypeError):
        value = getattr(row, key, default)
    if value is None:
        return default
    return clean(str(value))


class _SessionTitle(Themed):
    def render(self) -> Text:
        return self.screen.build_title(self.app.palette)  # type: ignore[attr-defined]


class _SessionDetail(Themed):
    def render(self) -> Text:
        return self.screen.build_detail(self.app.palette)  # type: ignore[attr-defined]


class _SessionFooter(Themed):
    def render(self) -> Text:
        return self.screen.build_footer(self.app.palette)  # type: ignore[attr-defined]


class SessionBrowser(CyberModal):
    """Read-only browser over rows supplied by the controller."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "sessions-modal"

    def __init__(self, rows, workspace: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.workspace = str(workspace or "")
        self.entries: list[dict[str, str]] = []
        for row in list(rows or []):
            self.entries.append(
                {
                    "id": _value(row, "id"),
                    "mode": _value(row, "mode"),
                    "model": _value(row, "model"),
                    "status": _value(row, "status"),
                    "updated": friendly_time(_value(row, "updated_at")),
                }
            )
        self.matches: list[dict[str, str]] = []
        self.message = ""

    def negative_result(self):
        return None

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card sessions-card"):
            yield _SessionTitle(classes="dialog-title", markup=False)
            if self.entries:
                yield SearchInput(
                    placeholder="Filter sessions…",
                    id="session-search",
                    classes="dialog-search",
                )
            yield OptionList(
                id="session-list", compact=True, markup=False, classes="session-list"
            )
            with VerticalScroll(id="session-detail-scroll", classes="detail-scroll"):
                yield _SessionDetail(classes="detail-body", markup=False)
            yield _SessionFooter(classes="dialog-footer", markup=False)
            with Horizontal(classes="dialog-buttons"):
                yield Button(
                    "Resume", id="session-resume", compact=True, variant="primary"
                )
                yield Button("Forget", id="session-forget", compact=True)
                yield Button("New task", id="session-new", compact=True)
            with Horizontal(classes="dialog-buttons"):
                yield Button("Clear prior", id="session-clear", compact=True)
                yield Button("Workspace", id="session-workspace", compact=True)
                yield Button("Close [Esc]", id="session-close", compact=True)

    def on_mount(self) -> None:
        self._apply_filter("")
        if self.entries:
            self.query_one("#session-search").focus()
        else:
            self.query_one("#session-list", OptionList).display = False
            self.query_one("#session-workspace", Button).focus()
        self._sync_buttons()

    # -- filtering / selection ----------------------------------------
    def _matches(self, entry: dict[str, str], needle: str) -> bool:
        if not needle:
            return True
        return needle in " ".join(entry.values()).lower()

    def _apply_filter(self, query: str) -> None:
        needle = str(query or "").strip().lower()
        self.matches = [entry for entry in self.entries if self._matches(entry, needle)]
        popup = self.query_one("#session-list", OptionList)
        popup.clear_options()
        palette = self.app.palette
        for index, entry in enumerate(self.matches):
            label = Text(no_wrap=True, overflow="ellipsis")
            label.append(
                " " + (entry["id"] or "(no id)"),
                style=rich_style(palette, "text", bold=True),
            )
            label.append(
                f"   {entry['mode'] or '-'}",
                style=rich_style(palette, "copper", bold=True),
            )
            label.append(f"   {entry['status'] or '-'}", style=palette.secondary)
            label.append(f"   {entry['updated'] or '-'}", style=palette.muted)
            popup.add_option(Option(label, id=f"session-{index}"))
        if self.matches:
            popup.highlighted = 0
        self._refresh_detail()

    def _selected(self) -> dict[str, str] | None:
        if not self.matches:
            return None
        popup = self.query_one("#session-list", OptionList)
        index = popup.highlighted
        if index is None or index < 0 or index >= len(self.matches):
            index = 0
        return self.matches[index]

    def _sync_buttons(self) -> None:
        has_selection = bool(self.matches)
        for button_id in ("#session-resume", "#session-forget"):
            self.query_one(button_id, Button).disabled = not has_selection

    def _refresh_detail(self) -> None:
        self._sync_buttons()
        self.query_one(_SessionDetail).refresh(layout=True)

    def _flash(self, message: str) -> None:
        self.message = message
        self.query_one(_SessionFooter).refresh()
        self.query_one(_SessionDetail).refresh()

    # -- rendering -----------------------------------------------------
    def build_title(self, palette: CyberPalette) -> Text:
        ascii_only = safe_ascii(self.app)
        out = dialog_title(
            palette,
            "Local sessions",
            f"{len(self.entries)} in this workspace · history only",
            ascii_only=ascii_only,
        )
        out.append("\n")
        out.append("Workspace  ", style=rich_style(palette, "muted", bold=True))
        out.append(
            display_path(self.workspace) if self.workspace else "not reported",
            style=palette.secondary,
        )
        out.append("   ", style=palette.muted)
        out.append("Resume opens read-only context in Ask mode.", style=palette.muted)
        return out

    def build_detail(self, palette: CyberPalette) -> Text:
        entry = self._selected()
        out = Text()
        if entry is None:
            if self.entries:
                out.append(
                    "No session matches this filter.",
                    style=rich_style(palette, "warning", bold=True),
                )
                out.append(
                    "\nClear the filter or press Esc to close.", style=palette.muted
                )
            else:
                out.append(
                    "No sessions in this workspace.",
                    style=rich_style(palette, "warning", bold=True),
                )
                out.append(
                    "\nStart a task to create local history, or choose Workspace to open another project "
                    "folder. Nothing was changed.",
                    style=palette.secondary,
                )
            return out
        out.append(
            "SESSION METADATA", style=rich_style(palette, "muted_copper", bold=True)
        )
        out.append("\n")
        rows = [
            ("Session ID", entry["id"] or "not reported"),
            ("Mode", entry["mode"] or "not reported"),
            ("Model", entry["model"] or "not reported"),
            ("Status", entry["status"] or "not reported"),
            ("Updated", entry["updated"] or "not reported"),
        ]
        for label, value in rows:
            out.append(f"{label:<12}", style=rich_style(palette, "muted", bold=True))
            out.append(
                value,
                style=palette.text if label == "Session ID" else palette.secondary,
            )
            out.append("\n")
        out.append("\n")
        out.append(
            "READ-ONLY RESUME", style=rich_style(palette, "muted_copper", bold=True)
        )
        out.append("\n")
        out.append(
            "Resume loads a preview in Ask. Past edits and commands are never replayed.",
            style=palette.secondary,
        )
        out.append("\n\n")
        out.append(
            "Forget requires typing yes before deleting the session and its undo snapshots.",
            style=palette.muted,
        )
        return out

    def build_footer(self, palette: CyberPalette) -> Text:
        ascii_only = safe_ascii(self.app)
        out = Text(no_wrap=True, overflow="ellipsis")
        if self.message:
            out.append(
                f"{tone_symbol('warning', ascii_only)} ",
                style=rich_style(palette, "warning", bold=True),
            )
            out.append(self.message + "  ", style=palette.secondary)
        width = self.app.size.width
        if width >= 92:
            text = (
                "Type to filter  ·  Up/Down navigate  ·  Enter = Resume read-only  ·  "
                "Tab buttons  ·  Esc close"
            )
        elif width >= 58:
            text = "Type filter · Up/Down · Enter Resume · Tab buttons · Esc close"
        else:
            text = "Up/Down · Enter Resume · Esc close"
        out.append(text, style=palette.muted)
        return out

    # -- result helpers ------------------------------------------------
    def _choose(self, action: str, sid: str | None = None) -> None:
        self.dismiss((action, sid))

    def _resume(self) -> None:
        entry = self._selected()
        if entry is None:
            self._flash("No session selected. Choose Workspace or start a new task.")
            return
        self._choose("resume", entry["id"])

    def _forget(self) -> None:
        entry = self._selected()
        if entry is None:
            self._flash("No session selected to forget.")
            return
        self._choose("forget", entry["id"])

    # -- events --------------------------------------------------------
    def on_input_changed(self, event: SearchInput.Changed) -> None:
        if event.input.id == "session-search":
            self._apply_filter(event.value)

    def on_input_submitted(self, event: SearchInput.Submitted) -> None:
        if event.input.id == "session-search":
            event.stop()
            self._resume()

    def on_search_input_navigate(self, event: SearchInput.Navigate) -> None:
        event.stop()
        popup = self.query_one("#session-list", OptionList)
        if not self.matches:
            return
        current = popup.highlighted if popup.highlighted is not None else 0
        popup.highlighted = max(
            0, min(len(self.matches) - 1, current + event.direction)
        )
        popup.scroll_to_highlight()
        self._refresh_detail()

    def on_option_list_option_highlighted(
        self, event: OptionList.OptionHighlighted
    ) -> None:
        if event.option_list.id == "session-list":
            self._refresh_detail()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id != "session-list":
            return
        event.stop()
        self._resume()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        event.stop()
        if button_id == "session-resume":
            self._resume()
        elif button_id == "session-forget":
            self._forget()
        elif button_id == "session-new":
            self._choose("new")
        elif button_id == "session-clear":
            self._choose("clear")
        elif button_id == "session-workspace":
            self._choose("workspace")
        elif button_id == "session-close":
            self.dismiss(None)
