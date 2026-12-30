"""Textual shell. Only the shared controller interprets commands and runs tasks."""

from __future__ import annotations

import inspect
import threading
from concurrent.futures import Future
from typing import ClassVar

import typer
from textual.app import App
from textual.binding import Binding

from .. import __version__
from .adapter import ControllerRequest, CyberUI
from .brand import brand_ascii_only
from .dialogs import (
    ApprovalDialog,
    CommandPalette,
    CyberModal,
    ExitDialog,
    HelpDialog,
    SidebarOverlay,
)
from .events import command_query
from .screens import MainScreen
from .state import MODE_ORDER, UIState
from .themes.tokens import (
    DEFAULT_THEME,
    ELAPSED_INTERVAL_SECONDS,
    all_textual_themes,
    default_variables,
    palette,
    reduced_motion_enabled,
    resolve_theme,
)
from .widgets import StatusBar, StreamingMessage, Themed


class CyberForgeApp(App[int]):
    TITLE = "ForgeAI"
    CSS_PATH = "cyberforge.tcss"
    ENABLE_COMMAND_PALETTE = False
    HORIZONTAL_BREAKPOINTS: ClassVar = [
        (0, "-narrow"),
        (60, "-single"),
        (90, "-compact"),
        (120, "-full"),
    ]
    VERTICAL_BREAKPOINTS: ClassVar = [(0, "-short"), (23, "-normal")]
    BINDINGS: ClassVar = [
        Binding(key, action, label, priority=True, show=False)
        for key, action, label in (
            ("f1", "help", "Help"),
            ("f2", "sidebar", "Sidebar"),
            ("f3", "models", "Models"),
            ("f4", "mode", "Change mode"),
            ("f5", "sessions", "Sessions"),
            ("ctrl+p", "command_palette", "Commands"),
            ("ctrl+c", "cancel", "Cancel"),
            ("ctrl+q", "quit", "Quit"),
            ("ctrl+y", "copy_latest", "Copy latest response"),
            ("ctrl+end", "follow", "Resume following"),
        )
    ]

    def __init__(
        self,
        *,
        workspace=None,
        app_version=None,
        theme_key=DEFAULT_THEME,
        demo=None,
        pause_on_error=True,
    ):
        super().__init__()
        self.workspace = workspace
        self.demo = bool(demo)
        self.demo_controller = demo
        self.pause_on_error = pause_on_error
        self.ascii_only = brand_ascii_only()
        self.state = UIState(
            version=app_version or __version__, theme=resolve_theme(theme_key)
        )
        for theme in all_textual_themes():
            self.register_theme(theme)
        self.theme = self.state.theme
        if reduced_motion_enabled():
            self.animation_level = "none"
        self.flash_text = ""
        self.flash_timer = None
        self.pending_read = None
        self.closed = threading.Event()
        self.ui = CyberUI(self)
        self.controller_thread = threading.Thread(
            target=self._run_controller, name="ForgeAI controller"
        )

    @property
    def palette(self):
        return palette(self.state.theme)

    @property
    def timeline_follow(self):
        return self.state.follow

    def get_theme_variable_defaults(self):
        return default_variables()

    def get_default_screen(self):
        self.main = MainScreen()
        return self.main

    def on_mount(self):
        self.set_interval(ELAPSED_INTERVAL_SECONDS, self._update_elapsed)
        self.call_after_refresh(self.controller_thread.start)

    def _run_controller(self):
        from ..cli import run_interactive

        code = 0
        try:
            controller = self.demo_controller if self.demo else run_interactive
            controller(
                self.ui, workspace=self.workspace, app_version=self.state.version
            )
        except typer.Exit as exc:
            code = exc.exit_code
        except (KeyboardInterrupt, EOFError):
            self.ui.cancel()
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
        except Exception as exc:  # noqa: BLE001 - report only the exception type at the UI boundary
            code = 1
            self.ui.last_error = (
                f"Interactive controller stopped ({type(exc).__name__}).",
                "Retry with forgeai --ui classic.",
            )
        finally:
            self.post_message(ControllerRequest(self._controller_finished, (code,)))

    async def _controller_finished(self, code):
        await self.ui.finish_stream(self.ui.cancelled())
        if code and self.pause_on_error and not self.is_headless:
            self.push_screen(
                ExitDialog(*self.ui.last_error, code=code), lambda _: self.exit(code)
            )
        else:
            self.exit(code)

    def _stop(self):
        self.closed.set()
        self.ui.cancel()

    def on_unmount(self):
        self._stop()

    async def on_controller_request(self, event: ControllerRequest):
        """Serialize controller updates, including stream writes, on the app queue."""
        if self.closed.is_set():
            return
        try:
            result = event.callback(*event.args)
            if inspect.isawaitable(result):
                result = await result
        except Exception as exc:
            if event.reply is None:
                raise
            event.reply.set_exception(exc)
        else:
            if event.reply is not None:
                event.reply.set_result(result)

    def open_dialog(self, dialog_type, args, kwargs):
        reply = Future()
        if self.ui.cancelled():
            reply.set_result(None)
            return reply
        dialog = dialog_type(*args, **kwargs)
        if isinstance(self.screen, CyberModal):
            # An informational overlay must not obscure an engine request.
            self.screen.action_cancel()
        self.state.waiting_approval = isinstance(dialog, ApprovalDialog)
        self.main.refresh_chrome()

        def resolve(value):
            self.state.waiting_approval = False
            self.main.refresh_chrome()
            reply.set_result(value)

        self.push_screen(dialog, resolve)
        return reply

    def request_input(self, info):
        if info:
            self.ui.apply_info(info)
        if self.state.setup_active:
            self.main.hide_setup_card()
        self.state.busy = self.state.task_active = self.state.waiting_approval = False
        self.state.reading = True
        self.pending_read = Future()
        self.main.editor.set_submit_enabled(True)
        if self.screen is self.main:
            self.main.editor.focus()
        self.main.refresh_chrome()
        return self.pending_read

    def submit_composer(self, value, *, shortcut=False):
        state = self.state
        if (
            self.screen is not self.main
            or not state.reading
            or state.busy
            or state.setup_active
            or self.pending_read is None
        ):
            self.blocked_submit_notice()
            return
        if not value.strip():
            return
        reply, self.pending_read = self.pending_read, None
        state.reading = False
        state.busy = True
        editor = self.main.editor
        editor.set_submit_enabled(False)
        if not shortcut:
            editor.append_history(value)
            editor.clear_draft()
        self.main.refresh_chrome()
        reply.set_result(value)

    def blocked_submit_notice(self):
        self.flash("Waiting for the controller. Draft kept.")

    def flash(self, message):
        if self.flash_timer:
            self.flash_timer.stop()
        self.flash_text = message
        self.main.query_one(StatusBar).update_bar()
        self.flash_timer = self.set_timer(3, self._clear_flash)

    def _clear_flash(self):
        self.flash_text = ""
        self.main.query_one(StatusBar).update_bar()

    def _update_elapsed(self):
        if self.state.task_active:
            self.main.query_one(StatusBar).update_bar()
            self.main.query_one("#side-task").refresh()

    def on_follow_changed(self, value):
        self.main.query_one(StatusBar).update_bar()

    def on_timeline_layout_changed(self):
        self.main.timeline.on_timeline_layout_changed()

    def apply_theme(self, key):
        self.state.theme = self.theme = key
        for widget in self.main.query(Themed):
            widget.refresh(layout=True)

    def action_help(self):
        if self.screen is self.main:
            self.push_screen(HelpDialog())

    def action_sidebar(self):
        if isinstance(self.screen, SidebarOverlay):
            self.screen.action_cancel()
        elif self.screen is self.main:
            if self.size.width < 90:
                self.push_screen(SidebarOverlay())
            else:
                self.main.toggle_class("sidebar-off")

    def _shortcut(self, command):
        if self.screen is self.main:
            self.submit_composer(command, shortcut=True)

    def action_models(self):
        self._shortcut("/model")

    def action_sessions(self):
        self._shortcut("/sessions")

    def action_mode(self):
        if self.screen is self.main:
            next_mode = MODE_ORDER[
                (MODE_ORDER.index(self.state.mode) + 1) % len(MODE_ORDER)
            ]
            self._shortcut("/" + next_mode)

    def action_command_palette(self):
        if self.screen is not self.main:
            return
        if not self.state.reading:
            self.blocked_submit_notice()
            return
        self.push_screen(CommandPalette(), self._choose_command)

    def _choose_command(self, entry):
        if entry is None:
            return
        text = command_query(entry)
        if entry.insert_only:
            editor = self.main.editor
            editor.set_text(text + editor.text)
        else:
            self._shortcut(text)

    def action_copy_latest(self):
        if self.screen is self.main:
            messages = list(self.main.query(StreamingMessage))
            if messages:
                self.copy_to_clipboard(messages[-1].text_value)
                self.flash("Copy requested from terminal.")
            else:
                self.flash("No response to copy.")

    def action_follow(self):
        if self.screen is self.main:
            self.main.timeline.action_follow()

    def action_cancel(self):
        if not self.state.reading:
            self.ui.cancel()
            self.flash("Cancellation requested")
        elif self.screen is self.main:
            self.main.editor.dismiss_completion()
            self.flash("Idle. Draft kept.")
        if isinstance(self.screen, CyberModal):
            self.screen.action_cancel()

    def action_quit(self):
        self._stop()
        self.exit(0)
