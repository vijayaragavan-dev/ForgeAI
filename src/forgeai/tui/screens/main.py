"""Keep the editor and scrollback mounted across resizes and modal screens."""

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen

from ..widgets import (
    BootPanel,
    Composer,
    ComposerDock,
    HeaderBar,
    QuickActionRow,
    SetupCard,
    SidebarPanel,
    StatusBar,
    Timeline,
    WelcomePanel,
)
from ..widgets.welcome import QUICK_ACTION_MAP


class MainScreen(Screen):
    AUTO_FOCUS = "#composer"

    def compose(self) -> ComposeResult:
        yield HeaderBar()
        with Horizontal(id="shell-body"):
            yield SidebarPanel(id="sidebar")
            with Vertical(id="conversation"):
                with Timeline():
                    yield BootPanel()
                yield ComposerDock()
        yield StatusBar(id="statusbar")

    @property
    def timeline(self) -> Timeline:
        return self.query_one(Timeline)

    @property
    def editor(self) -> Composer:
        return self.query_one(Composer)

    def refresh_chrome(self) -> None:
        self.query_one(HeaderBar).refresh_content()
        self.query_one(SidebarPanel).refresh_all()
        self.query_one(ComposerDock).refresh_all()
        self.query_one(StatusBar).update_bar()

    def show_setup_card(self) -> SetupCard:
        self.app.state.setup_active = True
        self.query_one(ComposerDock).display = False
        if not self.query(SetupCard):
            card = SetupCard(self.app.state.version, "Local setup")
            self.timeline.append(card)
            return card
        return self.query_one(SetupCard)

    def hide_setup_card(self) -> None:
        self.app.state.setup_active = False
        self.query_one(ComposerDock).display = True
        for card in self.query(SetupCard):
            card.remove()

    def show_welcome(self) -> None:
        self.hide_setup_card()
        if not self.query(WelcomePanel):
            self.timeline.append(WelcomePanel(), follow=False)
        self.refresh_chrome()

    def on_quick_action_row_pressed(self, event: QuickActionRow.Pressed) -> None:
        item = QUICK_ACTION_MAP[event.key]
        if item["needs_workspace"] and not self.app.state.workspace_root:
            self.app.flash("Open a project with /workspace first.")
            return
        if self.editor.text.strip():
            self.app.flash("Clear the current draft first.")
            self.editor.focus()
            return
        self.editor.set_text(item["draft"])

    def on_resize(self, event) -> None:
        if not self.is_mounted or not self.query(Composer):
            return
        self.app.state.size = tuple(event.size)
        self.timeline.remember_follow_for_resize()
        self.refresh_chrome()
        for panel in self.query(WelcomePanel):
            panel.refresh_all()
        if self.app.state.has_conversation:
            self.call_after_refresh(self.timeline.restore_follow_after_resize)
