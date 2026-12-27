"""Exercise the streaming adapter with SDK response objects, without a server."""

import json
from unittest.mock import Mock

import ollama
import pytest
from typer.testing import CliRunner

from forgeai import config, model
from forgeai.agent import Agent
from forgeai.cli import app
from forgeai.config import Blocked, Failure, Settings
from forgeai.context import build
from forgeai.model import LocalModel, Unavailable


def chunk(content="", *, thinking=None, calls=None, done=True, reason="stop"):
    return ollama.ChatResponse(
        message=ollama.Message(
            role="assistant", content=content, thinking=thinking, tool_calls=calls
        ),
        done=done,
        done_reason=reason if done else None,
    )


@pytest.fixture
def server(monkeypatch):
    client = Mock()
    client.chat.return_value = [chunk("ok")]
    monkeypatch.setattr(ollama, "Client", Mock(return_value=client))
    info = {"capabilities": ["completion", "tools", "thinking"]}

    def metadata(route, body=None):
        if route == "status":
            return {"cloud": {"disabled": True}}
        if route == "tags":
            return {
                "models": [
                    {"name": name, "size": 1}
                    for name in ("custom:1", "gpt-oss:20b", config.DEFAULT_MODEL)
                ]
            }
        assert route == "show" and set(body) == {"model"}
        return info

    monkeypatch.setattr(model, "metadata", metadata)
    return info, client


@pytest.mark.parametrize(
    "tag,controls,effort,expected",
    [
        ("custom:1", ["low", "medium", "high"], "auto", "low"),
        ("custom:1", ["medium", "high"], "medium", "medium"),
        ("gpt-oss:20b", ["low", "medium", "high"], "high", "high"),
        ("gpt-oss:20b", [False, True], "auto", False),  # metadata beats the tag
        (config.DEFAULT_MODEL, [True, False], "auto", False),
        (config.DEFAULT_MODEL, [True, False], "on", True),
        ("custom:1", [False], "off", None),
        ("custom:1", [True], "auto", None),
    ],
)
def test_detected_controls(server, tag, controls, effort, expected):
    info, client = server
    info["thinking"] = {"values": controls}
    local = LocalModel(
        Settings(model=tag, reasoning_effort=effort, generation_limit=1024)
    )
    assert local.chat([]).text == "ok"
    kwargs = client.chat.call_args.kwargs
    assert kwargs["think"] == expected
    assert kwargs["options"]["num_predict"] == 1024
    assert kwargs["model"] == tag and kwargs["stream"]
    assert ollama.Client.call_args.kwargs["host"] == "http://127.0.0.1:11434"


def test_legacy_controls_and_metadata_refresh(server):
    info, client = server
    local = LocalModel(Settings())
    local.chat([])
    assert client.chat.call_args.kwargs["think"] is False
    info["model_info"] = {"general.architecture": "gptoss"}
    local.chat([])
    assert client.chat.call_args.kwargs["think"] == "low"
    info["capabilities"] = ["completion"]
    local.chat([])
    assert client.chat.call_args.kwargs["think"] is None
    info["remote_host"] = "remote"
    with pytest.raises(Unavailable):
        local.chat([])
    assert client.chat.call_count == 3


@pytest.mark.parametrize(
    "controls", [[True, False], [False], ["low"], [], [1], "high", [{}]]
)
def test_unsupported_effort_or_bad_controls_never_generate(server, controls):
    info, client = server
    info["thinking"] = {"values": controls}
    with pytest.raises(Unavailable):
        LocalModel(Settings(reasoning_effort="high")).chat([])
    client.chat.assert_not_called()


def test_doctor_reports_resolved_effort_without_inference(
    server, monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    info, client = server
    info["thinking"] = {"values": ["low", "medium", "high"], "default": "medium"}
    result = CliRunner().invoke(
        app,
        ["doctor", "--json", "--model", "gpt-oss:20b", "--reasoning-effort", "high"],
    )
    data = json.loads(result.stdout)
    assert result.exit_code == 0 and data["think"] == "high"
    assert data["thinking_values"] == ["low", "medium", "high"]
    client.chat.assert_not_called()


def test_user_effort_bounded_generation_and_project_ceilings(tmp_path):
    config.USER_CONFIG.write_text('reasoning_effort="low"\ngeneration_limit=1024\n')
    cfg = config.load(tmp_path, reasoning_effort="high")
    assert cfg.reasoning_effort == "high" and cfg.input_budget == 4096 - 1024 - 128
    assert config.load().reasoning_effort == "low"
    assert build("a" * 5900, Settings())
    with pytest.raises(Failure, match="exceed context"):
        build("a" * 5900, cfg)
    for setting in ('reasoning_effort="high"', "generation_limit=2048"):
        (tmp_path / ".forgeai.toml").write_text(setting)
        with pytest.raises(Blocked):
            config.load(tmp_path)
    for values in (
        {"reasoning_effort": "unbounded"},
        {"generation_limit": True},
        {"generation_limit": 4096, "context": 4096},
    ):
        with pytest.raises(Failure):
            config.load(**values)


def test_thinking_is_not_output_history_or_authority(server, reg, store):
    info, client = server
    info["thinking"] = {"values": ["low", "medium", "high"]}
    marker = 'private-trace {"name":"write_file","args":{"path":"bad.py"}}'
    reg.mode = "ask"
    reg.settings = Settings(model="gpt-oss:20b", reasoning_effort="medium")
    client.chat.side_effect = [
        [
            chunk(thinking=marker, done=False),
            chunk(calls=[{"function": {"name": "list_files", "arguments": {}}}]),
        ],
        [chunk(thinking=marker, done=False), chunk("Answer.")],
    ]
    output = []
    agent = Agent(LocalModel(reg.settings), reg, emit=output.append)
    report = agent.run("List visible files.")
    assert report.code == 0 and report.text == "".join(output) == "Answer."
    assert [r.name for r in report.results] == ["list_files"]
    assert all(u["reasoning_chars"] == len(marker) for u in report.usage)
    assert "private-trace" not in repr((report, agent.turns, client.chat.call_args))
    assert "private-trace" not in "\n".join(store.db.iterdump())
    assert not (reg.repo.root / "bad.py").exists()


def test_incomplete_native_call_dropped_even_after_reasoning(server, reg):
    _, client = server
    reg.mode = "ask"
    reg.settings = Settings(generation_limit=1024)
    client.chat.side_effect = [
        [
            chunk(
                thinking="internal",
                calls=[
                    {"function": {"name": "read_file", "arguments": {"path": "never"}}}
                ],
                reason="length",
            )
        ],
        [chunk("Recovered")],
    ]
    report = Agent(LocalModel(reg.settings), reg).run("Explain")
    assert report.text == "Recovered" and report.retries == 1
    assert not report.results and not reg.seen
    client.chat.side_effect = None
    client.chat.return_value = [chunk(thinking="x" * 65537)]
    with pytest.raises(Failure, match="Excessive reasoning"):
        LocalModel(Settings()).chat([])


def test_unsolicited_calls_and_split_protocol_do_not_dispatch(server, reg):
    _, client = server
    call = {"function": {"name": "list_files", "arguments": {}}}
    client.chat.return_value = [chunk("Hello", calls=[call])]
    with pytest.raises(Failure, match="tool-free"):
        LocalModel(Settings()).chat([])
    reg.mode = "ask"
    output = []
    client.chat.return_value = [
        chunk("<|chan", done=False),
        chunk("nel|>analysis<|message|>private\n", calls=[call]),
    ]
    result = Agent(LocalModel(reg.settings), reg, emit=output.append).run("explain")
    assert result.code == 1 and not output and not reg.seen and not result.text
