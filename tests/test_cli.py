from typer.testing import CliRunner

from forgeai.cli import app
from forgeai.model import LocalModel, Unavailable


def test_cli(monkeypatch):
    runner = CliRunner()
    assert runner.invoke(app, ["--version"]).exit_code == 0
    assert "doctor" in runner.invoke(app, ["--help"]).stdout

    def offline(self):
        raise Unavailable()

    monkeypatch.setattr(LocalModel, "check", offline)
    assert runner.invoke(app, ["doctor", "--json"]).exit_code == 3
