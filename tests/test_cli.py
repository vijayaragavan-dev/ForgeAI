import json
import sqlite3
from contextlib import closing
from functools import partial
from pathlib import Path

import pytest
from typer.testing import CliRunner

from forgeai import cli, config
from forgeai.cli import app
from forgeai.model import LocalModel, ModelInfo, Reply, Unavailable
from forgeai.storage import Store


def test_cli(monkeypatch):
    runner = CliRunner()
    assert runner.invoke(app, ["--version"]).exit_code == 0
    assert "doctor" in runner.invoke(app, ["--help"]).stdout

    def offline(self):
        raise Unavailable()

    monkeypatch.setattr(LocalModel, "check", offline)
    assert runner.invoke(app, ["doctor", "--json"]).exit_code == 3


@pytest.fixture
def ui(repo, tmp_path, monkeypatch):
    monkeypatch.chdir(repo.root)
    monkeypatch.setattr(cli, "Store", partial(Store, folder=tmp_path / "history"))
    monkeypatch.setattr(LocalModel, "check", lambda _: {"tools"})
    monkeypatch.setattr(
        LocalModel,
        "catalog",
        staticmethod(
            lambda: [
                ModelInfo(
                    name="test:1",
                    size=1_359_293_444,
                    quantization="Q4_K_M",
                    family="qwen3",
                    parameters="2.0B",
                    capabilities=("completion", "tools"),
                )
            ]
        ),
    )
    monkeypatch.setattr(LocalModel, "chat", lambda *a, **k: Reply("hello"))
    return CliRunner()


def test_noninteractive(ui):
    for args in (["run", "test", "--mode", "build"], ["undo", "fake"]):
        result = ui.invoke(app, args)
        assert getattr(result.exception, "code", None) == 4
    result = ui.invoke(app, ["run", "explain"])
    assert result.exit_code == 0 and "COMPLETED" in result.stdout
    ident = result.stdout.split()[1]
    assert ident in ui.invoke(app, ["sessions"]).stdout
    assert "explain" in ui.invoke(app, ["resume", ident]).stdout
    assert ui.invoke(app, ["forget", ident]).exception.code == 4


def test_interactive(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    monkeypatch.setattr(LocalModel, "models", staticmethod(lambda: ["test:1"]))
    result = ui.invoke(
        app,
        ["--no-color"],
        input="/help\n/status\n/model\n/model test:1\n/plan\n/ask hello\n/clear\n/exit\n",
    )
    assert (
        result.exit_code == 0
        and "COMPLETED" in result.stdout
        and "test:1" in result.stdout
    )
    assert "\x1b" not in result.stdout


def test_interrupt(ui, monkeypatch):
    def stop(*args, **kwargs):
        raise KeyboardInterrupt()

    monkeypatch.setattr(LocalModel, "chat", stop)
    report = ui.invoke(app, ["run", "test"])
    assert report.exit_code == 130 and "CANCELLED" in report.stdout


def test_setup_and_private_diagnostics(ui, monkeypatch, tmp_path):
    monkeypatch.setattr(LocalModel, "models", staticmethod(lambda: ["demo:local"]))
    result = ui.invoke(app, ["setup", "--model", "demo:local"])
    assert result.exit_code == 0 and "demo:local" in result.stdout
    assert not config.USER_CONFIG.exists()
    for flag in ("--download", "--save"):
        assert ui.invoke(app, ["setup", flag]).exception.code == 4
    report = ui.invoke(app, ["doctor", "--json"])
    assert (
        json.loads(report.stdout)["local_only"] is True
        and str(tmp_path) not in report.stdout
    )
    monkeypatch.setattr(cli, "terminal", lambda: True)
    args = ["setup", "--model", "demo:local", "--save"]
    assert ui.invoke(app, args, input="no\n").exception.code == 4
    assert not config.USER_CONFIG.exists()
    assert ui.invoke(app, args, input="yes\n").exit_code == 0
    assert config.load(tmp_path).model == "demo:local"
    config.USER_CONFIG.write_text('model = "old:1"\ncontext = 8192\n', encoding="utf8")
    assert ui.invoke(app, args, input="no\n").exception.code == 4
    assert "schema_version" not in config.USER_CONFIG.read_text("utf8")
    saved = ui.invoke(app, args, input="yes\n")
    assert saved.exit_code == 0 and "Updated the user configuration" in saved.stdout
    assert config.load(None).model == "demo:local"
    assert config.load(None).context == 8192
    assert "schema_version = 1" in config.USER_CONFIG.read_text("utf8")


def test_setup_service_down(ui, monkeypatch):
    def unavailable():
        raise Unavailable()

    monkeypatch.setattr(LocalModel, "models", staticmethod(unavailable))
    result = ui.invoke(app, ["setup"])
    assert result.exception.code == 3 and "https://ollama.com/download" in result.stderr


def test_models_details_cli(ui, monkeypatch):
    plain = ui.invoke(app, ["models"])
    assert plain.exit_code == 0 and plain.stdout.strip() == "test:1"
    detailed = ui.invoke(app, ["models", "--details"])
    assert detailed.exit_code == 0
    assert (
        "test:1 | 1.36 GB | Q4_K_M | qwen3 2.0B | completion, tools" in detailed.stdout
    )
    monkeypatch.setattr(LocalModel, "catalog", staticmethod(list))
    empty = ui.invoke(app, ["models", "--details"])
    assert empty.exit_code == 0 and "No local models found." in empty.stdout


def test_noninteractive_help_and_plan_mode(ui, repo, monkeypatch):
    help_result = ui.invoke(app, [])
    assert help_result.exit_code == 0
    assert "doctor" in help_result.stdout and "ask>" not in help_result.stdout

    def chat(
        messages, tools=(), emit=lambda text: None, cancelled=lambda: False, schema=None
    ):
        assert schema is not None
        return Reply('{"steps":["Inspect files","Report findings"]}')

    monkeypatch.setattr(LocalModel, "chat", staticmethod(chat))
    result = ui.invoke(app, ["run", "think", "--mode", "plan"])
    assert result.exit_code == 0
    assert "1. Inspect files" in result.stdout and "2. Report findings" in result.stdout
    assert "Proposed plan only. No changes." in result.stdout
    assert "COMPLETED" in result.stdout
    assert "ForgeAI approval request" not in result.stdout
    assert not list(repo.root.iterdir())


def test_interactive_commands_sessions_and_errors(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    prior = ui.invoke(app, ["run", "explain"])
    assert prior.exit_code == 0
    ident = prior.stdout.split()[1]
    lines = [
        "/status",
        "/model",
        "/model test:1",
        "/model bad:name:extra",
        "/sessions",
        "/resume",
        "/resume deadbeef",
        f"/resume {ident}",
        "/status",
        f"/resume {ident} follow up",
        "/diff",
        "/undo abc",
        "/unknown",
        "/clear",
        "/status",
        f"/forget {ident}",
        "no",
        f"/forget {ident}",
        "yes",
        "/forget",
        "/build",
        "/undo abc",
        "/quit",
    ]
    result = ui.invoke(app, ["--no-color"], input="\n".join(lines) + "\n")
    assert result.exit_code == 0
    out = result.stdout
    assert "Mode: ask (read-only)" in out
    assert "Model: test:1" in out
    assert "Unknown or invalid option" in out
    assert "Sessions in this workspace, newest first:" in out
    assert "Usage: /resume SESSION_ID [task]" in out
    assert "Error: Session not found in this workspace." in out
    assert f"Loaded read-only context from session {ident}" in out
    assert "next task runs in ask mode." in out
    assert "Active prior context: active (recent task or /resume)" in out
    assert "Active prior context: none" in out
    assert "Error: A regular Git worktree root is required." in out
    assert "Undo is available in Build mode with /undo CHECKPOINT_ID." in out
    assert "Unknown or unavailable command; use /help." in out
    assert f"Permanently delete local history and undo snapshots for {ident}?" in out
    assert "Error: Deletion declined." in out
    assert f"Forgot session {ident}." in out
    assert "Usage: /forget SESSION_ID" in out
    assert "Mode set to build." in out
    assert "Error: No applied checkpoint in this workspace." in out
    assert "ask> " in out and "build> " in out
    after = ui.invoke(app, ["sessions"])
    assert ident not in after.stdout


def test_interactive_build_approvals_and_undo(ui, repo, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    (repo.root / "test_ok.py").write_text(
        "import unittest\n"
        "import ok\n"
        "class T(unittest.TestCase):\n"
        "    def test_answer(self):\n"
        "        self.assertEqual(ok.answer, 4)\n",
        encoding="utf-8",
    )

    def chat(
        messages, tools=(), emit=lambda text: None, cancelled=lambda: False, schema=None
    ):
        if schema is not None:
            return Reply('{"steps":["Create ok.py","Verify"]}')
        return Reply(
            calls=[
                {
                    "id": "call-write",
                    "name": "write_file",
                    "args": {"path": "ok.py", "content": "answer = 4\n"},
                }
            ]
        )

    monkeypatch.setattr(LocalModel, "chat", staticmethod(chat))
    result = ui.invoke(
        app,
        ["--no-color"],
        input="/build Create ok.py with answer 4.\n\n" + "yes\n" * 3 + "/exit\n",
    )
    assert result.exit_code == 0
    out = result.stdout
    assert out.count("--- ForgeAI approval request ---") == 3
    assert "Action: Approve plan" in out
    assert "Steps (exact approved order):" in out
    assert "  1. Create ok.py" in out and "  2. Verify" in out
    assert "Planned files: ok.py" in out
    assert '["Create ok.py", "Verify"]' not in out
    assert "+answer = 4" in out
    assert "Observed passing tests: 1" in out
    assert "tests passed: 1" in out and "exit 0" in out
    assert "COMPLETED" in out
    assert (repo.root / "ok.py").read_text(encoding="utf-8") == "answer = 4\n"

    with closing(Store(repo.root, folder=tmp_path / "history")) as store:
        row = store.db.execute(
            "SELECT id FROM checkpoints WHERE relative_path='ok.py' "
            "AND status='applied'"
        ).fetchone()
    assert row is not None
    checkpoint = row["id"]

    other = tmp_path / "other"
    other.mkdir()
    attempt = ui.invoke(
        app,
        ["--no-color"],
        input=(f"/workspace {other}\n/build\n/undo {checkpoint}\nyes\n/exit\n"),
    )
    assert "Restored ok.py" not in attempt.stdout
    assert (repo.root / "ok.py").is_file()
    monkeypatch.chdir(other)
    undo = ui.invoke(
        app,
        ["--no-color"],
        input=f"/workspace {repo.root}\n/build\n/undo {checkpoint}\nyes\n/exit\n",
    )
    assert undo.exit_code == 0
    assert "Mode set to build." in undo.stdout
    assert "Restored ok.py" in undo.stdout
    assert not (repo.root / "ok.py").exists()


def test_interactive_build_decline(ui, repo, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)

    def chat(
        messages, tools=(), emit=lambda text: None, cancelled=lambda: False, schema=None
    ):
        if schema is not None:
            return Reply('{"steps":["Create ok.py"]}')
        return Reply(
            calls=[
                {
                    "id": "call-write",
                    "name": "write_file",
                    "args": {"path": "ok.py", "content": "answer = 4\n"},
                }
            ]
        )

    monkeypatch.setattr(LocalModel, "chat", staticmethod(chat))
    result = ui.invoke(
        app,
        ["--no-color"],
        input="/build Create ok.py with answer 4.\n\nyes\nno\n/exit\n",
    )
    assert result.exit_code == 0
    assert result.stdout.count("--- ForgeAI approval request ---") == 2
    assert "Write declined." in result.stdout
    assert "BLOCKED" in result.stdout
    assert not (repo.root / "ok.py").exists()


def test_interactive_model_selection_chat_only_and_catalog_error(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    monkeypatch.setattr(LocalModel, "check", lambda self: {"completion"})
    result = ui.invoke(app, ["--no-color"], input="/model test:1\n/status\n/exit\n")
    assert result.exit_code == 0
    assert "Chat-only: Build needs tools." in result.stdout
    assert "Capabilities: completion" in result.stdout

    def down():
        raise Unavailable("Model catalog unavailable.")

    monkeypatch.setattr(LocalModel, "catalog", staticmethod(down))
    result = ui.invoke(app, ["--no-color"], input="/model\n/exit\n")
    assert result.exit_code == 0
    assert "Error: Model catalog unavailable." in result.stdout


def test_interactive_cancellation_and_eof(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    import builtins

    original_input = builtins.input
    events = iter([KeyboardInterrupt(), EOFError()])

    def fake_input(prompt=""):
        item = next(events)
        if isinstance(item, BaseException):
            raise item
        return item

    monkeypatch.setattr("builtins.input", fake_input)
    result = ui.invoke(app, ["--no-color"], input="")
    assert result.exit_code == 0 and "Cancelled." in result.stdout
    monkeypatch.setattr("builtins.input", original_input)

    monkeypatch.setattr(
        LocalModel,
        "chat",
        lambda *args, **kwargs: (_ for _ in ()).throw(KeyboardInterrupt()),
    )
    result = ui.invoke(app, ["--no-color"], input="/ask hello\n/exit\n")
    assert result.exit_code == 0
    assert "CANCELLED" in result.stdout
    assert "Interrupted. Inspect recorded effects before resuming." in result.stdout


def test_interactive_oserror_and_history_error(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)

    def broken_git(*args, **kwargs):
        raise OSError("disk")

    monkeypatch.setattr(cli, "git", broken_git)
    result = ui.invoke(app, ["--no-color"], input="/diff\n/exit\n")
    assert result.exit_code == 0
    assert (
        "Error: Check workspace permissions, paths and local runtime." in result.stdout
    )

    class BrokenStore:
        def __init__(self, *args, **kwargs):
            raise sqlite3.OperationalError("locked")

    monkeypatch.setattr(cli, "Store", BrokenStore)
    result = ui.invoke(app, ["--no-color"], input="/sessions\n/exit\n")
    assert result.exit_code == 0
    assert (
        "Error: Local history is locked or invalid. Check local state." in result.stdout
    )


def test_interactive_new_commands_plain(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    lines = [
        "/commands",
        "/about",
        "/doctor",
        "/verbose",
        "/status",
        "/verbose off",
        "/verbose maybe",
        "/theme",
        "/theme light",
        "/theme bogus",
        "/exit",
    ]
    result = ui.invoke(app, ["--no-color"], input="\n".join(lines) + "\n")
    assert result.exit_code == 0
    out = result.stdout
    assert "Commands (details with /help):" in out
    assert "/doctor" in out and "re-check Ollama" in out
    assert "ForgeAI 0.2.0 | experimental preview | local-only" in out
    assert "Source: https://github.com/vijayaragavan-dev/ForgeAI" in out
    assert "ForgeAI doctor (interactive):" in out
    assert "[OK] Local Ollama + model - ready" in out
    assert "[OK] Model capabilities - tools" in out
    assert "Verbose diagnostics on." in out
    assert "Display: plain | verbose: on" in out
    assert "Verbose diagnostics off." in out
    assert "Usage: /verbose [on|off]" in out
    assert "Theme: plain. Usage: /theme dark|light|plain." in out
    assert "Error: Theme unchanged: plain mode is active" in out
    assert "Error: Usage: /theme dark|light|plain (current: plain)." in out
    assert "\x1b" not in out


def test_interactive_model_picker_selects_and_keeps_on_cancel(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    from forgeai import ui as ui_mod

    choices = iter(["test:1", None])
    calls = []

    def picker(self, infos, current, **kwargs):
        calls.append(([model.name for model in infos], current, kwargs))
        return next(choices)

    monkeypatch.setattr(ui_mod.TerminalUI, "pick_model", picker)
    result = ui.invoke(
        app,
        ["--no-color"],
        input="/model\n/status\n/model\n/status\n/exit\n",
    )
    assert result.exit_code == 0
    assert calls[0][0] == ["test:1"] and calls[0][1] == config.DEFAULT_MODEL
    assert calls[1][1] == "test:1"
    out = result.stdout
    assert "Session model: test:1 (tools)." in out
    assert "Model: test:1" in out
    assert out.count("Model: test:1") == 2
    assert "Model: qwen3:1.7b" not in out


def test_interactive_startup_errors_and_unavailable_runtime(ui, repo, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    (repo.root / ".forgeai.toml").write_text("bogus = 1\n", encoding="utf-8")
    result = ui.invoke(app, ["--no-color"], input="")
    assert result.exit_code == 2
    assert "Error: Unknown or invalid option: check configuration keys" in result.stdout
    assert "Next: Check .forgeai.toml" in result.stdout
    assert "ask>" not in result.stdout

    (repo.root / ".forgeai.toml").unlink()

    def blocked(path):
        raise config.Blocked("Choose an ordinary workspace directory.")

    with monkeypatch.context() as isolated:
        isolated.setattr(cli, "Workspace", blocked)
        result = ui.invoke(app, ["--no-color"], input="")
    assert result.exit_code == 0
    assert "Choose a workspace" in result.stdout
    assert "Choose an ordinary workspace directory." in result.stdout
    assert "1. Continue without a project" in result.stdout
    assert "Open current directory" not in result.stdout
    assert "ask>" not in result.stdout

    monkeypatch.setattr(
        LocalModel,
        "check",
        lambda self: (_ for _ in ()).throw(Unavailable("Start Ollama")),
    )
    result = ui.invoke(app, ["--no-color"], input="/status\n/exit\n")
    assert result.exit_code == 0
    assert "[Failed] Start Ollama" in result.stdout
    assert "Local Ollama is not ready" in result.stdout
    assert "1. Start local Ollama" in result.stdout
    assert "2. Retry check" in result.stdout
    assert "3. Diagnostics" in result.stdout
    assert "4. Exit" in result.stdout
    assert "ask>" not in result.stdout


def test_perform_wires_ui_cancellation(ui, repo, monkeypatch):
    import io

    from forgeai.ui import TerminalUI

    out = io.StringIO()
    term = TerminalUI(plain=True, stdout=out, stdin=io.StringIO(), history=False)
    seen = {}

    def chat(
        messages, tools=(), emit=lambda text: None, cancelled=lambda: False, schema=None
    ):
        seen["before"] = cancelled()
        term.cancel()
        seen["after"] = cancelled()
        return Reply("late answer")

    monkeypatch.setattr(LocalModel, "chat", staticmethod(chat))
    _, report = cli.perform("explain", None, repo.root, "ask", ui=term, keep=True)
    assert seen == {"before": False, "after": True}
    assert report.state == "CANCELLED" and report.code == 130
    assert term.cancelled() is True
    text = out.getvalue()
    assert "CANCELLED: Interrupted. Inspect recorded effects before resuming." in text
    assert "No automatic retry was attempted." not in text
    assert "Inspect files and recorded effects before resuming" in text


def test_interactive_task_signal_cancellation_and_reset(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    handlers = []
    signal_calls = []

    def fake_getsignal(signum):
        return "previous-handler"

    def fake_signal(signum, handler):
        signal_calls.append(handler)
        if callable(handler):
            handlers.append(handler)

    monkeypatch.setattr(cli.signal, "getsignal", fake_getsignal)
    monkeypatch.setattr(cli.signal, "signal", fake_signal)
    calls = []

    def chat(
        messages, tools=(), emit=lambda text: None, cancelled=lambda: False, schema=None
    ):
        calls.append(cancelled())
        if len(calls) == 1:
            handler = handlers[-1]
            with pytest.raises(KeyboardInterrupt):
                handler(cli.signal.SIGINT, None)
            assert cancelled() is True
            raise KeyboardInterrupt
        assert cancelled() is False
        emit("second reply")
        return Reply("second reply")

    monkeypatch.setattr(LocalModel, "chat", staticmethod(chat))
    result = ui.invoke(app, ["--no-color"], input="/ask first\n/ask second\n/exit\n")
    assert result.exit_code == 0
    assert calls == [False, False]
    assert len(handlers) == 2
    assert signal_calls[-1] == "previous-handler"
    assert "CANCELLED" in result.stdout and "COMPLETED" in result.stdout
    assert "second reply" in result.stdout


def test_toolbar_reuses_metadata_and_clear_drops_active_id(ui, monkeypatch):
    from forgeai.ui import TerminalUI

    checks = []

    def check(self):
        checks.append(self.settings.model)
        return {"completion", "tools"}

    commands = iter(
        ["/about", "/plan", "/ask hello", "/status", "/clear", "/status", "/exit"]
    )

    def read(self, *args, **kwargs):
        before = len(checks)
        assert self._toolbar_text() == self._toolbar_text()
        assert len(checks) == before
        return next(commands)

    monkeypatch.setattr(cli, "terminal", lambda: True)
    monkeypatch.setattr(LocalModel, "check", check)
    monkeypatch.setattr(TerminalUI, "read", read)
    result = ui.invoke(app, ["--no-color"])
    assert result.exit_code == 0
    assert len(checks) == 4  # welcome, task, two explicit refreshes
    before, after = result.stdout.split("Active context cleared.")
    assert "Session:" in before and "Last task: elapsed" in before
    assert "Session:" not in after and "Active prior context: none" in after


def test_global_no_color_is_scoped_to_invocation(ui, monkeypatch):
    from forgeai import ui as presentation

    calls = []
    real = presentation.TerminalUI

    def record(*, plain=None):
        calls.append(plain)
        return real(plain=plain)

    monkeypatch.setattr(presentation, "TerminalUI", record)
    for options in (["--no-color"], []):
        assert ui.invoke(app, [*options, "run", "explain"]).exit_code == 0
    assert calls == [True, None]


def test_perform_without_project_answers_without_repo_or_tools(ui, repo, monkeypatch):
    import io

    from forgeai.ui import TerminalUI

    (repo.root / "private_sentinel.py").write_text("VALUE = 'workspace-only'\n")
    out = io.StringIO()
    term = TerminalUI(plain=True, stdout=out, stdin=io.StringIO(), history=False)
    seen = {}

    def chat(
        messages, tools=(), emit=lambda text: None, cancelled=lambda: False, schema=None
    ):
        seen["tools"] = tools
        seen["messages"] = messages
        emit("A local model runs on your own computer.")
        return Reply("A local model runs on your own computer.")

    monkeypatch.setattr(LocalModel, "chat", staticmethod(chat))
    _, report = cli.perform(
        "What is a local model?", None, None, "ask", ui=term, keep=True
    )
    assert report.code == 0 and report.state == "COMPLETED"
    assert seen["tools"] == []
    assert "workspace-only" not in json.dumps(seen["messages"])
    text = out.getvalue()
    assert "No project: file and command tools were disabled." in text
    assert "General chat only. Use /workspace" in text

    for mode in ("plan", "build"):
        with pytest.raises(config.Blocked, match="require a project workspace"):
            cli.perform("Explain", None, None, mode, ui=term)


def test_interactive_workspace_switch_no_project_and_guards(ui, tmp_path, monkeypatch):
    from forgeai import setup_state

    monkeypatch.setattr(cli, "terminal", lambda: True)
    result = ui.invoke(
        app,
        ["--no-color"],
        input=(
            "/workspace none\n/plan\n/build\n/diff\n/undo abc\n"
            "/sessions\n/resume abc\n/forget abc\n/status\n/exit\n"
        ),
    )
    assert result.exit_code == 0
    out = result.stdout
    assert "Continuing without a project (general chat)." in out
    assert out.count("requires a project workspace") == 2
    assert "No project workspace. Use /workspace to open or create one." in out
    assert "No project (general chat)" in out
    assert "ask> " in out
    assert all(
        "No project" not in value for value in setup_state.load_recent_workspaces()
    )


def test_interactive_workspace_switch_path_unicode_and_recent(
    ui, tmp_path, monkeypatch
):
    from forgeai import setup_state

    monkeypatch.setattr(cli, "terminal", lambda: True)
    other = tmp_path / "projet caf\u00e9 \u65e5\u672c"
    other.mkdir()
    result = ui.invoke(
        app,
        ["--no-color"],
        input=f"/workspace {other}\n/status\n/workspace\n0\n/exit\n",
    )
    assert result.exit_code == 0
    out = result.stdout
    assert f"Workspace set to {other.resolve()}" in out
    assert "Context, plans and approvals were cleared; mode reset to ask." in out
    assert f"Workspace: {other.resolve()}" in out
    assert "Workspace unchanged." in out
    assert setup_state.load_recent_workspaces()[0] == str(other.resolve())


def test_interactive_workspace_option_path_no_project_and_invalid(
    ui, tmp_path, monkeypatch
):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    other = tmp_path / "explicit project"
    other.mkdir()
    result = ui.invoke(
        app, ["--no-color", "--workspace", str(other)], input="/status\n/exit\n"
    )
    assert result.exit_code == 0
    assert f"Workspace: {other.resolve()}" in result.stdout
    assert "Choose a workspace" not in result.stdout

    result = ui.invoke(
        app, ["--no-color", "--workspace", "none"], input="/status\n/exit\n"
    )
    assert result.exit_code == 0
    assert "No project (general chat)" in result.stdout
    assert "ask> " in result.stdout
    assert "Choose a workspace" not in result.stdout

    missing = tmp_path / "missing-workspace"
    result = ui.invoke(app, ["--no-color", "--workspace", str(missing)], input="")
    assert result.exit_code == 4
    assert "Workspace directory not found." in result.stdout
    assert "ask> " not in result.stdout

    home = Path.home()
    result = ui.invoke(app, ["--no-color", "--workspace", str(home)], input="")
    assert result.exit_code == 4
    assert "user home directory is not a project workspace" in result.stdout.lower()
    assert "ask> " not in result.stdout


def test_interactive_general_chat_through_prompt(ui, monkeypatch):
    monkeypatch.setattr(cli, "terminal", lambda: True)
    seen = []

    def chat(
        messages, tools=(), emit=lambda text: None, cancelled=lambda: False, schema=None
    ):
        seen.append((messages, tools))
        emit("Use a small function with a clear name.")
        return Reply("Use a small function with a clear name.")

    monkeypatch.setattr(LocalModel, "chat", staticmethod(chat))
    result = ui.invoke(
        app,
        ["--no-color", "--workspace", "none"],
        input="/ask How should I name a helper?\nGive an example\n/clear\nNext task\n/exit\n",
    )
    assert result.exit_code == 0
    assert len(seen) == 3 and all(not tools for _, tools in seen)
    assert "How should I name a helper?" in str(seen[1][0])
    assert "How should I name a helper?" not in str(seen[2][0])
    assert "No project: file and command tools were disabled." in result.stdout
    assert "Use a small function with a clear name." in result.stdout
    assert "ask> " in result.stdout
