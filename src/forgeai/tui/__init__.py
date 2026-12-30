"""CyberForge terminal user interface for ForgeAI.

The TUI is an observer of the shared interactive controller. It never performs
engine work itself; see docs/ui/EVENT_INTEGRATION.md and docs/UI_INTEGRATION.md.
"""

from __future__ import annotations


def run_cyberforge(
    *, workspace=None, app_version=None, demo=False, pause_on_error=True
):
    """Run the CyberForge TUI and return its process exit code."""
    from .app import CyberForgeApp
    from .themes.tokens import theme_for_environment

    app = CyberForgeApp(
        workspace=workspace,
        app_version=app_version,
        theme_key=theme_for_environment(),
        demo=demo,
        pause_on_error=pause_on_error,
    )
    try:
        result = app.run()
        return result if result is not None else app.return_code or 0
    finally:
        app.closed.set()
        if app.controller_thread.ident is not None:
            app.controller_thread.join()


__all__ = ["run_cyberforge"]
