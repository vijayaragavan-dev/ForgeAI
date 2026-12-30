"""Explicit approval dialog: exact action, full details, typed ``yes`` only."""

from __future__ import annotations

import json

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Input

from ..themes.tokens import CyberPalette
from ..widgets.base import Themed, rich_style, tone_symbol
from .base import CyberModal, dialog_title, safe_ascii
from .diffrender import diff_summary, parse_diff, proposal_diff_summary, render_patch


class _ConsentInput(Input):
    """Accept keystrokes only; a multiline paste must not become a leading yes."""

    def on_paste(self, event):
        event.prevent_default()
        event.stop()
        self.value = ""

    def action_paste(self):
        self.value = ""


class _ApprovalBody(Themed):
    _body = None

    def render(self) -> Text:
        # Proposals are immutable for the lifetime of this modal. Reuse the
        # highlighted content while Textual measures, lays out and paints it.
        if self._body is None:
            self._body = self.screen.build_body(self.app.palette)
        return self._body


class _ApprovalTitle(Themed):
    def render(self) -> Text:
        return self.screen.build_title(self.app.palette)  # type: ignore[attr-defined]


class _ApprovalStatus(Themed):
    def render(self) -> Text:
        return self.screen.build_status(self.app.palette)  # type: ignore[attr-defined]


class ApprovalDialog(CyberModal):
    """Modal approval gate.

    * Reject is focused by default.
    * Approve requires the exact text ``yes`` and an explicit Enter or click.
    * Enter on empty or any other input rejects.
    * Esc, Ctrl+C, Ctrl+Q or app close returns ``False``.
    """

    DEFAULT_RESULT = False
    MODAL_CLASS = "approval-modal"

    def __init__(self, proposal, **kwargs):
        super().__init__(**kwargs)
        self.proposal = proposal
        self.typed_yes = False

    def negative_result(self):
        return False

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog-card approval-card"):
            yield _ApprovalTitle(classes="dialog-title", markup=False)
            with VerticalScroll(id="approval-scroll", classes="dialog-scroll"):
                yield _ApprovalBody(classes="approval-body", markup=False)
            yield _ApprovalStatus(classes="dialog-status", markup=False)
            yield _ConsentInput(
                placeholder="Type yes for this action only",
                id="approval-input",
                compact=True,
                classes="approval-input",
            )
            with Horizontal(classes="dialog-buttons"):
                yield Button("Reject / Esc", id="approval-reject", compact=True)
                yield Button(
                    "Approve once",
                    id="approval-approve",
                    compact=True,
                    disabled=True,
                    classes="approval-approve",
                )

    def on_mount(self) -> None:
        self.query_one("#approval-reject", Button).focus()
        self._refresh_status()

    # -- rendering -----------------------------------------------------
    def build_title(self, palette: CyberPalette) -> Text:
        ascii_only = safe_ascii(self.app)
        out = dialog_title(
            palette,
            "Approval required",
            "type yes",
            ascii_only=ascii_only,
        )
        out.append("\n")
        out.append("Action  ", style=rich_style(palette, "muted", bold=True))
        out.append(self.proposal.title, style=rich_style(palette, "text", bold=True))
        out.append("   ")
        out.append(
            f"[{self.proposal.kind.upper()}]",
            style=rich_style(palette, "copper", bold=True),
        )
        return out

    def build_body(self, palette: CyberPalette) -> Text:
        proposal = self.proposal
        ascii_only = safe_ascii(self.app)
        out = Text()
        heading = rich_style(palette, "secondary", bold=True)
        label = rich_style(palette, "muted", bold=True)

        def section(title: str) -> None:
            if out.plain:
                out.append("\n\n")
            rule = "-" if ascii_only else "─"
            out.append(f"{rule * 2} {title} ", style=heading)
            out.append(rule * 8, style=palette.border)
            out.append("\n")

        section("EXACT ACTION")
        out.append("Title  ", style=label)
        out.append(proposal.title, style=rich_style(palette, "text", bold=True))
        out.append("\nKind  ", style=label)
        out.append(proposal.kind, style=palette.secondary)
        if proposal.path:
            out.append("\nPath  ", style=label)
            out.append(proposal.path, style=rich_style(palette, "copper", bold=True))

        if proposal.kind == "plan":
            out.append("\n\nProposed steps in order:\n", style=label)
            for index, step in enumerate(proposal.steps, 1):
                out.append(
                    f"  {index:>2}. ", style=rich_style(palette, "copper", bold=True)
                )
                out.append(step, style=palette.text)
                out.append("\n")
            out.append("Planned files  ", style=label)
            out.append(
                ", ".join(proposal.files) if proposal.files else "none named in steps",
                style=palette.secondary,
            )
        elif proposal.kind in ("file", "undo"):
            if proposal.kind == "undo" and proposal.key:
                out.append("\nCheckpoint  ", style=label)
                out.append(proposal.key, style=rich_style(palette, "text", bold=True))
            out.append("\nBefore SHA-256  ", style=label)
            out.append(proposal.before or "(absent)", style=palette.secondary)
            out.append("\nAfter SHA-256   ", style=label)
            out.append(proposal.after or "(absent)", style=palette.secondary)
            out.append("\nDiff summary    ", style=label)
            out.append(
                proposal_diff_summary(proposal) or "(no diff body)",
                style=palette.secondary,
            )
        elif proposal.kind == "command":
            payload = proposal.command if isinstance(proposal.command, dict) else {}
            out.append("\nCommand argv     ", style=label)
            out.append(
                clean_json(payload.get("argv", [])),
                style=rich_style(palette, "text", bold=True),
            )
            out.append("\nWorking directory ", style=label)
            out.append(
                clean_json(payload.get("cwd", "") or "(not reported)"),
                style=palette.text,
            )
            out.append("\nTimeout limit     ", style=label)
            out.append(
                f"{clean_json(payload.get('timeout', 'default'))} seconds",
                style=palette.secondary,
            )
            out.append("\nScript SHA-256    ", style=label)
            out.append(
                clean_json(payload["script_sha256"])
                if payload.get("script_sha256")
                else "(not reported)",
                style=palette.secondary,
            )
        else:
            out.append("\n\nRequested action:\n", style=label)
            out.append(proposal.message or proposal.raw, style=palette.text)

        if proposal.warnings:
            section("WARNINGS")
            for warning in proposal.warnings:
                out.append(
                    f"{tone_symbol('warning', ascii_only)} ",
                    style=rich_style(palette, "warning", bold=True),
                )
                out.append(warning, style=palette.secondary)
                out.append("\n")

        if proposal.diff:
            parsed = parse_diff(proposal.diff)
            if parsed:
                summary = diff_summary(proposal.diff, parsed)
            else:
                summary = f"{len(proposal.diff.splitlines())} raw diff lines"
            section(f"FULL CHANGE · {summary}")
            out.append_text(render_patch(proposal.diff, palette, split=False))
            out.append("\n")

        section("EXACT REQUEST TEXT")
        out.append(proposal.raw or "(empty)", style=palette.secondary)
        return out

    def build_status(self, palette: CyberPalette) -> Text:
        out = Text(no_wrap=True, overflow="ellipsis")
        if self.typed_yes:
            out.append(
                "✓ " if not safe_ascii(self.app) else "[OK] ",
                style=rich_style(palette, "success", bold=True),
            )
            out.append("Exact ", style=palette.secondary)
            out.append("yes", style=rich_style(palette, "success", bold=True))
            out.append(" typed. Enter approves. Esc rejects.", style=palette.secondary)
        else:
            out.append("Esc rejects. ", style=rich_style(palette, "warning", bold=True))
            out.append(
                "Shift+Tab to type yes"
                if self.app.size.width < 60
                else "From Reject, Shift+Tab to type yes, then Enter. Any other input rejects.",
                style=palette.secondary,
            )
        return out

    def _refresh_status(self) -> None:
        self.query_one(_ApprovalStatus).refresh()

    # -- events --------------------------------------------------------
    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "approval-input":
            return
        self.typed_yes = event.value == "yes"
        self.query_one("#approval-approve", Button).disabled = not self.typed_yes
        self._refresh_status()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "approval-input":
            return
        event.stop()
        self.dismiss(event.value == event.input.value == "yes")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "approval-reject":
            event.stop()
            self.dismiss(False)
        elif button_id == "approval-approve":
            event.stop()
            self.dismiss(self.typed_yes and self.query_one(Input).value == "yes")


def clean_json(value) -> str:
    try:
        return json.dumps(value, ensure_ascii=True)
    except (TypeError, ValueError):
        return str(value)
