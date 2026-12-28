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
from forgeai.tools import BUILD, READ, schemas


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


def test_native_tool_contract_survives_locked_sdk_serialization():
    wire = {}
    for tool in schemas(READ | BUILD):
        data = ollama.Tool.model_validate(tool).model_dump(exclude_none=True)
        func = data["function"]
        assert func["description"] and func["parameters"]["type"] == "object"
        wire[func["name"]] = func["parameters"]
    assert wire["read_file"]["required"] == ["path"]
    assert {
        name: value["type"] for name, value in wire["read_file"]["properties"].items()
    } == {"path": "string", "start": "integer", "count": "integer"}
    assert wire["write_file"]["required"] == ["path", "content"]
    assert wire["edit_file"]["required"] == ["path", "old", "new"]
    assert wire["edit_file"]["properties"]["expected"]["type"] == "string"
    assert wire["run_command"]["properties"]["timeout"]["type"] == "integer"
    assert wire["run_command"]["properties"]["argv"]["items"]["type"] == "string"
    assert wire["run_command"]["required"] == ["argv"]
    assert not wire["run_tests"].get("required")


@pytest.mark.parametrize(
    "tag,controls,think",
    [
        ("gpt-oss:20b", ["low", "medium", "high"], "low"),
        ("qwen3:1.7b", [False, True], False),
    ],
)
def test_sequential_native_reads_with_correction_and_private_reasoning(
    server, reg, store, tag, controls, think
):
    info, client = server
    info["thinking"] = {"values": controls}
    assert Settings().model == "qwen3:1.7b"
    reg.mode = "ask"
    reg.settings = Settings(model=tag, retries=1)
    (reg.repo.root / "east.md").write_text("EAST=3")
    (reg.repo.root / "west.txt").write_text("WEST=7")
    private = 'trace-sentinel {"name":"run_command","args":{"argv":["bad"]}}'

    def read(**args):
        return [
            chunk(thinking=private, done=False),
            chunk(calls=[{"function": {"name": "read_file", "arguments": args}}]),
        ]

    client.chat.side_effect = [
        read(path="east.md"),
        read(path="west.txt", count="5"),
        read(path="west.txt"),
        [chunk("10", thinking=private)],
    ]
    output = []
    agent = Agent(LocalModel(reg.settings), reg, emit=output.append)
    result = agent.run("Use read_file on east.md then west.txt. Give the sum.")
    assert result.code == 0 and result.text == "".join(output) == "10"
    assert result.retries == 1 and len(reg.seen) == 2
    assert [r.name for r in result.results] == ["read_file"] * 2
    requests = [item.kwargs for item in client.chat.call_args_list]
    assert all(item["think"] == think and item["model"] == tag for item in requests)
    assert "'count' must be an integer" in requests[2]["messages"][1]["content"]
    assert requests[2]["messages"][2:] == requests[1]["messages"][2:]
    history = requests[-1]["messages"][2:]
    assert [m["role"] for m in history] == ["assistant", "tool"] * 2
    for i, filename, evidence in [(0, "east.md", "EAST=3"), (2, "west.txt", "WEST=7")]:
        native = history[i]["tool_calls"][0]
        assert native["function"]["arguments"] == {"path": filename}
        assert native["id"] == history[i + 1]["tool_call_id"]
        assert history[i + 1]["tool_name"] == "read_file"
        assert evidence in history[i + 1]["content"]
    assert all(u["reasoning_chars"] == len(private) for u in result.usage)
    assert "trace-sentinel" not in repr((result, requests, list(store.db.iterdump())))


def test_incomplete_write_even_with_valid_arguments_never_reaches_approval(server, reg):
    _, client = server
    reg.plan = []
    reg.settings = Settings(retries=0)
    reg.approve = Mock(return_value=True)
    call = {
        "function": {
            "name": "write_file",
            "arguments": {"path": "x.py", "content": "n=1"},
        }
    }
    client.chat.side_effect = [
        [chunk('{"steps":["Create x.py","Check n is 1"]}')],
        [chunk(calls=[call], done=False), chunk(reason="length")],
    ]
    result = Agent(LocalModel(reg.settings), reg).run("Create x.py")
    assert result.code == 1 and not result.results and not reg.seen
    assert reg.approve.call_count == 1 and reg.approve.call_args.args[0].startswith(
        "Plan:"
    )
    assert not list(reg.repo.root.iterdir())
