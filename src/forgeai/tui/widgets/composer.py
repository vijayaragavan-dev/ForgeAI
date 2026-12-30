"""Persistent composer: multiline editor, prompt history, slash completion, mode rail."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import OptionList, TextArea
from textual.widgets.option_list import Option

from ...ui import clean
from ..events import (
    CommandEntry,
    command_query,
    filter_commands,
)
from ..state import MODE_ORDER
from ..themes.tokens import CyberPalette
from .base import Themed, mode_chip_text, rich_style

PLACEHOLDER = "Describe a task, paste code, or press / for commands…"
PLACEHOLDER_ASCII = "Describe a task, paste code, or press / for commands..."


class ModeRow(Themed):
    """Visible ASK / PLAN / BUILD indicator plus the active mode's safety legend."""

    def __init__(self, **kwargs):
        kwargs.setdefault("id", "mode-row")
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> Text:
        app = self.app
        state = app.state
        ascii_only = bool(getattr(app, "ascii_only", False))
        width = self.size.width or app.size.width
        active = str(state.mode or "ask").lower()
        out = Text(no_wrap=True, overflow="ellipsis")
        for index, key in enumerate(MODE_ORDER):
            if index:
                out.append("  ")
            out.append_text(
                mode_chip_text(
                    palette, key, active=key == active, ascii_only=ascii_only
                )
            )
        out.append("   ")
        legend = {
            "ask": "Read-only  ·  Ask questions or explore your project",
            "plan": "Read-only  ·  Review a plan before making changes",
            "build": "Approval required for each plan, edit and command",
        }.get(active, "")
        short = {
            "ask": "read-only Q&A",
            "plan": "read-only planning",
            "build": "approval-gated",
        }.get(active, "")
        if width - out.cell_len >= len(legend):
            out.append(legend, style=palette.secondary)
        elif width - out.cell_len >= len(short):
            out.append(short, style=palette.secondary)
        else:
            out.append(
                "approval" if active == "build" else "read-only",
                style=palette.secondary,
            )
        return out

    def refresh_mode(self) -> None:
        self.refresh()


class Composer(TextArea):
    """Multiline prompt editor with explicit, terminal-safe key handling."""

    class Submitted(Message):
        def __init__(self, value: str) -> None:
            self.value = value
            super().__init__()

    class SubmitBlocked(Message):
        pass

    class CompletionChanged(Message):
        def __init__(self, candidates: list[CommandEntry], index: int) -> None:
            self.candidates = candidates
            self.index = index
            super().__init__()

    class PaletteRequested(Message):
        pass

    def __init__(
        self,
        *,
        history: list[str] | None = None,
        **kwargs,
    ):
        kwargs.setdefault("id", "composer")
        super().__init__(
            "",
            compact=True,
            soft_wrap=True,
            show_line_numbers=False,
            tab_behavior="focus",
            placeholder=PLACEHOLDER,
            **kwargs,
        )
        self.prompts = list(history or [])
        self._history_index = len(self.prompts)
        self._draft_before_history = ""
        self.can_submit = False
        self.ascii_only = False
        self._completion: list[CommandEntry] = []
        self._completion_index = 0
        self._suppress_completion = False

    # -- public API ----------------------------------------------------
    @property
    def completion_visible(self) -> bool:
        return bool(self._completion)

    def set_submit_enabled(self, enabled: bool) -> None:
        self.can_submit = bool(enabled)

    def set_text(self, text: str, *, focus: bool = True) -> None:
        """Fill the composer (quick starts and palette inserts); never submits."""
        self._suppress_completion = True
        try:
            self.load_text(str(text or ""))
            lines = str(text or "").count("\n")
            self.move_cursor((lines, len(str(text or "").rsplit("\n", 1)[-1])))
        finally:
            self._suppress_completion = False
        self._history_index = len(self.prompts)
        self._refresh_completion()
        if focus:
            self.focus()

    def clear_draft(self) -> None:
        self._suppress_completion = True
        try:
            self.clear()
        finally:
            self._suppress_completion = False
        self._history_index = len(self.prompts)
        self._draft_before_history = ""
        self._set_completion([], 0)

    def append_history(self, line: str) -> None:
        value = str(line or "")
        if not value.strip() or clean(value) != value:
            return
        if not self.prompts or self.prompts[-1] != value:
            self.prompts.append(value)
            self.prompts = self.prompts[-100:]
        self._history_index = len(self.prompts)
        self._draft_before_history = ""

    # -- completion ----------------------------------------------------
    def _set_completion(self, candidates: list[CommandEntry], index: int) -> None:
        if index < 0 or index >= len(candidates):
            index = 0
        same = [entry.name for entry in candidates] == [
            entry.name for entry in self._completion
        ] and index == self._completion_index
        self._completion = list(candidates)
        self._completion_index = index
        if not same:
            self.post_message(self.CompletionChanged(list(candidates), index))

    def _refresh_completion(self) -> None:
        if self._suppress_completion:
            return
        text = self.text
        if not text.startswith("/") or any(ch.isspace() for ch in text) or "\n" in text:
            self._set_completion([], 0)
            return
        candidates = filter_commands(text)
        # Keep the selected command across re-filters where possible.
        current = (
            self._completion[self._completion_index].name
            if self._completion and 0 <= self._completion_index < len(self._completion)
            else ""
        )
        index = 0
        for position, entry in enumerate(candidates):
            if entry.name == current:
                index = position
                break
        self._set_completion(candidates, index)

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if event.text_area is self:
            self._refresh_completion()

    def navigate_completion(self, delta: int) -> None:
        if not self._completion:
            return
        index = (self._completion_index + delta) % len(self._completion)
        self._set_completion(self._completion, index)

    def accept_completion(self, index: int | None = None) -> bool:
        if not self._completion:
            return False
        position = self._completion_index if index is None else index
        if position < 0 or position >= len(self._completion):
            return False
        entry = self._completion[position]
        value = command_query(entry)
        self._suppress_completion = True
        try:
            self.load_text(value)
            self.move_cursor((0, len(value)))
        finally:
            self._suppress_completion = False
        self._set_completion([], 0)
        return True

    def dismiss_completion(self) -> bool:
        if not self._completion:
            return False
        self._set_completion([], 0)
        return True

    # -- history -------------------------------------------------------
    def _history_previous(self) -> None:
        if not self.prompts:
            return
        if self._history_index == len(self.prompts):
            self._draft_before_history = self.text
        if self._history_index > 0:
            self._history_index -= 1
            self._load_history_text(self.prompts[self._history_index])

    def _history_next(self) -> None:
        if not self.prompts:
            return
        if self._history_index < len(self.prompts) - 1:
            self._history_index += 1
            self._load_history_text(self.prompts[self._history_index])
        elif self._history_index < len(self.prompts):
            self._history_index = len(self.prompts)
            self._load_history_text(self._draft_before_history)

    def _load_history_text(self, value: str) -> None:
        self._suppress_completion = True
        try:
            self.load_text(value)
            rows = value.count("\n")
            self.move_cursor((rows, len(value.rsplit("\n", 1)[-1])))
        finally:
            self._suppress_completion = False
        self._set_completion([], 0)

    # -- submit --------------------------------------------------------
    def action_submit(self) -> None:
        value = self.text
        if not value.strip():
            return
        if not self.can_submit:
            self.post_message(self.SubmitBlocked())
            return
        self.post_message(self.Submitted(value))

    # -- key handling --------------------------------------------------
    def on_key(self, event) -> None:
        key = event.key
        if key == "enter":
            event.stop()
            event.prevent_default()
            self.action_submit()
            return
        if key == "ctrl+j":
            event.stop()
            event.prevent_default()
            if not self.read_only:
                self.insert("\n")
            return
        if key == "up":
            if self._completion:
                event.stop()
                event.prevent_default()
                self.navigate_completion(-1)
                return
            if self.cursor_at_first_line:
                event.stop()
                event.prevent_default()
                self._history_previous()
                return
            return
        if key == "down":
            if self._completion:
                event.stop()
                event.prevent_default()
                self.navigate_completion(1)
                return
            if self.cursor_at_last_line:
                event.stop()
                event.prevent_default()
                self._history_next()
                return
            return
        if key == "tab":
            if self._completion:
                event.stop()
                event.prevent_default()
                self.accept_completion()
                return
            return
        if key == "escape":
            if self._completion:
                event.stop()
                event.prevent_default()
                self.dismiss_completion()
                return
            return
        if event.character == "/" and not self.text and not self.read_only:
            event.stop()
            event.prevent_default()
            self.post_message(self.PaletteRequested())
            return


class ComposerDock(Vertical):
    """Mode rail, editor, inline slash completion and contextual hint rail."""

    def __init__(
        self,
        *,
        history: list[str] | None = None,
        **kwargs,
    ):
        kwargs.setdefault("id", "composer-dock")
        super().__init__(**kwargs)
        self._initial_history = list(history or [])

    def compose(self) -> ComposeResult:
        yield ModeRow()
        yield Composer(history=self._initial_history)
        yield OptionList(id="composer-completion", compact=True, markup=False)
        yield Themed(self._hint, id="composer-hint")

    @property
    def composer(self) -> Composer:
        return self.query_one(Composer)

    def on_mount(self) -> None:
        self.composer.ascii_only = bool(getattr(self.app, "ascii_only", False))
        if self.composer.ascii_only:
            self.composer.placeholder = PLACEHOLDER_ASCII
        self.query_one("#composer-completion", OptionList).display = False

    def refresh_all(self) -> None:
        self.query_one(ModeRow).refresh_mode()
        self.query_one("#composer-hint", Themed).refresh()

    def _render_completion(self, candidates: list[CommandEntry], index: int) -> None:
        popup = self.query_one("#composer-completion", OptionList)
        popup.clear_options()
        if not candidates:
            popup.display = False
            return
        try:
            palette = self.app.palette
        except Exception:  # noqa: BLE001
            from ..themes.tokens import COPPER as palette
        for entry in candidates:
            label = Text()
            label.append(entry.name, style=rich_style(palette, "copper", bold=True))
            if entry.args:
                label.append(f" {entry.args}", style=palette.muted)
            label.append("  " + entry.description, style=palette.secondary)
            popup.add_option(Option(label, id=f"completion-{entry.name}"))
        popup.display = True
        if candidates:
            popup.highlighted = max(0, min(index, len(candidates) - 1))

    def on_composer_completion_changed(self, event: Composer.CompletionChanged) -> None:
        self._render_completion(event.candidates, event.index)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id != "composer-completion":
            return
        event.stop()
        composer = self.composer
        try:
            index = event.option_index
        except Exception:  # noqa: BLE001
            index = None
        composer.accept_completion(index)

    def on_composer_palette_requested(self, event: Composer.PaletteRequested) -> None:
        event.stop()
        self.app.action_command_palette()

    def on_composer_submitted(self, event: Composer.Submitted) -> None:
        event.stop()
        self.app.submit_composer(event.value)

    def on_composer_submit_blocked(self, event: Composer.SubmitBlocked) -> None:
        event.stop()
        self.app.blocked_submit_notice()

    def _hint(self, palette: CyberPalette) -> Text:
        app = self.app
        state = app.state
        width = self.size.width or app.size.width
        out = Text(no_wrap=True, overflow="ellipsis")
        if state.waiting_approval:
            out.append(
                "Approval dialog open", style=rich_style(palette, "warning", bold=True)
            )
            out.append(
                "  ·  Reject is focused by default; Esc rejects; typed yes approves",
                style=palette.muted,
            )
            return out
        if state.reading:
            if width >= 86:
                text = "Enter Send  ·  Ctrl+J Newline  ·  Tab Complete  ·  Up/Down History  ·  Ctrl+Q Exit"
            elif width >= 56:
                text = "Enter Send · Ctrl+J Newline · / Commands · Ctrl+Q Exit"
            else:
                text = "Enter Send · Ctrl+J Newline · / Commands · Esc Dismiss"
            out.append(text, style=palette.muted)
            return out
        if state.busy or state.is_working():
            if width >= 94:
                tail = "draft stays in the composer until you send it"
                sep = "  ·  "
            elif width >= 56:
                tail = "draft kept"
                sep = " · "
            else:
                tail = ""
                sep = " · "
            out.append(
                "Task in progress", style=rich_style(palette, "warning", bold=True)
            )
            out.append(sep + "Ctrl+C ", style=palette.muted)
            out.append("request cancel", style=palette.secondary)
            if tail:
                out.append(sep + tail, style=palette.muted)
            return out
        out.append("Waiting for local engine…", style=palette.muted)
        return out
