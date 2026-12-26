import json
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
    monkeypatch.setattr("ollama.Client", factory)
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
    monkeypatch.setattr("ollama.Client", Mock(return_value=client))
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
    with pytest.raises(model.Incomplete, match="512-token generation limit"):
        local.chat([])
    client.chat.return_value = [
        SimpleNamespace(
            message=SimpleNamespace(content="", tool_calls=[]),
            done=True,
            done_reason="error",
        )
    ]
    with pytest.raises(Failure, match="ended before completion"):
        local.chat([])


def test_excessive_tool_calls_rejected(monkeypatch):
    client = Mock()
    monkeypatch.setattr("ollama.Client", Mock(return_value=client))
    local = model.LocalModel(Settings())
    monkeypatch.setattr(local, "check", lambda: {"completion"})
    call = SimpleNamespace(function=SimpleNamespace(name="read_file", arguments={}))
    client.chat.return_value = [
        SimpleNamespace(
            message=SimpleNamespace(content="", tool_calls=[call]),
            done=False,
            done_reason=None,
        )
        for _ in range(5)
    ]
    with pytest.raises(Failure, match="Request one compact action at a time"):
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


def test_catalog_filters_and_bounds_metadata(monkeypatch):
    def metadata(route, body=None, *, timeout=5):
        assert body is None
        if route == "status":
            return {"cloud": {"disabled": True}}
        assert route == "tags"
        return {
            "models": [
                {
                    "name": "good:1",
                    "size": 1000,
                    "modified_at": "m" * 100,
                    "digest": "d" * 100,
                    "capabilities": ["completion", "tools", "extra"] + ["c" * 60] * 20,
                    "details": {
                        "quantization_level": "Q" * 130,
                        "family": "qwen3",
                        "parameter_size": "2B",
                    },
                },
                {"name": "good:1", "size": 2000},
                {"name": "remote:1", "size": 10, "remote_model": "x"},
                {"name": "remotehost:1", "size": 10, "remote_host": "y"},
                {"name": "cloud:cloud", "size": 10},
                {"name": "bad-size", "size": True},
                {"name": "zero", "size": 0},
                {"name": 123, "size": 10},
                {
                    "name": "badcaps:1",
                    "size": 10,
                    "capabilities": "tools",
                    "details": "bad",
                },
                {"name": "baditems:1", "size": 10, "capabilities": ["completion", {}]},
                "not a dict",
            ]
        }

    monkeypatch.setattr(model, "metadata", metadata)
    catalog = model.LocalModel.catalog()
    assert [item.name for item in catalog] == ["good:1", "badcaps:1", "baditems:1"]
    good, badcaps, baditems = catalog
    assert good.size == 1000
    assert good.quantization == "Q" * 120
    assert good.family == "qwen3" and good.parameters == "2B"
    assert good.modified == "m" * 80 and good.digest == "d" * 80
    assert len(good.capabilities) == 16
    assert all(len(cap) <= 40 for cap in good.capabilities)
    assert badcaps.quantization == "" and badcaps.family == ""
    assert badcaps.parameters == "" and badcaps.modified == ""
    assert badcaps.digest == "" and badcaps.capabilities == ()
    assert baditems.capabilities == ()
    assert model.LocalModel.models() == ["good:1", "badcaps:1", "baditems:1"]


def test_catalog_rejects_cloud_and_bad_lists_and_limits_count(monkeypatch):
    monkeypatch.setattr(model, "metadata", lambda route: {"cloud": {"disabled": False}})
    with pytest.raises(model.Unavailable, match="NO_CLOUD"):
        model.LocalModel.catalog()

    values = {"cloud": {"disabled": True}}
    monkeypatch.setattr(model, "metadata", lambda route: values)
    for tags in ({}, {"models": "nope"}, {"models": None}):
        values.clear()
        values.update({"cloud": {"disabled": True}, **tags})
        with pytest.raises(model.Unavailable, match="Invalid"):
            model.LocalModel.catalog()

    values.clear()
    values.update(
        {
            "cloud": {"disabled": True},
            "models": [{"name": f"m{i}:1", "size": 1} for i in range(501)],
        }
    )
    catalog = model.LocalModel.catalog()
    assert len(catalog) == 500
    assert catalog[0].name == "m0:1" and catalog[-1].name == "m499:1"


def test_guided_download_requires_space_and_exact_consent(tmp_path, monkeypatch):
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path))
    installed = []
    monkeypatch.setattr(
        model.LocalModel, "models", staticmethod(lambda: list(installed))
    )
    pull = Mock(side_effect=lambda *a, **k: installed.append(model.DEFAULT_MODEL))
    metadata = Mock()
    monkeypatch.setattr(model, "pull_model", pull)
    monkeypatch.setattr(model, "metadata", metadata)
    disk = SimpleNamespace(free=0)
    monkeypatch.setattr(model.shutil, "disk_usage", lambda p: disk)
    with pytest.raises(Blocked, match="free"):
        model.download_default(lambda action: True)
    disk.free = 3 * 1024**3
    with pytest.raises(Blocked, match="declined"):
        model.download_default(lambda action: False)
    pull.assert_not_called()
    metadata.assert_not_called()
    model.download_default(
        lambda action: "qwen3:1.7b" in action and "Apache-2.0" in action
    )
    pull.assert_called_once()
    assert pull.call_args.args == ("qwen3:1.7b",)
    metadata.assert_not_called()
    # An already installed model is reused without consent or downloading.
    pull.reset_mock()
    model.download_default(lambda action: False)
    pull.assert_not_called()


class FakePullResponse:
    def __init__(self, lines=(), status=200, read_error=None):
        self.status = status
        self.lines = list(lines)
        self.read_error = read_error
        self.limits = []

    def readline(self, limit=-1):
        self.limits.append(limit)
        if self.read_error:
            raise self.read_error
        return self.lines.pop(0) if self.lines else b""


class FakePullConnection:
    def __init__(self, response=None, connect_error=None):
        self.response = response
        self.connect_error = connect_error
        self.requests = []
        self.closed = False

    def request(self, method, path, body, headers):
        self.requests.append((method, path, body, headers))

    def getresponse(self):
        if self.connect_error:
            raise self.connect_error
        return self.response

    def close(self):
        self.closed = True


def test_pull_model_streams_progress_and_bounds_updates(monkeypatch):
    lines = [
        json.dumps(
            {
                "status": "pulling manifest",
                "digest": "sha256:abc",
            }
        ).encode()
        + b"\n",
        json.dumps(
            {
                "status": "pulling layer",
                "total": 1_000,
                "completed": 500,
                "ignored": "secret",
            }
        ).encode()
        + b"\n",
        json.dumps({"status": "pulling layer", "total": -1, "completed": True}).encode()
        + b"\n",
        json.dumps({"status": "success"}).encode() + b"\n",
    ]
    response = FakePullResponse(lines)
    connection = FakePullConnection(response)
    monkeypatch.setattr(model, "HTTPConnection", lambda *a, **k: connection)
    updates = []
    model.pull_model("demo:1", progress=updates.append, timeout=30)
    assert connection.closed
    assert connection.requests[0][0:2] == ("POST", "/api/pull")
    assert json.loads(connection.requests[0][2]) == {
        "model": "demo:1",
        "stream": True,
    }
    assert response.limits == [65537] * 5
    assert updates == [
        {"status": "pulling manifest", "digest": "sha256:abc"},
        {"status": "pulling layer", "total": 1000, "completed": 500},
        {"status": "pulling layer"},
        {"status": "success"},
    ]


def test_pull_model_failures_cancel_and_timeout(monkeypatch):
    def run(
        response=None,
        *,
        progress=lambda update: None,
        cancelled=lambda: False,
        timeout=30,
        error=None,
    ):
        connection = FakePullConnection(response, error)
        monkeypatch.setattr(model, "HTTPConnection", lambda *a, **k: connection)
        try:
            model.pull_model(
                "demo:1", progress=progress, cancelled=cancelled, timeout=timeout
            )
        finally:
            assert connection.closed

    connection = FakePullConnection(FakePullResponse(status=500))
    monkeypatch.setattr(model, "HTTPConnection", lambda *a, **k: connection)
    with pytest.raises(model.Unavailable, match="HTTP 500"):
        model.pull_model("demo:1")
    assert connection.closed

    for line, message in (
        (b"not-json\n", "Invalid Ollama pull response"),
        (b"[]\n", "Invalid Ollama pull response"),
        (json.dumps({"error": "no space"}).encode(), "rejected"),
        (b"x" * 65537, "Invalid Ollama pull response"),
    ):
        with pytest.raises(model.Unavailable, match=message):
            run(FakePullResponse([line]))

    with pytest.raises(model.Unavailable, match="Download incomplete"):
        run(FakePullResponse([json.dumps({"status": "pulling"}).encode()]))

    with pytest.raises(KeyboardInterrupt):
        run(FakePullResponse([b"{}\n"]), cancelled=lambda: True)

    with pytest.raises(model.Unavailable, match="timed out"):
        run(FakePullResponse([b"{}\n"]), timeout=-1)

    with pytest.raises(model.Unavailable, match="interrupted"):
        run(FakePullResponse(read_error=OSError("closed")))

    with pytest.raises(model.Unavailable, match="interrupted"):
        run(error=model.HTTPException("bad response"))


def test_download_model_rejects_unsafe_location_and_verifies_install(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(model.LocalModel, "models", staticmethod(list))
    monkeypatch.setattr(
        model.shutil, "disk_usage", lambda p: SimpleNamespace(free=10**10)
    )
    monkeypatch.setenv("OLLAMA_MODELS", "relative")
    with pytest.raises(Blocked, match="model directory"):
        model.download_model("custom:1", lambda action: True)

    location = tmp_path / "weights"
    location.mkdir()
    monkeypatch.setenv("OLLAMA_MODELS", str(location))
    prompts = []
    monkeypatch.setattr(
        model, "pull_model", lambda name, **kwargs: prompts.append((name, kwargs))
    )
    with pytest.raises(model.Unavailable, match="Download incomplete"):
        model.download_model("custom:1", lambda action: True)
    assert prompts[0][0] == "custom:1"
    prompts.clear()
    monkeypatch.setattr(model.LocalModel, "models", staticmethod(lambda: ["custom:1"]))
    model.download_model("custom:1", lambda action: False)
    assert prompts == []
