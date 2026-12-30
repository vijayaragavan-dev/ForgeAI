"""Read-only information overlays: help, commands, status, about, doctor, diagnostics."""

from __future__ import annotations

import re

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button

from ... import __version__
from ...ui import COMMAND_HELP, clean
from ..brand import render_emblem
from ..events import doctor_checks, help_reference_text
from ..state import display_path, status_rows
from ..themes.tokens import CyberPalette
from ..widgets.base import Themed, rich_style, tone_symbol
from ..widgets.sidebar import SidebarPanel
from .base import CyberModal, dialog_title, safe_ascii


class _InfoTitle(Themed):
    def render(self) -> Text:
        return self.screen.build_title(self.app.palette)  # type: ignore[attr-defined]


class _InfoBody(Themed):
    def render(self) -> Text:
        return self.screen.build_body(self.app.palette)  # type: ignore[attr-defined]


class _InfoFooter(Themed):
    def render(self) -> Text:
        return self.screen.build_footer(self.app.palette)  # type: ignore[attr-defined]


class ScrollableInfo(CyberModal):
    """Generic read-only, scrollable information dialog."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "info-modal"

    BINDINGS = (
        Binding("escape", "cancel", "Close", show=False),
        Binding("enter", "cancel", "Close", show=False),
    )

    def __init__(
        self,
        title: str,
        builder,
        *,
        right: str = "read-only",
        subtitle: str = "",
        footer: str = "",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.title_text = str(title or "Information")
        self.builder = builder
        self.right_text = str(right or "")
        self.subtitle = str(subtitle or "")
        self.footer_text = str(footer or "")

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card info-card"):
            yield _InfoTitle(classes="dialog-title", markup=False)
            with VerticalScroll(id="info-scroll", classes="dialog-scroll"):
                yield _InfoBody(classes="info-body", markup=False)
            yield _InfoFooter(classes="dialog-footer", markup=False)
            with Horizontal(classes="dialog-buttons"):
                yield Button(
                    "Close [Esc]", id="info-close", compact=True, variant="primary"
                )

    def on_mount(self) -> None:
        self.query_one("#info-scroll", VerticalScroll).focus()

    def build_title(self, palette: CyberPalette) -> Text:
        out = dialog_title(
            palette, self.title_text, self.right_text, ascii_only=safe_ascii(self.app)
        )
        if self.subtitle:
            out.append("\n")
            out.append(self.subtitle, style=palette.secondary)
        return out

    def build_body(self, palette: CyberPalette) -> Text:
        return self.builder(palette)

    def build_footer(self, palette: CyberPalette) -> Text:
        out = Text(no_wrap=True, overflow="ellipsis")
        if self.footer_text:
            out.append(self.footer_text, style=palette.muted)
        out.append("   ")
        width = self.app.size.width
        if width >= 70:
            text = "Up/Down/PgUp/PgDn scroll  ·  Enter or Esc close"
        else:
            text = "Up/Down scroll · Esc close"
        out.append(text, style=rich_style(palette, "muted", bold=True))
        return out

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "info-close":
            event.stop()
            self.dismiss(None)


# -- pure body builders --------------------------------------------------
def _section(palette: CyberPalette, title: str) -> Text:
    out = Text()
    out.append(
        "── " + title + " ", style=rich_style(palette, "muted_copper", bold=True)
    )
    out.append("─" * 10, style=palette.border)
    return out


def _split_help_line(line: str) -> tuple[str, str]:
    stripped = line.strip()
    parts = re.split(r"\s{2,}", stripped, maxsplit=1)
    if len(parts) == 2:
        return parts[0], parts[1]
    return stripped, ""


def build_help(palette: CyberPalette) -> Text:
    out = Text()
    first_section = True
    for raw in help_reference_text().splitlines():
        if not raw.strip():
            out.append("\n")
            continue
        if not raw.startswith(" "):
            if not first_section:
                out.append("\n\n")
            first_section = False
            out.append(raw.upper(), style=rich_style(palette, "copper", bold=True))
            out.append("\n")
            continue
        key, rest = _split_help_line(raw)
        if key.startswith("/"):
            out.append(f"  {key:<26}", style=rich_style(palette, "copper", bold=True))
            out.append(rest, style=palette.secondary)
        else:
            out.append(f"  {key:<12}", style=rich_style(palette, "text", bold=True))
            out.append(rest, style=palette.secondary)
        out.append("\n")
    return out


def build_commands(palette: CyberPalette) -> Text:
    out = _section(palette, "REAL SLASH COMMANDS")
    out.append("\n")
    out.append(
        "Every command below is registered in the shared controller. Insert-only "
        "commands fill the composer; the others run through the controller.",
        style=palette.muted,
    )
    out.append("\n\n")
    for usage, description in COMMAND_HELP:
        out.append(f"{usage:<32}", style=rich_style(palette, "copper", bold=True))
        out.append(description, style=palette.secondary)
        out.append("\n")
    return out


def build_status(palette: CyberPalette, info, theme: str) -> Text:
    out = _section(palette, "OBSERVED ENGINE STATUS")
    out.append("\n")
    for label, value in status_rows(info, theme):
        out.append(f"{label:<15}", style=rich_style(palette, "muted", bold=True))
        out.append(str(value), style=palette.text)
        out.append("\n")
    out.append("\n")
    out.append(
        "Only reported values are shown. Live context-token usage and a Git change summary "
        "are not reported by the engine events; use /diff for the working tree and /doctor "
        "for readiness checks.",
        style=palette.muted,
    )
    return out


def build_about(palette: CyberPalette, info=None, *, ascii_only: bool = False) -> Text:
    version = clean(str(getattr(info, "version", "") or "")) or __version__
    out = Text()
    out.append_text(render_emblem(palette, ascii_only=ascii_only))
    out.append("\n\n")
    out.append(f"ForgeAI {version}", style=rich_style(palette, "copper", bold=True))
    out.append("  |  experimental preview  |  local-only\n", style=palette.muted)
    out.append("Local intelligence. Your control.\n", style=palette.secondary)
    out.append(
        "Original local-first terminal coding agent with explicit permissions.\n"
        "License: MIT. No cloud inference, API keys or telemetry.\n"
        "Inference endpoint: http://127.0.0.1:11434 (cloud must be disabled).\n",
        style=palette.secondary,
    )
    workspace = clean(str(getattr(info, "workspace", "") or ""))
    if workspace:
        out.append("Workspace  ", style=rich_style(palette, "muted", bold=True))
        out.append(display_path(workspace) + "\n", style=palette.text)
    out.append("Source     ", style=rich_style(palette, "muted", bold=True))
    out.append(
        "https://github.com/vijayaragavan-dev/ForgeAI\n", style=palette.secondary
    )
    out.append("Interface  ", style=rich_style(palette, "muted", bold=True))
    out.append(
        "CyberForge terminal UI (observes the shared engine controller)\n",
        style=palette.secondary,
    )
    return out


def build_doctor(
    palette: CyberPalette, info, theme: str, *, ascii_only: bool = False, checks=None
) -> Text:
    if checks is None:
        checks = doctor_checks(
            info,
            plain=False,
            theme=theme,
            verbose=bool(getattr(info, "verbose", False)),
        )
    out = _section(palette, "LOCAL READINESS CHECKS")
    out.append("\n")
    markers = {
        "ok": ("OK", "success"),
        "warn": ("WARN", "warning"),
        "fail": ("FAIL", "error"),
    }
    for label, state, detail in checks:
        marker, tone = markers.get(state, ("WARN", "warning"))
        symbol = tone_symbol(tone, ascii_only)
        out.append(f"{symbol} ", style=rich_style(palette, tone, bold=True))
        out.append(f"{marker:<5}", style=rich_style(palette, tone, bold=True))
        out.append(f"{clean(label):<28}", style=rich_style(palette, "text", bold=True))
        out.append(clean(str(detail)), style=palette.secondary)
        out.append("\n")
    if getattr(info, "runtime", "") != "ready":
        out.append("\n")
        out.append(
            "The local runtime is not ready. Recovery options are presented by the controller; "
            "nothing is installed or downloaded without your explicit consent.",
            style=rich_style(palette, "warning", bold=True),
        )
    return out


def build_diagnostics(palette: CyberPalette, lines) -> Text:
    out = _section(palette, "DIAGNOSTICS")
    out.append("\n")
    items = [clean(str(line)) for line in (lines or []) if clean(str(line)).strip()]
    if not items:
        out.append("No diagnostic lines were reported.", style=palette.muted)
        return out
    for line in items:
        out.append(f"  {line}\n", style=palette.secondary)
    return out


# -- concrete dialogs ----------------------------------------------------
class HelpDialog(ScrollableInfo):
    def __init__(self, **kwargs):
        kwargs.setdefault("right", "F1 · keys, modes, commands")
        super().__init__(
            "Help",
            build_help,
            subtitle="Keyboard-first reference. Esc closes; no key here executes an action.",
            **kwargs,
        )


class CommandsDialog(ScrollableInfo):
    def __init__(self, **kwargs):
        kwargs.setdefault("right", f"{len(COMMAND_HELP)} entries")
        super().__init__("Commands (details with /help)", build_commands, **kwargs)


class StatusDialog(ScrollableInfo):
    def __init__(self, info, theme: str, **kwargs):
        kwargs.setdefault("right", "read-only snapshot")
        super().__init__(
            "Status",
            lambda palette: build_status(palette, info, theme),
            subtitle="Values come from the engine's StatusInfo event, not from UI guesses.",
            **kwargs,
        )


class AboutDialog(ScrollableInfo):
    def __init__(self, info=None, **kwargs):
        self.info = info
        kwargs.setdefault("right", "MIT · experimental preview")
        super().__init__("About ForgeAI", build_about, **kwargs)

    def build_body(self, palette: CyberPalette) -> Text:
        return build_about(palette, self.info, ascii_only=safe_ascii(self.app))


class DoctorDialog(ScrollableInfo):
    def __init__(self, info, theme: str, checks=None, **kwargs):
        self.info = info
        self.theme = theme
        self.checks = checks
        kwargs.setdefault("right", "local checks only")
        super().__init__("ForgeAI doctor", build_doctor, **kwargs)

    def build_body(self, palette: CyberPalette) -> Text:
        return build_doctor(
            palette,
            self.info,
            self.theme,
            ascii_only=safe_ascii(self.app),
            checks=self.checks,
        )


class DiagnosticsDialog(ScrollableInfo):
    def __init__(self, lines, **kwargs):
        kwargs.setdefault("right", "read-only")
        super().__init__(
            "Diagnostics",
            lambda palette: build_diagnostics(palette, lines),
            **kwargs,
        )


class ExitDialog(CyberModal):
    """Shown on a non-zero controller exit so the failure stays readable."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "exit-modal"

    BINDINGS = (
        Binding("escape", "cancel", "Close", show=False),
        Binding("enter", "cancel", "Close", show=False),
    )

    def __init__(self, message: str, hint: str = "", code: int = 1, **kwargs):
        super().__init__(**kwargs)
        self.message = clean(str(message or "ForgeAI could not continue."))
        self.hint = clean(str(hint or ""))
        self.code = int(code or 1)

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card exit-card"):
            yield _InfoTitle(classes="dialog-title", markup=False)
            with VerticalScroll(classes="dialog-scroll exit-scroll"):
                yield _InfoBody(classes="exit-body", markup=False)
            yield _InfoFooter(classes="dialog-footer", markup=False)
            with Horizontal(classes="dialog-buttons"):
                yield Button(
                    "Close [Enter]", id="exit-close", compact=True, variant="primary"
                )

    def on_mount(self) -> None:
        self.query_one("#exit-close", Button).focus()

    def build_title(self, palette: CyberPalette) -> Text:
        out = dialog_title(
            palette,
            "ForgeAI cannot continue",
            f"exit code {self.code}",
            ascii_only=safe_ascii(self.app),
        )
        return out

    def build_body(self, palette: CyberPalette) -> Text:
        ascii_only = safe_ascii(self.app)
        out = Text()
        out.append(
            f"{tone_symbol('error', ascii_only)} ",
            style=rich_style(palette, "error", bold=True),
        )
        out.append(self.message, style=rich_style(palette, "text", bold=True))
        if self.hint:
            out.append("\n\nNext  ", style=rich_style(palette, "muted", bold=True))
            out.append(self.hint, style=palette.secondary)
        return out

    def build_footer(self, palette: CyberPalette) -> Text:
        return Text(
            "Read the message, then press Enter or Esc to close. No workspace or configuration was changed.",
            style=palette.muted,
            no_wrap=True,
            overflow="ellipsis",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "exit-close":
            event.stop()
            self.dismiss(None)


class SidebarOverlay(CyberModal):
    """On-demand reference panel for widths below 90 columns."""

    DEFAULT_RESULT = None
    MODAL_CLASS = "sidebar-modal"

    BINDINGS = (
        Binding("escape", "cancel", "Close", show=False),
        Binding("f2", "cancel", "Close", show=False),
    )

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card sidebar-card"):
            yield _InfoTitle(classes="dialog-title", markup=False)
            yield SidebarPanel(id="sidebar-overlay-panel")
            yield _InfoFooter(classes="dialog-footer", markup=False)
            with Horizontal(classes="dialog-buttons"):
                yield Button(
                    "Close [F2 / Esc]",
                    id="sidebar-close",
                    compact=True,
                    variant="primary",
                )

    def on_mount(self) -> None:
        self.query_one(SidebarPanel).refresh_all()
        self.query_one("#sidebar-close", Button).focus()

    def build_title(self, palette: CyberPalette) -> Text:
        out = dialog_title(
            palette,
            "Reference panel",
            "F2 / Esc close",
            ascii_only=safe_ascii(self.app),
        )
        out.append("\n")
        out.append(
            "Same observed workspace, model, runtime, session and task facts as the docked sidebar.",
            style=palette.muted,
        )
        return out

    def build_body(self, palette: CyberPalette) -> Text:
        return Text("")

    def build_footer(self, palette: CyberPalette) -> Text:
        return Text(
            "Git change status is not read by the UI; use /diff or /status. Context usage is not reported.",
            style=palette.muted,
            no_wrap=True,
            overflow="ellipsis",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "sidebar-close":
            event.stop()
            self.dismiss(None)
