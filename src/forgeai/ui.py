"""Presentation layer for a readable, safe terminal experience.

Nothing in this module grants authority. Approvals still go through the tool
registry's single callback and require the exact confirmation text.
"""

import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import typer
from platformdirs import user_data_path
from rich.console import Console, Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from .config import Blocked, clean, linked

MIN_RICH_WIDTH = 40
SIMPLE_WIDTH = 76
LIVE_INTERVAL = 0.08
COMMANDS = (
    "/ask",
    "/plan",
    "/build",
    "/model",
    "/status",
    "/sessions",
    "/resume",
    "/forget",
    "/diff",
    "/undo",
    "/clear",
    "/help",
    "/exit",
    "/quit",
)
COMMANDS_WITH_ARGS = {
    "/ask",
    "/plan",
    "/build",
    "/model",
    "/resume",
    "/forget",
    "/undo",
}
MAX_HISTORY_BYTES = 1_000_000

HELP_TEXT = """Modes
  /ask, /plan, /build [task]   Switch mode; ask/plan are read-only; optionally run a task
  /build TASK                   Plan, then approve each exact change or command
Conversation
  /status                       Show workspace, mode, model, runtime and context
  /model [name:tag]             List installed local models or select one
  /diff                         Show read-only Git status/diff for visible files
  /clear                        Clear active context (local history is kept)
  /help                         Show this help
  /exit, /quit                  Leave ForgeAI
Sessions
  /sessions                     List recent sessions in this workspace
  /resume ID [task]             Load session context or continue it as read-only Ask
  /forget ID                    Delete a session and its undo data after confirmation
Build recovery
  /undo ID                      Preview and undo an unchanged checkpoint (Build only)
Keys
  Enter sends | Ctrl+J or Esc then Enter inserts a newline
  Up/Down history | Tab completes commands | Ctrl+C cancels | Ctrl+D exits on empty"""

READ_TOOLS = {"list_files", "read_file", "search_code", "git_status", "git_diff"}
MODE_LABELS = {
    "ask": "read-only",
    "plan": "read-only plan",
    "build": "approvals required",
}
TOOL_STATUSES = {"ok": "green", "error": "red", "denied": "yellow", "timeout": "red"}


@dataclass(frozen=True)
class StatusInfo:
    version: str
    workspace: str
    mode: str
    model: str
    runtime: str
    capabilities: tuple[str, ...] = ()
    detail: str = ""
    prior: bool = False


def format_size(size):
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1000 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1000
    return f"{size} B"


def _default_history_path():
    return user_data_path("ForgeAI", appauthor=False) / "prompt_history"


def _safe_history(path):
    """Return a private append-only FileHistory or a memory-only fallback."""
    from prompt_toolkit.history import FileHistory, InMemoryHistory

    if path is None:
        return InMemoryHistory()

    class SafeFileHistory(FileHistory):
        def load_history_strings(self):
            try:
                if Path(self.filename).stat().st_size > MAX_HISTORY_BYTES:
                    return
                for string in super().load_history_strings():
                    text = clean(string)
                    if text.strip():
                        yield text
            except (OSError, ValueError):
                return

        def store_string(self, string):
            try:
                target = Path(self.filename)
                if os.path.lexists(target) and (
                    linked(target)
                    or not target.is_file()
                    or target.stat().st_nlink != 1
                    or target.stat().st_size >= MAX_HISTORY_BYTES
                ):
                    return
                text = clean(string)
                if not text.strip():
                    return
                stamp = datetime.now()
                payload = b"".join(
                    [f"\n# {stamp}\n".encode()]
                    + [
                        ("+" + line + "\n").encode("utf-8", "replace")
                        for line in text.split("\n")
                    ]
                )
                current = target.stat().st_size if os.path.lexists(target) else 0
                if current + len(payload) > MAX_HISTORY_BYTES:
                    return
                flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW
                descriptor = os.open(target, flags, 0o600)
                with os.fdopen(descriptor, "ab") as stream:
                    stream.write(payload)
            except (OSError, ValueError):
                return

    try:
        target = Path(path)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if linked(target.parent) or not target.parent.is_dir():
            return InMemoryHistory()
        if os.path.lexists(target):
            if (
                linked(target)
                or not target.is_file()
                or target.stat().st_nlink != 1
                or target.stat().st_size > MAX_HISTORY_BYTES
            ):
                return InMemoryHistory()
        else:
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            os.close(descriptor)
        if os.name != "nt":
            target.parent.chmod(0o700)
            target.chmod(0o600)
        return SafeFileHistory(str(target))
    except (OSError, ValueError, Blocked):
        return InMemoryHistory()


def _make_completer():
    from prompt_toolkit.completion import Completer, Completion

    class SlashCompleter(Completer):
        def get_completions(self, document, complete_event):
            text = document.text_before_cursor
            if not text.startswith("/") or "\n" in text or " " in text:
                return
            for command in COMMANDS:
                if command.startswith(text.lower()):
                    yield Completion(command, start_position=-len(text))

    return SlashCompleter()


class PromptInput:
    """prompt-toolkit input with multiline editing, history and safe keys."""

    def __init__(
        self,
        *,
        plain=False,
        history_path=None,
        input=None,
        output=None,
    ):
        from prompt_toolkit import PromptSession
        from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
        from prompt_toolkit.history import InMemoryHistory
        from prompt_toolkit.key_binding import KeyBindings
        from prompt_toolkit.styles import Style

        self.plain = plain
        keys = KeyBindings()

        @keys.add("c-m")
        def accept(event):
            event.current_buffer.validate_and_handle()

        @keys.add("c-j")
        def newline(event):
            event.current_buffer.insert_text("\n")

        @keys.add("escape", "enter")
        def alt_newline(event):
            event.current_buffer.insert_text("\n")

        @keys.add("tab")
        def complete(event):
            buffer = event.current_buffer
            if buffer.complete_state:
                buffer.complete_next()
                return
            text = buffer.text
            if not text.startswith("/"):
                buffer.insert_text("    ")
                return
            if any(c in text for c in " \n\t\r"):
                return
            matches = [c for c in COMMANDS if c.startswith(text.lower())]
            if not matches:
                return
            if len(matches) == 1:
                completed = matches[0] + (
                    " " if matches[0] in COMMANDS_WITH_ARGS else ""
                )
                buffer.text = completed
                buffer.cursor_position = len(completed)
                return
            prefix = os.path.commonprefix(matches)
            if len(prefix) > len(text):
                buffer.text = prefix
                buffer.cursor_position = len(prefix)
                return
            buffer.start_completion(select_first=False)

        style = Style.from_dict({"prompt": "" if plain else "bold ansicyan"})
        continuation = "... "

        def make(*, multiline, history, completer=None, auto_suggest=None):
            return PromptSession(
                multiline=multiline,
                key_bindings=keys,
                history=history,
                completer=completer,
                complete_while_typing=False,
                auto_suggest=auto_suggest,
                style=style,
                prompt_continuation=continuation if multiline else None,
                input=input,
                output=output,
            )

        self.main = make(
            multiline=True,
            history=_safe_history(history_path),
            completer=_make_completer(),
            auto_suggest=AutoSuggestFromHistory(),
        )
        self.auxiliary = make(multiline=False, history=InMemoryHistory())

    def read(self, prompt, *, multiline=False, use_history=True):
        if multiline:
            message = prompt if self.plain else [("class:prompt", prompt)]
            return self.main.prompt(message)
        return self.auxiliary.prompt(prompt)


class TerminalUI:
    def __init__(
        self,
        *,
        plain=None,
        console=None,
        stdout=None,
        stdin=None,
        input_func=None,
        history=True,
        history_path=None,
        width=None,
        force_prompt_toolkit=None,
    ):
        self.stdout = stdout or sys.stdout
        self.stdin = stdin or sys.stdin
        if plain is None:
            plain = (
                not self._tty(self.stdout)
                or "NO_COLOR" in os.environ
                or os.environ.get("TERM") == "dumb"
            )
        self.plain = bool(plain)
        if console is not None:
            self.console = console
        elif self.plain:
            self.console = Console(
                file=self.stdout,
                no_color=True,
                color_system=None,
                highlight=False,
                markup=False,
                emoji=False,
                soft_wrap=True,
                width=100000,
            )
        else:
            self.console = Console(
                file=self.stdout,
                highlight=False,
                markup=False,
                emoji=False,
                safe_box=True,
                width=width,
            )
        self._width_override = width
        self._input = input_func or input
        self._force_prompt = force_prompt_toolkit
        self._persist_history = history
        self._history_path = (
            Path(history_path) if history_path is not None else _default_history_path()
        )
        self._prompt_input = None
        self._prompt_disabled = False
        self._stream_active = False
        self._stream_buffer = ""
        self._plain_needs_newline = False
        self._live = None
        self._live_failed = False
        self._last_live = 0.0
        self._planning_shown = False

    @staticmethod
    def _tty(stream):
        try:
            return bool(stream.isatty())
        except (AttributeError, ValueError):
            return False

    @property
    def width(self):
        if self._width_override is not None:
            return self._width_override
        return max(20, self.console.width)

    def _out(self, text=""):
        if self.plain:
            typer.echo(clean(text), file=self.stdout)
        else:
            self.console.print(Text(clean(text)))

    def _can_prompt(self):
        if self._force_prompt is not None:
            return bool(self._force_prompt)
        return (
            self._tty(self.stdin)
            and self._tty(self.stdout)
            and os.environ.get("TERM") != "dumb"
        )

    def _ensure_prompt_input(self):
        if self._prompt_disabled:
            return None
        if self._prompt_input is None:
            if not self._can_prompt():
                self._prompt_disabled = True
                return None
            try:
                self._prompt_input = PromptInput(
                    plain=self.plain,
                    history_path=(
                        self._history_path if self._persist_history else None
                    ),
                )
            except (OSError, RuntimeError, ImportError):
                self._prompt_disabled = True
                return None
        return self._prompt_input

    def read(self, prompt, *, multiline=False, use_history=True):
        prompt_input = self._ensure_prompt_input()
        if prompt_input is None:
            return self._input(prompt)
        try:
            return prompt_input.read(
                prompt, multiline=multiline, use_history=use_history
            )
        except OSError:
            self._prompt_disabled = True
            return self._input(prompt)

    def begin_task(self):
        self.end_stream()
        self._planning_shown = False
        self._live_failed = False

    def _markdown(self, text):
        try:
            return Markdown(text, code_theme="monokai", hyperlinks=False)
        except Exception:  # noqa: BLE001 - presentation fallback must stay readable
            return Text(text)

    def _stream_renderable(self, partial=False):
        label = (
            "Assistant (unverified, partial)" if partial else "Assistant (unverified)"
        )
        return Group(Text(label, style="dim"), self._markdown(self._stream_buffer))

    def _stop_live(self):
        live, self._live = self._live, None
        if live is not None:
            try:
                live.stop()
            except Exception:  # noqa: BLE001 - presentation must not fail a task
                return

    def stream(self, chunk):
        text = clean(chunk)
        if not text:
            return
        if self.plain:
            if not self._stream_active:
                self._stream_active = True
                typer.echo("Assistant (unverified):", file=self.stdout)
            typer.echo(text, nl=False, file=self.stdout)
            self._plain_needs_newline = not text.endswith("\n")
            return
        if not self._stream_active:
            self._stream_active = True
            self._stream_buffer = ""
            self._last_live = 0.0
        self._stream_buffer += text
        if (
            not self._live_failed
            and self.console.is_terminal
            and self.width >= MIN_RICH_WIDTH
        ):
            now = time.monotonic()
            try:
                if self._live is None:
                    self._live = Live(
                        self._stream_renderable(),
                        console=self.console,
                        transient=True,
                        refresh_per_second=12,
                    )
                    self._live.start()
                    self._last_live = now
                elif now - self._last_live >= LIVE_INTERVAL:
                    self._live.update(self._stream_renderable())
                    self._last_live = now
            except Exception:  # noqa: BLE001 - fall back to final rendered output
                self._stop_live()
                self._live_failed = True

    def end_stream(self, cancelled=False):
        if self.plain:
            if self._stream_active and cancelled:
                if self._plain_needs_newline:
                    typer.echo("", file=self.stdout)
                typer.echo("[response interrupted]", file=self.stdout)
            elif self._stream_active and self._plain_needs_newline:
                typer.echo("", file=self.stdout)
            self._stream_active = False
            self._plain_needs_newline = False
            return
        self._stop_live()
        text, self._stream_buffer = self._stream_buffer, ""
        active, self._stream_active = self._stream_active, False
        if not active or not text:
            return
        label = (
            "Assistant (unverified, partial)" if cancelled else "Assistant (unverified)"
        )
        self.console.print(Group(Text(label, style="dim"), self._markdown(text)))
        self.console.print()

    def state(self, state, reason=""):
        if state == "PLANNING" and not self._planning_shown:
            self._planning_shown = True
            self._activity("Planning locally...")

    def _activity(self, text):
        if self.plain:
            self._out(text)
        else:
            self.console.print(Text(clean(text), style="dim"))

    @staticmethod
    def _is_plan(text):
        lines = [line for line in text.splitlines() if line.strip()]
        return bool(lines) and all(re.match(r"^\d+\.\s+\S", line) for line in lines)

    @staticmethod
    def _tool_preview(name, status, output):
        lines = output.splitlines()
        if not lines:
            return [], 0, "head"
        if name in READ_TOOLS and status == "ok":
            limit = 12
            return lines[:limit], max(0, len(lines) - limit), "head"
        if len(lines) <= 40:
            return lines, 0, "all"
        if status == "error" or name == "run_tests":
            limit = 30
            return lines[-limit:], max(0, len(lines) - limit), "tail"
        limit = 20
        return lines[:limit], max(0, len(lines) - limit), "head"

    def notify(self, message):
        text = clean(message).rstrip("\n")
        self.end_stream()
        if not text.strip():
            return
        if self._is_plan(text):
            self._render_plan(text)
            return
        if text.startswith("Requested: "):
            name = clean(text.removeprefix("Requested: "))
            if self.plain:
                self._out(f"Requested: {name}")
            else:
                self.console.print(Text(f"Requested: {name}", style="bold cyan"))
            return
        match = re.match(
            r"^([a-z_]+): (ok|error|denied|timeout)\n?(.*)$", text, re.DOTALL
        )
        if match:
            self._render_tool(match[1], match[2], match[3])
            return
        if self.plain:
            self._out(text)
        else:
            style = (
                "yellow"
                if text.startswith(("Empty model", "Controller:"))
                else "bright_white"
            )
            self.console.print(Text(text, style=style))

    def _render_plan(self, text, title="Proposed plan"):
        if self.plain:
            self._out(text)
            return
        self.console.print(Text(title, style="bold"))
        self.console.print(Text(text))
        self.console.print()

    def _render_tool(self, name, status, output):
        lines = output.splitlines()
        preview, omitted, where = self._tool_preview(name, status, output)
        if self.plain:
            self._out(f"{name}: {status}")
            if omitted and where == "tail":
                self._out(f"  ... {omitted} earlier lines omitted ...")
            for line in preview:
                self._out("  " + line)
            if omitted and where == "head":
                self._out(f"  ... {omitted} more lines omitted ...")
            return
        self.console.print(Text(f"{name}: {status}", style=TOOL_STATUSES[status]))
        if lines and omitted and where == "tail":
            self.console.print(
                Text(f"  ... {omitted} earlier lines omitted ...", style="dim")
            )
        if preview:
            self.console.print(Text("\n".join("  " + line for line in preview)))
        if lines and omitted and where == "head":
            self.console.print(
                Text(f"  ... {omitted} more lines omitted ...", style="dim")
            )

    def edit_plan(self, steps):
        self.end_stream()
        shown = "\n".join(f"{i}. {clean(str(step))}" for i, step in enumerate(steps, 1))
        self._render_plan(shown, title="Plan draft")
        answer = self.read(
            "Replacement plan (separate steps with |), or Enter to keep: ",
            multiline=False,
            use_history=False,
        )
        return [step.strip() for step in answer.split("|")] if answer else steps

    def _print_action(self, display):
        for line in display.split("\n"):
            style = ""
            if line.startswith(("+++ ", "--- ")):
                style = "bold"
            elif line.startswith("@@"):
                style = "cyan"
            elif line.startswith("+"):
                style = "green"
            elif line.startswith("-"):
                style = "red"
            elif line == "Plan:":
                style = "bold"
            elif line.startswith("{") and line.endswith("}"):
                style = "dim"
            self.console.print(Text(line, style=style))

    def approve(self, action):
        self.end_stream()
        display = clean(action)
        if self.plain:
            typer.echo("\n--- ForgeAI approval request ---", file=self.stdout)
            typer.echo(display, file=self.stdout)
        else:
            self.console.print()
            self.console.print(Text("Approval required", style="bold yellow"))
            self._print_action(display)
        answer = self.read(
            "Approve this exact action? Type yes: ",
            multiline=False,
            use_history=False,
        )
        return answer == "yes"

    def _status_text(self, info):
        runtime = clean(info.runtime)
        if info.detail:
            runtime += f" - {clean(info.detail)}"
        caps = ", ".join(clean(c) for c in info.capabilities) or "none"
        return runtime, caps

    def _mode_label(self, mode):
        return f"{mode} ({MODE_LABELS.get(mode, 'mode')})"

    def welcome(self, info):
        runtime, caps = self._status_text(info)
        workspace = clean(str(info.workspace))
        mode = self._mode_label(info.mode)
        if self.plain:
            self._out(f"ForgeAI {clean(info.version)} | experimental | local-only")
            self._out(f"Workspace: {workspace}")
            status = f"{mode} | {clean(info.model)} | {runtime}"
            if info.runtime == "ready":
                status += f" [{caps}]"
            if info.prior:
                status += " | prior context loaded"
            self._out(status)
            self._out(
                "/help for commands | Enter sends | Ctrl+J newline | Ctrl+C cancels"
            )
            return
        title = Text()
        title.append("ForgeAI ", style="bold cyan")
        title.append(clean(info.version), style="dim")
        title.append("  experimental local-only", style="dim")
        where = Text()
        where.append("Workspace  ", style="dim")
        where.append(workspace)
        line = Text()
        line.append(mode, style="bold")
        line.append("  |  ")
        line.append(clean(info.model), style="bold")
        line.append("  |  ")
        line.append(runtime, style="green" if info.runtime == "ready" else "red")
        if info.runtime == "ready":
            line.append(f"  [{caps}]", style="dim")
        if info.prior:
            line.append("  |  prior context loaded", style="dim")
        hint = Text(
            "/help for commands | Enter sends | Ctrl+J newline | Ctrl+C cancels",
            style="dim",
        )
        body = Group(title, where, line, hint)
        if self.width < 56:
            self.console.print(title)
            self.console.print(where)
            self.console.print(line)
            self.console.print(hint)
        else:
            self.console.print(Panel(body, border_style="cyan", padding=(0, 1)))
            self.console.print()

    def status(self, info):
        runtime, caps = self._status_text(info)
        workspace = clean(str(info.workspace))
        mode = self._mode_label(info.mode)
        model = clean(info.model)
        prior = "active (recent task or /resume)" if info.prior else "none"
        if self.plain:
            self._out(f"Workspace: {workspace}")
            self._out(f"Mode: {mode}")
            self._out(f"Model: {model}")
            self._out(f"Runtime: {runtime}")
            self._out(f"Capabilities: {caps}")
            self._out("Endpoint: http://127.0.0.1:11434 (cloud disabled, local-only)")
            self._out(f"Active prior context: {prior}")
            return
        self.console.print(Text("Status", style="bold"))
        grid = Table.grid(padding=(0, 2))
        grid.add_column(style="dim")
        grid.add_column()
        grid.add_row("Workspace", Text(workspace))
        grid.add_row("Mode", Text(mode))
        grid.add_row("Model", Text(model))
        grid.add_row(
            "Runtime",
            Text(
                runtime,
                style="green" if info.runtime == "ready" else "red",
            ),
        )
        grid.add_row("Capabilities", Text(caps))
        grid.add_row(
            "Endpoint", Text("http://127.0.0.1:11434 (cloud disabled, local-only)")
        )
        grid.add_row("Prior context", Text(prior))
        self.console.print(grid)
        self.console.print(
            Text(
                f"Version {clean(info.version)} | Python "
                f"{sys.version_info.major}.{sys.version_info.minor}",
                style="dim",
            )
        )
        self.console.print()

    @staticmethod
    def _model_fields(model):
        name = clean(str(getattr(model, "name", "")))
        family = " ".join(
            part
            for part in (
                clean(str(getattr(model, "family", ""))),
                clean(str(getattr(model, "parameters", ""))),
            )
            if part
        )
        caps = ", ".join(clean(str(c)) for c in getattr(model, "capabilities", ()))
        quant = clean(str(getattr(model, "quantization", ""))) or "-"
        return (
            name,
            format_size(getattr(model, "size", 0)),
            quant,
            family or "-",
            caps or "-",
        )

    def models(self, infos, current):
        if not infos:
            self._out(
                "No local models found. Install a model with Ollama, then run forgeai setup."
            )
            return
        rows = [self._model_fields(model) for model in infos]
        current = clean(str(current))
        if self.plain:
            self._out("Installed local models (* = current):")
            for name, size, quant, family, caps in rows:
                mark = "*" if name == current else " "
                self._out(f"{mark} {name} | {size} | {quant} | {family} | {caps}")
            return
        if self.width < SIMPLE_WIDTH:
            self.console.print(
                Text("Installed local models (* = current)", style="bold")
            )
            for name, size, quant, family, caps in rows:
                mark = "*" if name == current else " "
                self.console.print(
                    Text(
                        f"{mark} {name}",
                        style="bold" if mark == "*" else "",
                    )
                )
                self.console.print(
                    Text(f"    {size} | {quant} | {family} | {caps}", style="dim")
                )
            self.console.print()
            return
        table = Table(
            title="Installed local models (* = current)",
            title_justify="left",
            box=None,
            header_style="bold",
            pad_edge=False,
        )
        for column in ("", "Model", "Size", "Quant", "Family / params", "Capabilities"):
            table.add_column(column, overflow="fold")
        for name, size, quant, family, caps in rows:
            table.add_row(
                "*" if name == current else "",
                Text(name, style="bold" if name == current else ""),
                Text(size),
                Text(quant),
                Text(family),
                Text(caps),
            )
        self.console.print(table)
        self.console.print()

    def sessions(self, rows):
        if not rows:
            self._out("No sessions in this workspace.")
            return
        entries = [
            (
                clean(str(row["id"])),
                clean(str(row["mode"] or "")),
                clean(str(row["model"] or "")),
                clean(str(row["status"] or "")),
                clean(str(row["updated_at"] or "")),
            )
            for row in rows
        ]
        if self.plain:
            self._out("Sessions in this workspace, newest first:")
            for sid, mode, model, status, updated in entries:
                self._out(f"{sid} | {mode} | {model} | {status} | {updated}")
            return
        if self.width < 92:
            self.console.print(Text("Sessions in this workspace", style="bold"))
            for sid, mode, model, status, updated in entries:
                line = Text()
                line.append(sid, style="bold")
                line.append(f" | {mode} / {model} | {status} | {updated}", style="dim")
                self.console.print(line)
            self.console.print()
            return
        table = Table(
            title="Sessions in this workspace",
            title_justify="left",
            box=None,
            header_style="bold",
            pad_edge=False,
        )
        for column in ("Session", "Mode", "Model", "Status", "Updated (UTC)"):
            table.add_column(column, overflow="fold")
        for sid, mode, model, status, updated in entries:
            table.add_row(
                Text(sid), Text(mode), Text(model), Text(status), Text(updated)
            )
        self.console.print(table)
        self.console.print()

    def session_summary(self, sid, summary):
        self.end_stream()
        if self.plain:
            self._out(clean(summary))
            return
        self.console.print(Text(f"Session {clean(sid)}", style="bold"))
        self.console.print(Text(clean(summary)))
        self.console.print()

    def diff(self, status, output):
        text = clean(output)
        if self.plain:
            self._out(f"Git ({clean(status)}):")
            if text:
                self._out(text)
            return
        self.console.print(Text(f"Git ({clean(status)})", style="bold"))
        if not text.strip():
            self.console.print(Text("(no output)", style="dim"))
        else:
            self._print_diff_text(text)
        self.console.print()

    def _print_diff_text(self, text):
        for line in text.split("\n"):
            style = ""
            if line.startswith(("+++ ", "--- ", "diff --git", "index ")):
                style = "bold"
            elif line.startswith("@@"):
                style = "cyan"
            elif line.startswith("+"):
                style = "green"
            elif line.startswith("-"):
                style = "red"
            self.console.print(Text(line, style=style))

    def evidence(self, report):
        self.end_stream()
        text = clean(report.evidence())
        if self.plain:
            typer.echo("\n" + text, file=self.stdout)
            return
        state = str(getattr(report, "state", ""))
        style = {
            "COMPLETED": "green",
            "BLOCKED": "yellow",
            "CANCELLED": "yellow",
            "FAILED": "red",
        }.get(state, "cyan")
        self.console.print()
        if self.width >= 32:
            self.console.print(Rule(state, style=style, align="left"))
        else:
            self.console.print(Text(f"Result: {state}", style=style))
        self.console.print(Text(text))
        self.console.print()

    def help(self):
        if self.plain:
            self._out(HELP_TEXT)
            return
        lines = HELP_TEXT.splitlines()
        for line in lines:
            if not line.startswith(" "):
                self.console.print(Text(line, style="bold cyan"))
            elif line.lstrip().startswith("/"):
                command, _, rest = line.strip().partition("  ")
                self.console.print(
                    Text.assemble(
                        ("  " + command, "bold"),
                        ("  " + rest.strip() if rest.strip() else "", ""),
                    )
                )
            else:
                self.console.print(Text(line, style="dim"))
        self.console.print()

    def session_header(self, sid, mode, model):
        text = f"Session {clean(sid)} | {clean(mode)} / {clean(model)}"
        if self.plain:
            typer.echo(text, file=self.stdout)
        else:
            self.console.print(Text(text, style="dim"))

    def info(self, text):
        if self.plain:
            self._out(text)
        else:
            self.console.print(Text(clean(text)))

    def success(self, text):
        if self.plain:
            self._out(text)
        else:
            self.console.print(Text(clean(text), style="green"))

    def error(self, text):
        if self.plain:
            self._out(f"Error: {clean(text)}")
        else:
            self.console.print(Text(f"Error: {clean(text)}", style="bold red"))
