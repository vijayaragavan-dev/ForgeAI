"""Offline end-to-end checks of the CyberForge controller boundary."""

import asyncio
import threading
from functools import partial
from types import SimpleNamespace

import pytest
from textual.widgets import Button, Input
from typer.testing import CliRunner

from forgeai import __version__, cli, config
from forgeai.model import LocalModel, ModelInfo, Reply
from forgeai.storage import Store
from forgeai.tui.dialogs import (
    ApprovalDialog,
    CommandPalette,
    DiffViewer,
    HelpDialog,
    ModelSelector,
    SessionBrowser,
    SidebarOverlay,
)
from forgeai.tui.widgets import Composer, PlanCard, StreamingMessage, ToolActivity
from forgeai.ui import StatusInfo


def app_for(monkeypatch, controller):
    from forgeai.tui.app import CyberForgeApp

    monkeypatch.setattr(cli, "run_interactive", controller)
    return CyberForgeApp()


async def until(pilot, condition):
    try:
        async with asyncio.timeout(5):
            while not condition():
                worker = pilot.app.controller_thread
                assert worker.ident is None or worker.is_alive(), (
                    pilot.app.ui.last_error
                )
                # Waiting for every widget's queue here can include a setup
                # panel that is being unmounted. Drain the stable screen below.
                await asyncio.sleep(0.01)
            await pilot.pause()
    except TimeoutError:
        pytest.fail(
            f"Wait at {condition.__code__.co_firstlineno}: {pilot.app.screen!r}, "
            f"focus {pilot.app.focused!r}, reading={pilot.app.state.reading}, "
            f"mode={pilot.app.state.mode}"
        )


def welcome(ui, root):
    ui.set_workspace(str(root))
    ui.welcome(StatusInfo(__version__, str(root), "ask", "qwen3:1.7b", "ready"))


def test_cold_start_at_40_columns(monkeypatch, tmp_path):
    def controller(ui, **kwargs):
        welcome(ui, tmp_path)
        ui.read("ask> ", multiline=True)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(40, 22)) as pilot:
            await until(pilot, lambda: app.state.reading)
            assert app.main.editor.content_size.width >= 30
            assert not app.query_one("#sidebar").display
            await pilot.press("h", "i")
            assert app.main.editor.text == "hi"
            app.main.editor.append_history("token=should-not-be-recalled")
            await pilot.press("up")
            assert app.main.editor.text == "hi"

    asyncio.run(exercise())


def test_welcome_draft_breakpoints_and_keyboard(monkeypatch, tmp_path):
    lines = []

    def controller(ui, **kwargs):
        welcome(ui, tmp_path)
        while True:
            lines.append(ui.read("ask> ", multiline=True))

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(130, 34)) as pilot:
            await until(pilot, lambda: app.state.reading)
            editor = app.query_one(Composer)
            assert app.focused is editor
            assert (
                "What will you forge today?"
                in app.query_one("#welcome-hero").render().plain
            )
            app.query_one("#quick-plan").focus()
            await pilot.press("enter")
            await until(pilot, lambda: editor.text == "/plan ")
            assert not lines
            editor.clear_draft()
            await pilot.press("a", "ctrl+j", "b")
            assert editor.text == "a\nb"
            for width, layout, panel in [
                (120, "-full", 34),
                (100, "-compact", 26),
                (90, "-compact", 26),
                (89, "-single", 0),
                (80, "-single", 0),
                (76, "-single", 0),
                (60, "-single", 0),
                (48, "-narrow", 0),
                (40, "-narrow", 0),
            ]:
                await pilot.resize_terminal(width, 28)
                await pilot.pause()
                assert app.screen.has_class(layout)
                side = app.query_one("#sidebar")
                assert side.outer_size.width == panel if panel else not side.display
                assert editor.text == "a\nb"
                assert 0 < editor.region.bottom < 28
                assert app.query_one("#timeline").size.height > 5
                meta = app.query_one("#header-meta")
                assert meta.render().cell_len <= meta.size.width
            await pilot.press("f2")
            assert isinstance(app.screen, SidebarOverlay)
            await pilot.press("f2", "f1")
            assert isinstance(app.screen, HelpDialog)
            await pilot.press("escape", "enter")
            await until(pilot, lambda: lines and app.state.reading)
            assert lines == ["a\nb"]
            await pilot.press("up")
            assert editor.text == "a\nb"
            await pilot.press("down")
            assert editor.text == ""
            await pilot.press("slash")
            assert isinstance(app.screen, CommandPalette)
            await pilot.press("p", "l", "a", "n", "enter")
            assert editor.text == "/plan " and lines == ["a\nb"]
            await pilot.press("f4")
            await until(pilot, lambda: len(lines) == 2)
            assert lines[-1] == "/plan" and editor.text == "/plan "
            editor.clear_draft()
            await pilot.press("slash", "t", "h", "e", "m", "e", "enter")
            assert editor.text == "/theme " and lines == ["a\nb", "/plan"]
            await pilot.press("c", "y", "a", "n", "enter")
            await until(pilot, lambda: app.state.reading)
            assert lines[-1] == "/theme cyan"
            await pilot.press("ctrl+q")
        assert app.return_value == 0
        app.controller_thread.join(timeout=3)
        assert not app.controller_thread.is_alive()

    asyncio.run(exercise())


def test_plan_does_not_approve_next_request(monkeypatch):
    answers = []
    command = (
        'Runs with your privileges\n{"argv":["python","-V"],"cwd":"demo","timeout":15}'
    )

    def controller(ui, **kwargs):
        answers.append(ui.approve('Plan:\n["Check version"]'))
        for _ in range(6):
            answers.append(ui.approve(command))
        answers.append(ui.cancelled())

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(104, 30)) as pilot:
            for i, keys in enumerate(
                [
                    ("shift+tab", "y", "e", "s", "enter"),
                    ("enter",),
                    ("shift+tab", "1", "enter"),
                    ("shift+tab", "Y", "E", "S", "enter"),
                    ("shift+tab", "y", "e", "s", "space", "enter"),
                    ("escape",),
                    ("ctrl+c",),
                ]
            ):
                await until(
                    pilot,
                    lambda i=i: (
                        len(answers) == i and isinstance(app.screen, ApprovalDialog)
                    ),
                )
                assert app.focused.id == "approval-reject"
                assert app.screen.query_one(Input).value == ""
                assert app.screen.query_one("#approval-approve", Button).disabled
                if i:
                    assert command in app.screen.build_body(app.palette).plain
                if i == 2:
                    await pilot.resize_terminal(40, 22)
                    assert app.screen.query_one("#approval-scroll").size.height > 1
                await pilot.press(*keys)
        assert answers == [True, False, False, False, False, False, False, True]

    asyncio.run(exercise())


@pytest.mark.parametrize("closing", ["ctrl+q", "disconnect"])
def test_close_with_unsubmitted_yes_releases_controller(monkeypatch, closing):
    answers = []

    def controller(ui, **kwargs):
        answers.append(
            ui.approve("Permanently delete local history and undo snapshots for abc?")
        )

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test() as pilot:
            await until(pilot, lambda: isinstance(app.screen, ApprovalDialog))
            await pilot.press("shift+tab", "y", "e", "s")
            assert app.screen.query_one(Input).value == "yes"
            assert not answers
            if closing == "ctrl+q":
                await pilot.press("ctrl+q")
        await asyncio.to_thread(app.controller_thread.join, 2)
        assert answers == [False] and not app.controller_thread.is_alive()

    asyncio.run(exercise())


def test_approval_rejects_bracketed_paste_and_clipboard_shortcut(monkeypatch):
    from textual.events import Paste

    answers = []

    def controller(ui, **kwargs):
        answers.append(ui.confirm("Download installer?"))
        ui.read("ask> ", multiline=True)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(60, 24)) as pilot:
            await until(pilot, lambda: isinstance(app.screen, ApprovalDialog))
            await pilot.press("shift+tab")
            field = app.screen.query_one(Input)
            field.post_message(Paste("yes\n"))
            await pilot.pause()
            assert field.value == ""
            app.copy_to_clipboard("yes")
            await pilot.press("ctrl+v", "enter")
            await until(pilot, lambda: app.state.reading)
            assert answers == [False]

    asyncio.run(exercise())


def test_real_controller_ask_resume_forget_and_workspace_reset(
    repo, tmp_path, monkeypatch
):
    from forgeai.tui.app import CyberForgeApp
    from forgeai.tui.widgets import EvidenceCard, NoticeCard, SessionSummaryCard

    def respond(self, messages, *, emit, **kwargs):
        emit("Hello **world**\n")
        return Reply("Hello **world**")

    history = tmp_path / "history"
    monkeypatch.chdir(repo.root)
    monkeypatch.setattr(cli, "Store", partial(Store, folder=history))
    monkeypatch.setattr(LocalModel, "check", lambda _: {"tools"})
    monkeypatch.setattr(LocalModel, "chat", respond)
    monkeypatch.setattr(
        LocalModel, "catalog", staticmethod(lambda: [ModelInfo("test:1", 12)])
    )
    app = CyberForgeApp(workspace=repo.root)

    async def exercise():
        async with app.run_test(size=(120, 34)) as pilot:
            await until(pilot, lambda: app.state.reading)
            assert app.state.version == __version__
            assert app.state.workspace_root == str(repo.root)
            assert (
                "\n"
                in app.query_one("#side-workspace").render().plain.split("path")[-1]
            )
            editor = app.query_one(Composer)

            async def enter(value):
                editor.set_text(value)
                await pilot.press("enter")
                await until(pilot, lambda: app.state.reading)

            await enter("What is a tuple?")
            assert app.query_one(EvidenceCard).state == "COMPLETED"
            assert app.query_one(StreamingMessage).text_value == "Hello **world**\n"
            sid = app.state.session
            assert sid and app.state.prior and app.ui.last_metrics
            await pilot.press("f4")
            await until(pilot, lambda: app.state.mode == "plan" and app.state.reading)
            await pilot.press("f4")
            await until(pilot, lambda: app.state.mode == "build" and app.state.reading)
            await pilot.press("f5")
            await until(pilot, lambda: isinstance(app.screen, SessionBrowser))
            await pilot.press("enter")
            await until(pilot, lambda: app.state.reading)
            assert app.state.mode == "ask" and app.state.restored_session == sid
            assert app.query_one(SessionSummaryCard).sid == sid
            await pilot.press("f5")
            await until(pilot, lambda: isinstance(app.screen, SessionBrowser))
            await pilot.click("#session-forget")
            await until(pilot, lambda: isinstance(app.screen, ApprovalDialog))
            assert app.screen.proposal.identifier == sid
            await pilot.press("escape")
            await until(pilot, lambda: app.state.reading)
            await pilot.press("f5")
            await until(pilot, lambda: isinstance(app.screen, SessionBrowser))
            assert app.screen.entries[0]["id"] == sid
            await pilot.press("escape")
            await until(pilot, lambda: app.state.reading)
            await enter("/clear")
            assert not app.state.prior and not app.state.restored_session
            await pilot.press("f3")
            await until(pilot, lambda: isinstance(app.screen, ModelSelector))
            await pilot.press("enter")
            await until(pilot, lambda: app.state.reading)
            assert app.state.model == "test:1"
            await enter("/model gpt-oss:20b")
            assert app.state.model == "test:1"
            assert "research-only" in list(app.query(NoticeCard))[-1].text_value.lower()
            await enter("/workspace none")
            assert app.state.workspace_root is None and not app.state.active_session
            await enter("/build")
            assert app.state.mode == "ask"
            assert "requires a project" in list(app.query(NoticeCard))[-1].text_value
            await enter("/theme high-contrast")
            assert app.palette.key == "contrast"
            editor.set_text("/exit")
            await pilot.press("enter")
        assert app.return_value == 0

    asyncio.run(exercise())


def test_recovery_and_read_only_overlays(monkeypatch):
    from forgeai.tui.dialogs import (
        ChooseDialog,
        PathInputDialog,
        PlanDraftDialog,
        ScrollableInfo,
    )
    from forgeai.tui.widgets import SetupCard

    choices = []
    info = StatusInfo(__version__, "demo", "ask", "local", "unavailable")

    def controller(ui, **kwargs):
        ui.onboarding(__version__, "Ollama unavailable")
        ui.status_line("Failed", "Check local runtime")
        choices.append(ui.choose("Recovery", [("retry", "Retry"), ("quit", "Quit")]))
        choices.append(ui.ask_path("New workspace"))
        choices.append(ui.confirm("Download the installer?"))
        choices.append(ui.edit_plan(["Inspect x.py"]))
        choices.append(ui.pick_model([], "local"))
        ui.diagnostics(["No response"])
        ui.status(info)
        ui.about(info)
        ui.commands()
        ui.doctor(info, checks=[("Model", "fail", "Offline")])
        ui.error("Local service unavailable.")
        ui.read("ask> ", multiline=True)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(60, 24)) as pilot:
            await until(pilot, lambda: isinstance(app.screen, ChooseDialog))
            assert app.main.query_one(SetupCard).entries[-1] == (
                "Failed",
                "Check local runtime",
            )
            assert not app.main.query_one("#composer-dock").display
            await pilot.press("down", "enter")
            for cls in (
                PathInputDialog,
                ApprovalDialog,
                PlanDraftDialog,
                ModelSelector,
            ):
                await until(pilot, lambda cls=cls: isinstance(app.screen, cls))
                await pilot.press("escape")
            assert choices == ["quit", "", False, ["Inspect x.py"], None]
            for name in (
                "Diagnostics",
                "Status",
                "About ForgeAI",
                "Commands",
                "ForgeAI doctor",
            ):
                await until(
                    pilot,
                    lambda name=name: (
                        isinstance(app.screen, ScrollableInfo)
                        and app.screen.title_text.startswith(name)
                    ),
                )
                if name == "ForgeAI doctor":
                    assert "Offline" in app.screen.build_body(app.palette).plain
                await pilot.press("escape")
            await until(pilot, lambda: app.state.reading)
            assert app.state.runtime == "unavailable"
            assert "unavailable" in app.query_one(".tone-error").render().plain

    asyncio.run(exercise())


def test_invalid_ui_even_without_a_tty():
    result = CliRunner().invoke(cli.app, ["--ui", "not-a-ui"])
    assert result.exit_code == 2


@pytest.mark.parametrize(
    "key,value",
    [
        ("TERM", "dumb"),
        ("NO_COLOR", ""),
        ("FORGEAI_REDUCED_COLOR", "1"),
        ("FORGEAI_THEME", "plain"),
        ("FORGEAI_UI", "classic"),
    ],
)
def test_respects_plain_environment(monkeypatch, key, value):
    monkeypatch.setattr(cli, "_real_tty", lambda: True)
    monkeypatch.setenv(key, value)
    assert not cli._should_use_cyberforge()


def test_routing_checks_color_tty_and_missing_dependency(monkeypatch, repo):
    import sys

    from forgeai import tui

    for key in (
        "TERM",
        "NO_COLOR",
        "FORGEAI_REDUCED_COLOR",
        "FORGEAI_THEME",
        "FORGEAI_UI",
    ):
        monkeypatch.delenv(key, raising=False)
    assert not cli._should_use_cyberforge(explicit="cyberforge")
    monkeypatch.setattr(cli, "_real_tty", lambda: True)
    assert cli._should_use_cyberforge()
    assert not cli._should_use_cyberforge(plain=True)
    assert not cli._should_use_cyberforge(pre_settings=config.Settings(color=False))
    assert not cli._should_use_cyberforge(explicit="classic")
    used = []
    monkeypatch.setattr(
        tui, "run_cyberforge", lambda **kw: used.append(kw["app_version"])
    )
    monkeypatch.setattr(cli, "run_interactive", lambda ui, **kw: used.append(ui.plain))
    cli.interactive(workspace=repo.root)
    (repo.root / ".forgeai.toml").write_text("color = false\n", encoding="utf-8")
    cli.interactive(workspace=repo.root)
    monkeypatch.chdir(repo.root)
    cli.interactive()
    assert used == [__version__, True, True]
    monkeypatch.setitem(sys.modules, "textual", None)
    assert not cli._should_use_cyberforge()


@pytest.mark.parametrize("real_stdout_tty", [False, True])
def test_worker_terminal_check_unwraps_textual_stdout_capture(
    monkeypatch, tmp_path, real_stdout_tty
):
    import sys

    class Stream:
        def __init__(self, tty, fd=0):
            self._tty = tty
            self._fd = fd

        def isatty(self):
            return self._tty

        def fileno(self):
            return self._fd

    seen = []

    def controller(ui, **kwargs):
        seen.append(
            (
                sys.stdout.isatty(),
                sys.stdout.fileno(),
                cli.terminal(),
                cli._real_tty(),
            )
        )
        ui.read("ask> ", multiline=True)

    app = app_for(monkeypatch, controller)
    monkeypatch.setattr(sys, "stdin", Stream(True, 0))
    monkeypatch.setattr(sys, "__stdout__", Stream(real_stdout_tty, 1))

    async def exercise():
        async with app.run_test() as pilot:
            await until(pilot, lambda: len(seen) == 1)

    asyncio.run(exercise())
    assert seen == [(True, -1, real_stdout_tty, real_stdout_tty)]


def test_cancel_stream_during_tool_activity(monkeypatch, tmp_path):
    released = threading.Event()

    def controller(ui, **kwargs):
        welcome(ui, tmp_path)
        ui.begin_task()
        ui.user("Check this file", "plan")
        ui.state("PLANNING")
        ui.notify("1. Inspect demo.py\n2. Check result")
        ui.notify("Pending: read_file")
        ui.notify("Running: read_file")
        ui.tool_event(
            "done", "read_file", SimpleNamespace(status="error", output="\x1b[2Jbad")
        )
        ui.stream("**First**")
        ui.stream(" line\n")
        while not ui.cancelled() and not released.wait(0.01):
            pass
        ui.end_stream(cancelled=ui.cancelled())
        ui.state("CANCELLED")
        ui.reset_cancel()
        ui.read("plan> ", multiline=True)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test() as pilot:
            await until(pilot, lambda: app.state.stream_active)
            assert app.query_one(PlanCard).files == ["demo.py"]
            assert len(app.query(ToolActivity)) == 1
            tool = app.query_one(ToolActivity)
            assert tool.status == "Failed" and "\x1b" not in tool.output
            tool.focus()
            await pilot.press("space")
            assert tool.expanded
            editor = app.query_one(Composer)
            editor.set_text("next task")
            await pilot.press("enter")
            assert editor.text == "next task"
            await pilot.resize_terminal(48, 28)
            await pilot.press("ctrl+c")
            await until(pilot, lambda: app.state.reading)
            response = app.query_one(StreamingMessage)
            assert response.text_value == "**First** line\n"
            assert response.finalized and response.cancelled
            assert app.state.task_state == "CANCELLED" and editor.text == "next task"

    try:
        asyncio.run(exercise())
    finally:
        released.set()


def test_searchable_models_sessions_and_wide_diff(monkeypatch, tmp_path):
    decisions = []

    def controller(ui, **kwargs):
        welcome(ui, tmp_path)
        models = [ModelInfo("alpha", 1), ModelInfo("beta", 2, capabilities=("tools",))]
        decisions.append(ui.pick_model(models, "alpha"))
        ui.sessions([{"id": "abc", "mode": "build"}, {"id": "def", "mode": "ask"}])
        decisions.append(ui.read("ask> ", multiline=True))
        ui.diff("ok", "--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n-a\n+b")
        decisions.append(ui.set_theme("midnight-cyan")[0])
        decisions.append(ui.set_theme("bad-theme")[0])
        ui.read("ask> ", multiline=True)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(166, 38)) as pilot:
            await until(pilot, lambda: isinstance(app.screen, ModelSelector))
            await pilot.press("b", "e", "enter")
            await until(pilot, lambda: isinstance(app.screen, SessionBrowser))
            app.screen.query_one("#session-search").focus()
            await pilot.press("down", "enter")
            await until(pilot, lambda: isinstance(app.screen, DiffViewer))
            await pilot.press("s")
            assert app.screen.split
            await pilot.resize_terminal(76, 28)
            await pilot.pause()
            assert not app.screen.split
            await pilot.press("escape")
            await until(pilot, lambda: app.state.reading)
            assert app.palette.key == "cyan"
            assert decisions == ["beta", "/resume def", True, False]

    asyncio.run(exercise())


def test_approval_review_all_lines_and_no_mutation_for_rejected_and_stale_writes(
    monkeypatch, repo, tmp_path
):
    from contextlib import closing

    from forgeai.tools import Registry

    statuses = []
    content = "\n".join(f"row {index}" for index in range(301)) + "\nLAST LINE\n"
    path = repo.root / "review.txt"

    def controller(ui, **kwargs):
        with closing(Store(repo.root, tmp_path / "state")) as store:
            store.start("mock", "build")
            reg = Registry(
                repo,
                config.Settings(),
                store,
                "build",
                ui.approve,
                cancelled=ui.cancelled,
                notify=ui.notify,
            )
            reg.authorize_plan(["Create review.txt"])
            for identity in ("first", "second"):
                result = reg.dispatch(
                    {
                        "id": identity,
                        "name": "write_file",
                        "args": {"path": "review.txt", "content": content},
                    }
                )
                statuses.append(result.status)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(100, 30)) as pilot:
            await until(pilot, lambda: isinstance(app.screen, ApprovalDialog))
            assert app.screen.proposal.kind == "plan"
            await pilot.press("shift+tab", "y", "e", "s", "enter")
            for n in (0, 1):
                await until(
                    pilot,
                    lambda n=n: (
                        isinstance(app.screen, ApprovalDialog)
                        and app.screen.proposal.kind == "file"
                        and len(statuses) == n
                    ),
                )
                dialog = app.screen
                assert dialog.proposal.path == "review.txt"
                assert "LAST LINE" in dialog.build_body(app.palette).plain
                assert not path.exists()
                assert app.focused.id == "approval-reject"
                if n == 0:
                    await pilot.press("tab", "end")
                    await until(
                        pilot,
                        lambda dialog=dialog: (
                            dialog.query_one("#approval-scroll").scroll_y > 0
                        ),
                    )
                    await pilot.press("escape")
                else:
                    path.write_bytes(b"concurrent user edit")
                    await pilot.press("shift+tab", "y", "e", "s", "enter")
            await asyncio.to_thread(app.controller_thread.join, 2)
        assert len(statuses) == 2 and all(status != "ok" for status in statuses)
        assert path.read_bytes() == b"concurrent user edit"

    asyncio.run(exercise())


def test_no_approval_for_unsafe_or_incomplete_preview(monkeypatch):
    received = []

    def controller(ui, **kwargs):
        received.append(ui.approve("request\x1b]8;;unsafe\x07"))
        received.append(ui.approve("secret\n-----BEGIN PRIVATE KEY-----"))
        received.append(ui.approve('Runs with your privileges\n{"argv":["python"]}'))
        received.append(ui.approve('Plan:\n["first\\u001b[2J"]'))
        received.append(ui.approve("Plan:\n[]"))
        ui.read("ask> ", multiline=True)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test() as pilot:
            await until(
                pilot,
                lambda: app.state.reading or isinstance(app.screen, ApprovalDialog),
            )
            assert not isinstance(app.screen, ApprovalDialog)
            assert received == [False] * 5
            assert len(app.query(".tone-error")) == 5
            assert "denied" in app.query(".tone-error").first().render().plain.lower()

    asyncio.run(exercise())


def test_proposed_plan_evidence_and_safe_stream(monkeypatch):
    from textual.widgets import Markdown

    from forgeai.agent import Outcome
    from forgeai.tui.widgets import EvidenceCard

    def controller(ui, **kwargs):
        ui.begin_task()
        ui.user("Add validation", "build")
        ui.state("PLANNING")
        ui.notify("1. Inspect src/form.py\n2. Update validation")
        ui.stream(
            "```python\nprint('"
            + "x" * 100
            + "TAIL')\n```\n[not a button](https://invalid.example)\n\x1b[2J"
        )
        ui.end_stream()
        report = Outcome(state="FAILED", reason="Tests failed")
        report.affected = ("src/form.py",)
        report.acceptance = ["Reject empty forms"]
        report.revisions = ["Check validation order"]
        ui.evidence(report)
        ui.read("build> ", multiline=True)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(110, 31)) as pilot:
            await until(pilot, lambda: app.state.reading)
            opened = []
            monkeypatch.setattr(app, "open_url", opened.append)
            md = app.query_one(Markdown)
            md.post_message(Markdown.LinkClicked(md, "https://invalid.example"))
            await pilot.pause()
            assert not opened
            assert "\x1b" not in app.query_one(StreamingMessage).text_value
            text = app.query_one(EvidenceCard).render().plain
            for part in (
                "Tests failed",
                "src/form.py",
                "Reject empty forms",
                "Check validation order",
            ):
                assert part in text
            assert app.state.task_state == "FAILED"
            await pilot.resize_terminal(48, 32)
            await pilot.pause()
            fence = md.query_one("MarkdownFence")
            assert fence.max_scroll_x == 0
            assert fence.size.height >= 3

    asyncio.run(exercise())


def test_keyboard_scrollback_completion_and_themes(monkeypatch, tmp_path):
    from forgeai.tui.themes.tokens import THEMES

    monkeypatch.setenv("FORGEAI_ASCII", "1")
    monkeypatch.setenv("FORGEAI_REDUCED_MOTION", "1")

    def controller(ui, **kwargs):
        welcome(ui, tmp_path)
        for index in range(16):
            ui.info(f"line {index}")
        while True:
            ui.info(ui.read("ask> ", multiline=True))

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(120, 25)) as pilot:
            await until(pilot, lambda: app.state.reading)
            assert app.animation_level == "none"
            assert app.query_one("#welcome-hero").render().plain.isascii()
            timeline = app.main.timeline
            timeline.focus()
            await pilot.press("home")
            assert not app.state.follow
            editor = app.main.editor
            editor.set_text("/bui")
            await pilot.pause()
            assert editor.completion_visible
            await pilot.press("tab")
            assert editor.text == "/build "
            editor.set_text("test scroll")
            await pilot.press("enter")
            await until(pilot, lambda: app.state.reading)
            assert not app.state.follow and timeline.scroll_y == 0
            await pilot.press("ctrl+end")
            assert app.state.follow and timeline.scroll_y == timeline.max_scroll_y
            for key, palette in THEMES.items():
                app.apply_theme(key)
                await pilot.pause()
                assert app.main.styles.background.hex.lower() == palette.bg.lower()
            await pilot.press("f2")
            assert not app.query_one("#sidebar").display

    asyncio.run(exercise())


def test_diff_navigation_includes_long_line_tails(monkeypatch):
    diff = (
        "diff --git a/one.txt b/one.txt\n--- a/one.txt\n+++ b/one.txt\n@@ -1 +1 @@\n-old\n+"
        + "x" * 200
        + "last-cell"
        "\ndiff --git a/two.txt b/two.txt\n--- a/two.txt\n+++ b/two.txt\n@@ -1 +1 @@\n-2\n+3\n"
    )

    def controller(ui, **kwargs):
        ui.diff("ok", diff)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(160, 30)) as pilot:
            await until(pilot, lambda: isinstance(app.screen, DiffViewer))
            assert "last-cell" in app.screen.render_body(app.palette).plain
            await pilot.press("s")
            assert "last-cell" in app.screen.render_body(app.palette).plain
            await pilot.press("right")
            assert "two.txt" in app.screen.render_body(app.palette).plain
            await pilot.press("r")
            assert diff.rstrip() in app.screen.render_body(app.palette).plain
            await pilot.press("r")
            assert "two.txt" in app.screen.render_body(app.palette).plain
            await pilot.press("left")
            assert "one.txt" in app.screen.render_body(app.palette).plain

    asyncio.run(exercise())


def test_controller_error_code_and_no_sensitive_trace(monkeypatch):
    import typer

    def controller(ui, **kwargs):
        ui.error("Startup failed.", hint="Check workspace.")
        raise typer.Exit(4)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test() as pilot:
            async with asyncio.timeout(5):
                while app.return_value is None:
                    await pilot.pause(0.02)
        assert app.return_value == 4
        assert app.ui.last_error == ("Startup failed.", "Check workspace.")

    asyncio.run(exercise())


def test_research_label_and_plan_edit_are_not_permissions(monkeypatch):
    from textual.widgets import TextArea

    from forgeai.tui.dialogs import PlanDraftDialog

    decisions = []

    def controller(ui, **kwargs):
        decisions.append(ui.pick_model([ModelInfo("gpt-oss:20b", 0)], "qwen3:1.7b"))
        decisions.append(ui.edit_plan(["Inspect notes.py"]))
        ui.read("ask> ", multiline=True)

    app = app_for(monkeypatch, controller)

    async def exercise():
        async with app.run_test(size=(80, 26)) as pilot:
            await until(pilot, lambda: isinstance(app.screen, ModelSelector))
            assert "Research-only" in app.screen.build_details(app.palette).plain
            await pilot.press("enter")
            assert isinstance(app.screen, ModelSelector)
            await pilot.press("escape")
            await until(pilot, lambda: isinstance(app.screen, PlanDraftDialog))
            await pilot.press("end", "ctrl+j", "T", "e", "s", "t")
            assert app.screen.query_one(TextArea).text == "Inspect notes.py\nTest"
            await pilot.press("tab", "tab", "enter")
            await until(pilot, lambda: app.state.reading)
            assert decisions == [None, ["Inspect notes.py", "Test"]]

    asyncio.run(exercise())
