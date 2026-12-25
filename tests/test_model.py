from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from forgeai import model
from forgeai.config import Blocked, Failure, SafeStream, Settings, load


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
    for invalid in (
        'host="remote"',
        'model="abc:cloud"',
        'context="4096"',
        "retention_days=1",
    ):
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
    monkeypatch.setattr(local, "check", lambda: local.capabilities)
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


def test_split_stream_redaction():
    lines = []
    stream = SafeStream(lines.append)
    stream.write("hello\ntok")
    assert lines == ["hello\n"]
    stream.write("en=synthetic\n-----BEGIN PRIVATE ")
    stream.write("KEY-----\nmaterial")
    stream.finish()
    assert "".join(lines) == "hello\n[redacted]\n[redacted]\n[redacted]"


def test_timeout_and_incomplete_calls(monkeypatch):
    client = Mock()
    monkeypatch.setattr(model.ollama, "Client", Mock(return_value=client))
    local = model.LocalModel(Settings())
    monkeypatch.setattr(local, "check", lambda: {"completion"})
    client.chat.side_effect = TimeoutError("private payload")
    with pytest.raises(Failure, match="timed out"):
        local.chat([])
    client.chat.side_effect = None
    call = SimpleNamespace(function=SimpleNamespace(name="write_file", arguments={}))
    client.chat.return_value = [
        SimpleNamespace(
            message=SimpleNamespace(content="", tool_calls=[call]),
            done=True,
            done_reason="length",
        )
    ]
    with pytest.raises(Failure, match="Incomplete"):
        local.chat([])


def test_remote_and_invalid_metadata(monkeypatch):
    local = model.LocalModel(Settings())
    monkeypatch.setattr(local, "models", lambda: [local.settings.model])
    for info in (
        {"remote_host": "other"},
        {"capabilities": [{}]},
        {"capabilities": "completion"},
    ):
        monkeypatch.setattr(model, "metadata", lambda *args, data=info: data)
        with pytest.raises(model.Unavailable):
            local.check()


def test_guided_download_requires_space_and_exact_consent(tmp_path, monkeypatch):
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path))
    monkeypatch.setattr(model.LocalModel, "models", staticmethod(list))
    request = Mock(return_value={"status": "success"})
    monkeypatch.setattr(model, "metadata", request)
    disk = SimpleNamespace(free=0)
    monkeypatch.setattr(model.shutil, "disk_usage", lambda p: disk)
    with pytest.raises(Blocked, match="free"):
        model.download_default(lambda action: True)
    disk.free = 3 * 1024**3
    with pytest.raises(Blocked, match="declined"):
        model.download_default(lambda action: False)
    request.assert_not_called()
    model.download_default(
        lambda action: "qwen3:1.7b" in action and "Apache-2.0" in action
    )
    request.assert_called_once_with(
        "pull", {"model": "qwen3:1.7b", "stream": False}, timeout=600
    )
