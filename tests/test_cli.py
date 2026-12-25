import json
from functools import partial

import pytest
from typer.testing import CliRunner

from forgeai import cli, config
from forgeai.cli import app
from forgeai.model import LocalModel, Reply, Unavailable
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
