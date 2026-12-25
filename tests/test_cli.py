import json
import sqlite3
from contextlib import closing
from functools import partial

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
    assert ui.invoke(app, args, input="yes\n").exception.code == 4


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
    assert 'Plan:\n["Create ok.py", "Verify"]' in out
    assert "+answer = 4" in out
    assert "Observed passing tests: 1" in out
    assert "COMPLETED" in out
    assert (repo.root / "ok.py").read_text(encoding="utf-8") == "answer = 4\n"

    with closing(Store(repo.root, folder=tmp_path / "history")) as store:
        row = store.db.execute(
            "SELECT id FROM checkpoints WHERE relative_path='ok.py' "
            "AND status='applied'"
        ).fetchone()
    assert row is not None
    checkpoint = row["id"]

    undo = ui.invoke(
        app,
        ["--no-color"],
        input=f"/build\n/undo {checkpoint}\nyes\n/exit\n",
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
