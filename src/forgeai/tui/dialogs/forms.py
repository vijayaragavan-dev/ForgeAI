"""Explicit input dialogs: startup choice, consent, path entry and plan draft."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Input, OptionList, TextArea
from textual.widgets.option_list import Option

from ...ui import clean
from ..themes.tokens import CyberPalette
from ..widgets.base import Themed, rich_style, tone_symbol
from .base import CyberModal, SearchInput, dialog_title, safe_ascii


def normalize_options(options) -> list[tuple[str, str, str]]:
    """Normalise controller options exactly like the classic ``choose``."""
    normalized: list[tuple[str, str, str]] = []
    for option in options or []:
        if isinstance(option, (tuple, list)):
            if len(option) == 3:
                key, label, detail = option
            elif len(option) == 2:
                key, label = option
                detail = ""
            else:
                continue
        else:
            key, label, detail = option, str(option), ""
        normalized.append((str(key), clean(str(label)), clean(str(detail))))
    return normalized


class _FormTitle(Themed):
    def render(self) -> Text:
        return self.screen.build_title(self.app.palette)  # type: ignore[attr-defined]


class _FormBody(Themed):
    def render(self) -> Text:
        return self.screen.build_body(self.app.palette)  # type: ignore[attr-defined]


class _FormFooter(Themed):
    def render(self) -> Text:
        return self.screen.build_footer(self.app.palette)  # type: ignore[attr-defined]


class ChooseDialog(CyberModal):
    """Numbered choice list used by startup and workspace selection."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "choose-modal"

    def __init__(
        self,
        title: str,
        options,
        *,
        intro: str = "",
        allow_cancel: bool = True,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.title_text = clean(str(title or "Choose")) or "Choose"
        self.intro = clean(str(intro or ""))
        self.options = normalize_options(options)
        self.allow_cancel = bool(allow_cancel)
        self.matches: list[tuple[str, str, str]] = []

    def negative_result(self):
        return None

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card choose-card"):
            yield _FormTitle(classes="dialog-title", markup=False)
            yield _FormBody(classes="dialog-intro", markup=False)
            self._search = None
            if len(self.options) > 6:
                self._search = SearchInput(
                    placeholder="Filter choices…",
                    id="choose-search",
                    classes="dialog-search",
                )
                yield self._search
            yield OptionList(
                id="choose-list", compact=True, markup=False, classes="choose-list"
            )
            yield _FormFooter(classes="dialog-footer", markup=False)
            with Horizontal(classes="dialog-buttons"):
                if self.allow_cancel:
                    yield Button("Cancel [Esc]", id="choose-cancel", compact=True)
                yield Button(
                    "Select [Enter]",
                    id="choose-select",
                    compact=True,
                    variant="primary",
                )

    def on_mount(self) -> None:
        self._apply_filter("")
        self.query_one("#choose-list", OptionList).focus()

    def _apply_filter(self, query: str) -> None:
        needle = clean(str(query or "")).strip().lower()
        self.matches = [
            item
            for item in self.options
            if not needle or needle in f"{item[1]} {item[2]}".lower()
        ]
        popup = self.query_one("#choose-list", OptionList)
        popup.clear_options()
        palette = self.app.palette
        for index, (_key, label, detail) in enumerate(self.matches, 1):
            line = Text()
            line.append(
                f" {index:>2}. ", style=rich_style(palette, "copper", bold=True)
            )
            line.append(label, style=rich_style(palette, "text", bold=True))
            if detail:
                line.append("  — " + detail, style=palette.secondary)
            popup.add_option(Option(line, id=f"choose-{index}"))
        if self.matches:
            popup.highlighted = 0

    def _selected(self) -> tuple[str, str, str] | None:
        if not self.matches:
            return None
        popup = self.query_one("#choose-list", OptionList)
        index = popup.highlighted
        if index is None or index < 0 or index >= len(self.matches):
            index = 0
        return self.matches[index]

    def build_title(self, palette: CyberPalette) -> Text:
        out = dialog_title(
            palette,
            self.title_text,
            "setup choice" if self.allow_cancel else "required choice",
            ascii_only=safe_ascii(self.app),
        )
        return out

    def build_body(self, palette: CyberPalette) -> Text:
        out = Text()
        if self.intro:
            out.append(self.intro, style=palette.secondary)
        width = self.app.size.width
        if len(self.options) > 6 and width >= 64:
            if out.plain:
                out.append("\n")
            out.append(
                "Tab to the filter and type to narrow the list.", style=palette.muted
            )
        if not out.plain and self.options:
            out.append(
                "Choose one option; nothing is performed until you confirm.",
                style=palette.muted,
            )
        return out

    def build_footer(self, palette: CyberPalette) -> Text:
        ascii_only = safe_ascii(self.app)
        out = Text(no_wrap=True, overflow="ellipsis")
        out.append(
            f"{tone_symbol('info', ascii_only)} ",
            style=rich_style(palette, "info", bold=True),
        )
        if self.app.size.width >= 76:
            text = "Up/Down navigate  ·  Enter select  ·  Tab buttons  ·  Esc cancel"
        elif self.app.size.width >= 52:
            text = "Up/Down · Enter select · Tab buttons · Esc cancel"
        else:
            text = "Enter select · Esc cancel"
        out.append(text, style=palette.muted)
        return out

    def on_input_changed(self, event: SearchInput.Changed) -> None:
        if event.input.id == "choose-search":
            self._apply_filter(event.value)

    def on_input_submitted(self, event: SearchInput.Submitted) -> None:
        if event.input.id == "choose-search":
            event.stop()
            self._accept()

    def on_search_input_navigate(self, event: SearchInput.Navigate) -> None:
        event.stop()
        popup = self.query_one("#choose-list", OptionList)
        if not self.matches:
            return
        current = popup.highlighted if popup.highlighted is not None else 0
        popup.highlighted = max(
            0, min(len(self.matches) - 1, current + event.direction)
        )
        popup.scroll_to_highlight()

    def _accept(self) -> None:
        item = self._selected()
        if item is not None:
            self.dismiss(item[0])

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id != "choose-list":
            return
        event.stop()
        index = event.option_index
        if 0 <= index < len(self.matches):
            self.dismiss(self.matches[index][0])
        else:
            self._accept()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "choose-cancel":
            event.stop()
            self.dismiss(None)
        elif button_id == "choose-select":
            event.stop()
            self._accept()


class PathInputDialog(CyberModal):
    """Single-line path prompt preserving spaces; empty means cancel."""

    DEFAULT_RESULT = ""
    MODAL_CLASS = "path-modal"

    def __init__(self, prompt: str, **kwargs):
        super().__init__(**kwargs)
        self.prompt = clean(str(prompt or "Path: "))

    def negative_result(self):
        return ""

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card path-card"):
            yield _FormTitle(classes="dialog-title", markup=False)
            yield _FormBody(classes="dialog-intro", markup=False)
            yield Input(
                placeholder="Enter a path (spaces are preserved)…",
                id="path-input",
                compact=True,
                classes="dialog-search",
            )
            yield _FormFooter(classes="dialog-footer", markup=False)
            with Horizontal(classes="dialog-buttons"):
                yield Button("Cancel [Esc]", id="path-cancel", compact=True)
                yield Button(
                    "Continue [Enter]",
                    id="path-continue",
                    compact=True,
                    variant="primary",
                )

    def on_mount(self) -> None:
        self.query_one("#path-input", Input).focus()

    def build_title(self, palette: CyberPalette) -> Text:
        return dialog_title(
            palette, "Enter a path", "setup", ascii_only=safe_ascii(self.app)
        )

    def build_body(self, palette: CyberPalette) -> Text:
        return Text(self.prompt.rstrip(), style=palette.secondary)

    def build_footer(self, palette: CyberPalette) -> Text:
        width = self.app.size.width
        text = (
            "Enter confirm  ·  Esc cancel  ·  outer whitespace is trimmed; inner spaces are kept"
            if width >= 78
            else "Enter confirm · Esc cancel · spaces inside the path are kept"
        )
        return Text(text, style=palette.muted, no_wrap=True, overflow="ellipsis")

    def _submit(self, value: str) -> None:
        self.dismiss(clean(str(value or "")).strip())

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "path-input":
            return
        event.stop()
        self._submit(event.value)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "path-cancel":
            event.stop()
            self.dismiss("")
        elif button_id == "path-continue":
            event.stop()
            value = self.query_one("#path-input", Input).value
            self._submit(value)


class _PlanEditor(TextArea):
    def on_key(self, event):
        if event.key == "ctrl+j":
            event.stop()
            event.prevent_default()
            self.insert("\n")


class PlanDraftDialog(CyberModal):
    """Plan draft editor. Esc keeps the draft; edits are re-validated by the engine."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "plan-draft-modal"

    def __init__(self, steps: list[str], **kwargs):
        super().__init__(**kwargs)
        self.steps = [str(step) for step in (steps or [])]
        self.message = ""

    def negative_result(self):
        return list(self.steps)

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card plan-draft-card"):
            yield _FormTitle(classes="dialog-title", markup=False)
            yield _FormBody(classes="dialog-intro", markup=False)
            yield _PlanEditor(
                "\n".join(self.steps),
                id="plan-editor",
                soft_wrap=True,
                show_line_numbers=True,
                tab_behavior="focus",
                classes="plan-editor",
            )
            yield _FormFooter(classes="dialog-footer", markup=False)
            with Horizontal(classes="dialog-buttons"):
                yield Button("Keep draft [Esc]", id="plan-keep", compact=True)
                yield Button(
                    "Apply edits", id="plan-apply", compact=True, variant="primary"
                )

    def on_mount(self) -> None:
        self.query_one("#plan-editor", TextArea).focus()

    def build_title(self, palette: CyberPalette) -> Text:
        out = dialog_title(
            palette,
            "Plan draft",
            "Draft only · no files changed",
            ascii_only=safe_ascii(self.app),
        )
        out.append("\n")
        out.append(
            "Editing changes the draft only. The engine re-validates your replacement steps "
            "before building the approval request; nothing is executed here.",
            style=palette.secondary,
        )
        return out

    def build_body(self, palette: CyberPalette) -> Text:
        out = Text()
        out.append(
            "One step per line. Enter adds a newline; Tab moves focus to the buttons.",
            style=palette.muted,
        )
        if self.message:
            out.append("\n")
            out.append(self.message, style=rich_style(palette, "warning", bold=True))
        return out

    def build_footer(self, palette: CyberPalette) -> Text:
        width = self.app.size.width
        text = (
            "Keep draft keeps the original steps  ·  Apply edits sends your edited steps to the engine"
            if width >= 82
            else "Keep draft [Esc] keeps original steps · Apply edits sends edited steps to the engine"
        )
        return Text(text, style=palette.muted, no_wrap=True, overflow="ellipsis")

    def _flash(self, message: str) -> None:
        self.message = message
        self.query_one(_FormBody).refresh()

    def _edited_steps(self) -> list[str]:
        editor = self.query_one("#plan-editor", TextArea)
        raw_lines = editor.text.splitlines()
        while raw_lines and not raw_lines[-1].strip():
            raw_lines.pop()
        return [clean(line).strip() for line in raw_lines]

    def action_apply(self) -> None:
        edited = self._edited_steps()
        if not edited or any(not step for step in edited):
            self._flash(
                "Each step needs text and the plan needs at least one step. "
                "Fix the lines, or press Esc / Keep draft to keep the original draft."
            )
            return
        if edited == self.steps:
            self.dismiss(list(self.steps))
        else:
            self.dismiss(edited)

    def action_keep(self) -> None:
        self.dismiss(list(self.steps))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "plan-keep":
            event.stop()
            self.action_keep()
        elif button_id == "plan-apply":
            event.stop()
            self.action_apply()
