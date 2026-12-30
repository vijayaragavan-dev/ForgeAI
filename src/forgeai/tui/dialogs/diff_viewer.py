"""Full-patch Git diff viewer with per-file navigation and wide-only split view."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button

from ..state import display_path
from ..themes.tokens import CyberPalette
from ..widgets.base import Themed, rich_style
from .base import CyberModal, dialog_title, safe_ascii
from .diffrender import (
    change_letter,
    diff_summary,
    fallback_lines,
    parse_diff,
    render_file_split,
    render_file_unified,
)

SPLIT_MIN_WIDTH = 160


class _DiffBody(Themed):
    """Live-rendered diff content reflecting current file and view mode."""

    _key = None

    def render(self) -> Text:
        view = self.screen
        key = (
            view.index,
            view.raw,
            view.split,
            self.app.size.width if view.split else None,
            self.app.palette.key,
        )
        if self._key != key:
            self._body = view.render_body(self.app.palette)
            self._key = key
        return self._body


class _DiffHeader(Themed):
    def render(self) -> Text:
        return self.screen.render_header(self.app.palette)  # type: ignore[attr-defined]


class _DiffFooter(Themed):
    def render(self) -> Text:
        return self.screen.render_footer(self.app.palette)  # type: ignore[attr-defined]


class DiffViewer(CyberModal):
    """Read-only Git diff viewer. Never mutates files or truncates the patch."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "diff-modal"

    BINDINGS = (
        Binding("escape", "cancel", "Close", show=False),
        Binding("left", "previous", "Previous file", show=False),
        Binding("[", "previous", "Previous file", show=False),
        Binding("right", "next", "Next file", show=False),
        Binding("]", "next", "Next file", show=False),
        Binding("s", "toggle_split", "Toggle split", show=False),
        Binding("r", "toggle_raw", "Raw patch", show=False),
    )

    def __init__(self, status: str, output: str, **kwargs):
        super().__init__(**kwargs)
        self.status_text = str(status or "").strip() or "unknown"
        self.raw_text = str(output or "")
        self.files = parse_diff(self.raw_text)
        self.index = 0
        self.split = False
        self.raw = False
        self.message = ""
        self._flash_token = 0

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card diff-card"):
            yield _DiffHeader(classes="dialog-title", markup=False)
            with VerticalScroll(id="diff-scroll", classes="diff-scroll"):
                yield _DiffBody(classes="diff-body", markup=False)
            yield _DiffFooter(classes="dialog-footer", markup=False)
            with Horizontal(classes="dialog-buttons"):
                yield Button("Prev [", id="diff-prev", compact=True)
                yield Button("Next ]", id="diff-next", compact=True)
                yield Button("Split (s)", id="diff-split", compact=True)
                yield Button("Close", id="diff-close", compact=True)

    def on_mount(self) -> None:
        self._sync_buttons()
        self.query_one("#diff-scroll", VerticalScroll).focus()

    # -- state ---------------------------------------------------------
    def _current(self):
        if not self.files:
            return None
        return self.files[self.index]

    def _refresh_all(self) -> None:
        self._sync_buttons()
        for widget in self.query(Themed):
            widget.refresh(layout=True)

    def _sync_buttons(self) -> None:
        self.query_one("#diff-prev", Button).disabled = (
            self.raw or self.index <= 0 or not self.files
        )
        self.query_one("#diff-next", Button).disabled = (
            self.raw or self.index >= len(self.files) - 1
        )
        split_button = self.query_one("#diff-split", Button)
        split_button.disabled = (
            self.raw or self.app.size.width < SPLIT_MIN_WIDTH or not self.files
        )

    def _flash(self, message: str) -> None:
        self.message = message
        self._flash_token += 1
        token = self._flash_token

        def clear() -> None:
            if token == self._flash_token:
                self.message = ""
                self.query_one(_DiffFooter).refresh()

        self.set_timer(4.0, clear)
        self.query_one(_DiffFooter).refresh()

    # -- rendering -----------------------------------------------------
    def render_header(self, palette: CyberPalette) -> Text:
        ascii_only = safe_ascii(self.app)
        out = dialog_title(palette, "Git diff", "READ-ONLY", ascii_only=ascii_only)
        out.append("\n")
        workspace = getattr(self.app.state, "workspace_root", None)
        if workspace:
            out.append("Workspace  ", style=rich_style(palette, "muted", bold=True))
            out.append(display_path(workspace), style=palette.secondary)
            out.append("   ")
        out.append("Git status  ", style=rich_style(palette, "muted", bold=True))
        out.append(self.status_text, style=palette.text)
        out.append("\n")
        out.append("Summary  ", style=rich_style(palette, "muted", bold=True))
        out.append(diff_summary(self.raw_text, self.files), style=palette.secondary)
        out.append("\n")
        if self.raw:
            out.append("Raw patch  ·  all files", style=palette.secondary)
        elif self.files:
            out.append("Files  ", style=rich_style(palette, "muted", bold=True))
            first = max(0, self.index - 1) if self.app.size.width >= 90 else self.index
            count = 3 if self.app.size.width >= 90 else 1
            for position, item in enumerate(
                self.files[first : first + count], start=first
            ):
                if position > first:
                    out.append("   ")
                style = (
                    f"bold {palette.highlight} on {palette.elevated}"
                    if position == self.index
                    else palette.secondary
                )
                name = item.path or "(unknown)"
                if len(name) > 26:
                    name = "..." + name[-23:]
                out.append(
                    f" {position + 1}:{change_letter(item)} {name} ",
                    style=style,
                )
            out.append("\n")
            out.append(
                f"Viewing file {self.index + 1} of {len(self.files)} · "
                + ("split view (wide)" if self.split else "unified view"),
                style=palette.muted,
            )
        else:
            out.append("Files  none parsed from patch", style=palette.muted)
        return out

    def render_body(self, palette: CyberPalette) -> Text:
        if self.raw:
            return fallback_lines(self.raw_text, palette)
        if not self.files:
            cleaned = self.raw_text.strip()
            if not cleaned:
                return Text("No diff output was returned.", style=palette.muted)
            out = Text()
            out.append(
                "Raw patch (no unified-diff file headers parsed)\n",
                style=rich_style(palette, "muted", bold=True),
            )
            out.append_text(fallback_lines(self.raw_text, palette))
            return out
        item = self.files[self.index]
        width = self.app.size.width
        if self.split and width >= SPLIT_MIN_WIDTH:
            return render_file_split(item, palette, int(width * 0.94))
        return render_file_unified(item, palette)

    def render_footer(self, palette: CyberPalette) -> Text:
        out = Text(no_wrap=True, overflow="ellipsis")
        if self.message:
            out.append(
                self.message + "\n", style=rich_style(palette, "warning", bold=True)
            )
        width = self.app.size.width
        if self.raw:
            text = "r return to files · Esc close"
        elif width >= 96:
            text = "[ ] files  ·  r raw patch  ·  s split (160+ cols)  ·  PgUp/PgDn scroll  ·  Esc close"
        elif width >= 60:
            text = "[ ] files · r raw · Up/Down scroll · Esc close"
        else:
            text = "[ ] files · r raw · Esc close"
        out.append(text, style=palette.muted)
        return out

    # -- actions -------------------------------------------------------
    def _scroll_top(self) -> None:
        self.query_one("#diff-scroll", VerticalScroll).scroll_home(animate=False)

    def action_previous(self) -> None:
        if self.raw or not self.files or self.index <= 0:
            return
        self.index -= 1
        self._scroll_top()
        self._refresh_all()

    def action_next(self) -> None:
        if self.raw or not self.files or self.index >= len(self.files) - 1:
            return
        self.index += 1
        self._scroll_top()
        self._refresh_all()

    def action_toggle_raw(self) -> None:
        self.raw = not self.raw
        self._scroll_top()
        self._refresh_all()

    def action_toggle_split(self) -> None:
        if self.raw or not self.files:
            return
        if self.app.size.width < SPLIT_MIN_WIDTH:
            self.split = False
            self._flash(
                "Split view needs a terminal at least 160 columns wide; unified view stays active."
            )
            self._refresh_all()
            return
        self.split = not self.split
        self._scroll_top()
        self._refresh_all()

    def handle_resize(self, event) -> None:
        if not self.is_mounted:
            return
        if self.split and self.app.size.width < SPLIT_MIN_WIDTH:
            self.split = False
        self._refresh_all()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "diff-prev":
            self.action_previous()
        elif button_id == "diff-next":
            self.action_next()
        elif button_id == "diff-split":
            self.action_toggle_split()
        elif button_id == "diff-close":
            self.action_cancel()
