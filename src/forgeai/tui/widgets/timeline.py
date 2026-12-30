"""Scrollback surface with honest follow-mode semantics."""

from __future__ import annotations

from textual.binding import Binding
from textual.containers import VerticalScroll

from ..themes.tokens import CyberPalette
from .base import Themed


class BootPanel(Themed):
    """Brief startup placeholder shown until the first engine event arrives."""

    def __init__(self, **kwargs):
        kwargs.setdefault("id", "boot-panel")
        kwargs.setdefault("classes", "card boot-card")
        super().__init__(self._build, **kwargs)

    def _build(self, palette: CyberPalette) -> str:
        try:
            demo = bool(getattr(self.app, "demo", False))
        except Exception:  # noqa: BLE001
            demo = False
        if demo:
            return "Starting CyberForge synthetic demo (no engine, no network)…"
        return "Starting ForgeAI locally… checking workspace and local Ollama."


class Timeline(VerticalScroll):
    """Conversation scrollback.

    New content only auto-scrolls while follow mode is on. Scrolling up pauses
    follow; Ctrl+End or returning to the bottom resumes it. New engine events
    never yank a reader who is inspecting history.
    """

    can_focus = True
    BINDINGS = (
        Binding("ctrl+end", "follow", "Follow", show=False),
        Binding("end", "follow", "Follow", show=False),
        Binding("home", "scroll_top", "Top", show=False),
    )

    def __init__(self, **kwargs):
        kwargs.setdefault("id", "timeline")
        super().__init__(**kwargs)
        self._auto_scrolling = False
        self._follow_before_resize = True

    # -- app integration ----------------------------------------------
    def _app_state(self):
        try:
            return self.app.state
        except Exception:  # noqa: BLE001 - can run before mount
            return None

    def _set_follow(self, value: bool) -> None:
        state = self._app_state()
        if state is None:
            return
        value = bool(value)
        if state.follow == value:
            return
        state.follow = value
        if self.is_mounted:
            self.app.on_follow_changed(value)

    def watch_scroll_y(self, old_value: float | None, new_value: float) -> None:
        super().watch_scroll_y(old_value, new_value)
        if getattr(self, "_auto_scrolling", False):
            return
        try:
            max_y = float(self.max_scroll_y)
        except Exception:  # noqa: BLE001
            return
        if max_y <= 0:
            self._set_follow(True)
            return
        # Textual reports scroll_y in cells; one cell tolerance at the bottom.
        at_end = new_value >= max(0.0, max_y - 0.5)
        if not at_end and float(new_value) < float(old_value or 0.0):
            self._set_follow(False)
        elif at_end:
            self._set_follow(True)

    def _scroll_to_end_soon(self) -> None:
        def do_scroll() -> None:
            state = self._app_state()
            if state is not None and not state.follow:
                return
            self._auto_scrolling = True
            try:
                self.scroll_end(animate=False, immediate=True)
            finally:
                self._auto_scrolling = False

        self.call_after_refresh(do_scroll)

    def _remove_boot_panel(self) -> None:
        for boot in self.query(BootPanel):
            boot.remove()

    # -- append API ----------------------------------------------------
    def append(
        self, widget, *, follow: bool | None = None, force: bool = False
    ) -> None:
        """Mount a widget at the end of the timeline; scroll only in follow mode."""
        self._remove_boot_panel()
        state = self._app_state()
        should_follow = force or (
            follow if follow is not None else (state is None or state.follow)
        )
        self.mount(widget)
        if should_follow:
            self._scroll_to_end_soon()

    async def append_async(self, widget, *, follow: bool | None = None) -> None:
        self._remove_boot_panel()
        state = self._app_state()
        should_follow = (
            follow if follow is not None else (state is None or state.follow)
        )
        await self.mount(widget)
        if should_follow:
            self._scroll_to_end_soon()

    def on_timeline_layout_changed(self, *, force: bool = False) -> None:
        """Content height changed (expand/collapse, late stream lines)."""
        state = self._app_state()
        if force or (state is not None and state.follow):
            self._scroll_to_end_soon()

    def remember_follow_for_resize(self) -> None:
        state = self._app_state()
        self._follow_before_resize = True if state is None else bool(state.follow)

    def restore_follow_after_resize(self) -> None:
        if self._follow_before_resize:
            self._scroll_to_end_soon()

    # -- actions -------------------------------------------------------
    def action_follow(self) -> None:
        self._set_follow(True)
        self._scroll_to_end_soon()

    def action_scroll_top(self) -> None:
        self._auto_scrolling = True
        try:
            self.scroll_home(animate=False, immediate=True)
        finally:
            self._auto_scrolling = False
        self._set_follow(False)
