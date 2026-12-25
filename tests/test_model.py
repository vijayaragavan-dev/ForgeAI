from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from forgeai import model
from forgeai.config import Blocked, Failure, Settings, load


def test_precedence(tmp_path, monkeypatch):
    from forgeai import config

    user = tmp_path / "user"
    monkeypatch.setattr(config, "USER_CONFIG", user)
    user.write_text("steps=6")
    project = tmp_path / ".forgeai.toml"
    project.write_text("steps=4")
    assert load(tmp_path).steps == 4 and load(tmp_path, steps=3).steps == 3
    project.write_text("steps=7")
    with pytest.raises(Blocked):
        load(tmp_path)
    for invalid in ('host="remote"', 'model="abc:cloud"', 'context="4096"'):
        project.write_text(invalid)
        with pytest.raises(Failure):
            load(tmp_path)


def test_offline_and_missing(monkeypatch):
    monkeypatch.setattr(model, "metadata", lambda key: {"cloud": {"disabled": False}})
    with pytest.raises(model.Unavailable, match="NO_CLOUD"):
        model.LocalModel.models()
    monkeypatch.setattr(
        model,
        "metadata",
        lambda key: {
            "cloud": {"disabled": True},
            "models": [{"name": "x:cloud", "size": 1}],
        },
    )
    with pytest.raises(model.Unavailable, match="missing"):
        model.LocalModel(Settings()).check()


def test_stream(monkeypatch):
    client = Mock()
    factory = Mock(return_value=client)
    monkeypatch.setattr(model.ollama, "Client", factory)
    local = model.LocalModel(Settings())
    local.capabilities = {"completion"}
    part = SimpleNamespace(
        message=SimpleNamespace(content="hi", tool_calls=[]),
        done=False,
        done_reason="stop",
    )
    client.chat.return_value = [part]
    with pytest.raises(Failure, match="without completion"):
        local.chat([])
    with pytest.raises(KeyboardInterrupt):
        local.chat([], cancelled=lambda: True)
    part.done = True
    assert local.chat([]).text == "hi"
    assert (
        not factory.call_args.kwargs["trust_env"]
        and not factory.call_args.kwargs["follow_redirects"]
    )
    with pytest.raises(model.Unavailable):
        local.chat([], tools=[{}])
