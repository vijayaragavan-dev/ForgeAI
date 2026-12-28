import io
import json
import os
import re
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from prompt_toolkit.document import Document
from prompt_toolkit.history import FileHistory, InMemoryHistory
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from rich.console import Console

from forgeai import ui as ui_mod
from forgeai.agent import Outcome
from forgeai.model import ModelInfo
from forgeai.ui import (
    HELP_TEXT,
    MAX_HISTORY_BYTES,
    PromptInput,
    StatusInfo,
    TerminalUI,
    _make_completer,
    _safe_history,
    format_size,
)

ANSI = re.compile(
    r"\x1b\[[0-9;?]*[ -/]*[@-~]"
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"
    r"|\x1b[@-_]"
)
INFO = StatusInfo(
    version="0.1.0",
    workspace=r"C:\work\project",
    mode="build",
    model="qwen3:1.7b",
    runtime="ready",
    capabilities=("completion", "tools"),
    prior=True,
)
MODELS = [
    ModelInfo(
        name="qwen3:1.7b",
        size=1_359_293_444,
        quantization="Q4_K_M",
        family="qwen3",
        parameters="2.0B",
        capabilities=("completion", "tools"),
    ),
    ModelInfo(name="tiny:1", size=1024),
]


def visible(value):
    return ANSI.sub("", value).replace("\r", "")


def plain_ui(answers=(), width=None):
    out = io.StringIO()
    values = iter(answers)

    def ask(prompt):
        try:
            return next(values)
        except StopIteration:
            raise AssertionError(f"unexpected prompt: {prompt}") from None

    return (
        TerminalUI(
            plain=True,
            stdout=out,
            stdin=io.StringIO(),
            input_func=ask,
            history=False,
            width=width,
        ),
        out,
    )


def rich_ui(width=100, answers=()):
    out = io.StringIO()
    console = Console(
        file=out,
        force_terminal=True,
        width=width,
        color_system="standard",
        safe_box=True,
        highlight=False,
        markup=False,
    )
    values = iter(answers)

    def ask(prompt):
        try:
            return next(values)
        except StopIteration:
            raise AssertionError(f"unexpected prompt: {prompt}") from None

    ui = TerminalUI(
        plain=False,
        console=console,
        stdout=out,
        stdin=io.StringIO(),
        input_func=ask,
        history=False,
        force_prompt_toolkit=False,
    )
    return ui, out


def test_format_size_boundaries():
    assert format_size(0) == "0 B"
    assert format_size(999) == "999 B"
    assert format_size(1500) == "1.50 KB"
    assert format_size(1_359_293_444) == "1.36 GB"
    assert format_size(2 * 1000**4) == "2.00 TB"


def test_plain_welcome_status_and_help():
    ui, out = plain_ui()
    ui.welcome(INFO)
    ui.status(INFO)
    ui.status(
        StatusInfo(
            "0.1.0",
            r"C:\work",
            "ask",
            "demo:1",
            "unavailable",
            detail="Start Ollama",
        )
    )
    ui.help()
    text = out.getvalue()
    assert "ForgeAI 0.1.0 | experimental preview | local-only" in text
    assert "Workspace: C:\\work\\project" in text
    assert "build (approvals required) | qwen3:1.7b | ready [completion, tools]" in text
    assert "prior context loaded" in text
    assert "Active prior context: active (recent task or /resume)" in text
    assert "Runtime: unavailable - Start Ollama" in text
    assert "Capabilities: none" in text
    assert "Active prior context: none" in text
    assert "Endpoint: http://127.0.0.1:11434 (cloud disabled, local-only)" in text
    assert "Session sid" not in text
    assert "/sessions" in text and "/resume" in text and "/forget" in text
    assert "Enter sends | Ctrl+J or Esc then Enter inserts a newline" in text
    assert "\x1b" not in text


def test_rich_welcome_and_status():
    ui, out = rich_ui(110)
    ui.welcome(INFO)
    ui.status(INFO)
    text = visible(out.getvalue())
    assert "ForgeAI 0.1.0  experimental preview  local-only" in text
    assert "Local intelligence. Your control." in text
    assert "Workspace  C:\\work\\project" in text
    assert "build (approvals required)" in text
    assert "[completion, tools]" in text
    assert "prior context loaded" in text
    assert "Status" in text
    assert "active (recent task or /resume)" in text
    assert "Version 0.1.0 | Python" in text

    narrow, narrow_out = rich_ui(40)
    narrow.welcome(
        StatusInfo("0.1.0", "C:\\work", "ask", "demo:1", "unavailable", detail="Down")
    )
    narrow.status(
        StatusInfo("0.1.0", "C:\\work", "plan", "demo:1", "ready", ("completion",))
    )
    narrow_text = visible(narrow_out.getvalue())
    assert "Workspace  C:\\work" in narrow_text
    assert "unavailable - Down" in narrow_text
    assert "plan (read-only plan)" in narrow_text
    assert "Prior context" in narrow_text


def test_models_rendering_variants():
    ui, out = plain_ui()
    ui.models([], "none")
    ui.models(MODELS, "qwen3:1.7b")
    text = out.getvalue()
    assert "No local models found" in text
    assert "Installed local models (* = current):" in text
    assert "1. * qwen3:1.7b | 1.36 GB | Q4_K_M | qwen3 2.0B | completion, tools" in text
    assert "  tiny:1 | 1.02 KB | - | - | -" in text

    narrow, narrow_out = rich_ui(70)
    narrow.models(MODELS, "qwen3:1.7b")
    narrow_text = visible(narrow_out.getvalue())
    assert "Installed local models (* = current)" in narrow_text
    assert "* qwen3:1.7b" in narrow_text
    assert "   1.36 GB | Q4_K_M | qwen3 2.0B | completion, tools" in narrow_text
    assert "  tiny:1" in narrow_text

    wide, wide_out = rich_ui(120)
    wide.models(MODELS, "qwen3:1.7b")
    wide_text = visible(wide_out.getvalue())
    assert "Installed local models (* = current)" in wide_text
    assert "Family / params" in wide_text
    assert "Capabilities" in wide_text
    assert "Q4_K_M" in wide_text
    assert "1.36 GB" in wide_text

    empty, empty_out = rich_ui(120)
    empty.models([], "none")
    assert "No local models found" in visible(empty_out.getvalue())


def test_sessions_diff_and_summary_variants():
    row = {
        "id": "abc123",
        "mode": "build",
        "model": "qwen3:1.7b",
        "status": "COMPLETED",
        "updated_at": "2026-12-26T00:00:00",
    }
    blank = {
        "id": "def456",
        "mode": None,
        "model": None,
        "status": None,
        "updated_at": None,
    }
    ui, out = plain_ui()
    ui.sessions([])
    ui.sessions([row, blank])
    ui.session_summary("abc123", "answer text")
    ui.diff("ok", "")
    ui.diff("ok", "--- a\n+++ b\n@@ -1 +1 @@\n-old\n+new")
    text = out.getvalue()
    assert "No sessions in this workspace." in text
    assert "Sessions in this workspace, newest first:" in text
    assert "abc123 | build | qwen3:1.7b | COMPLETED | 2026-12-26 00:00 UTC" in text
    assert "def456 |  |  |  | " in text
    assert "Local history only." in text
    assert "never replays approved actions" in text
    assert "answer text" in text
    assert "Git (ok):" in text
    assert "+new" in text and "-old" in text

    empty, empty_out = rich_ui(120)
    empty.sessions([])
    assert "No sessions in this workspace." in visible(empty_out.getvalue())

    narrow, narrow_out = rich_ui(70)
    narrow.sessions([row, blank])
    narrow.session_summary("abc123", "summary body")
    narrow.diff("ok", "")
    narrow.diff(
        "ok",
        "diff --git a/a b/a\nindex 123..456\n--- a\n+++ b\n@@ -1 +1 @@\n-old\n+new\n context",
    )
    narrow_text = visible(narrow_out.getvalue())
    assert "Sessions in this workspace" in narrow_text
    assert (
        "abc123 | build / qwen3:1.7b | COMPLETED | 2026-12-26 00:00 UTC" in narrow_text
    )
    assert "Session abc123" in narrow_text
    assert "summary body" in narrow_text
    assert "(no output)" in narrow_text
    assert "Git (ok)" in narrow_text
    assert "+new" in narrow_text and "-old" in narrow_text

    wide, wide_out = rich_ui(130)
    wide.sessions([row])
    wide_text = visible(wide_out.getvalue())
    assert "Updated (UTC)" in wide_text
    assert "COMPLETED" in wide_text


def test_evidence_messages_headers_and_states():
    report = Outcome(state="COMPLETED", reason="done", progress=["done"])
    ui, out = plain_ui()
    ui.evidence(report)
    ui.session_header("sid", "ask", "demo:1")
    ui.info("hello")
    ui.success("ok")
    ui.error("bad")
    text = out.getvalue()
    assert "Plan 1: done (reported)" in text
    assert "COMPLETED: done" in text
    assert "Session sid | ask / demo:1" in text
    assert "hello" in text and "ok" in text and "Error: bad" in text

    for state in ("COMPLETED", "BLOCKED", "CANCELLED", "FAILED", "WAIT"):
        rich, rich_out = rich_ui(100)
        rich.session_header("sid", "ask", "demo:1")
        rich.info("info")
        rich.success("good")
        rich.error("bad")
        rich.evidence(Outcome(state=state, reason="reason"))
        rich_text = visible(rich_out.getvalue())
        assert f"{state}: reason" in rich_text
        assert "Session sid | ask / demo:1" in rich_text
        assert "Error: bad" in rich_text

    tiny, tiny_out = rich_ui(24)
    tiny.evidence(Outcome(state="FAILED", reason="reason"))
    tiny_text = visible(tiny_out.getvalue())
    assert "Result: FAILED" in tiny_text
    assert "FAILED: reason" in tiny_text


def test_stream_plain_chunks_and_sanitization():
    ui, out = plain_ui()
    ui.begin_task()
    ui.stream("hello ")
    ui.stream("world\n")
    ui.end_stream()
    assert out.getvalue() == "Assistant (unverified):\nhello world\n"
    ui.stream("tail")
    ui.end_stream()
    ui.end_stream()
    assert out.getvalue().endswith("tail\n")
    ui.stream("partial")
    ui.end_stream(cancelled=True)
    assert out.getvalue().endswith("partial\n[response interrupted]\n")
    ui.stream("")
    assert out.getvalue().endswith("[response interrupted]\n")
    ui.stream("ok\x1b[31m\n")
    ui.end_stream()
    ui.stream("password=supersecret\n")
    ui.end_stream()
    text = out.getvalue()
    assert "\x1b" not in text
    assert "supersecret" not in text
    assert "[redacted]" in text


def test_stream_rich_markdown_fallback_and_hyperlinks(monkeypatch):
    ui, out = rich_ui(100)
    ui.stream("# Heading\n\nHello **world** [docs](https://example.invalid/x)\n\n")
    ui.stream("```python\nprint(123)\n```\n")
    ui.end_stream()
    text = visible(out.getvalue())
    raw = out.getvalue()
    assert "Heading" in text
    assert "Hello world docs" in text
    assert "print(123)" in text
    assert "Assistant (unverified)" in text
    assert "\x1b]8" not in raw

    def broken(*args, **kwargs):
        raise RuntimeError("markdown failed")

    monkeypatch.setattr(ui_mod, "Markdown", broken)
    fallback, fallback_out = rich_ui(100)
    fallback.stream("raw **markdown**\n")
    fallback.end_stream(cancelled=True)
    fallback_text = visible(fallback_out.getvalue())
    assert "Assistant (unverified, partial)" in fallback_text
    assert "raw **markdown**" in fallback_text


def test_stream_rich_live_updates_and_failure_fallback(monkeypatch):
    events = []

    class FakeLive:
        def __init__(self, renderable, **kwargs):
            events.append(("init", kwargs["transient"]))
            self.renderable = renderable

        def start(self, *, refresh):
            assert refresh
            events.append(("start",))

        def update(self, renderable, *, refresh):
            assert refresh
            events.append(("update",))

        def stop(self):
            events.append(("stop",))

    clock = [10.0]

    def monotonic():
        clock[0] += 1.0
        return clock[0]

    monkeypatch.setattr(ui_mod, "Live", FakeLive)
    monkeypatch.setattr(ui_mod, "time", SimpleNamespace(monotonic=monotonic))
    ui, out = rich_ui(100)
    ui.begin_task()
    ui.state("EXECUTING")
    assert "Working locally" in ui._live.renderable.plain
    ui.stream("first ")
    ui.stream("second\n")
    ui.end_stream()
    text = visible(out.getvalue())
    assert ("init", True) in events
    assert ("start",) in events
    assert ("update",) in events
    assert ("stop",) in events
    assert "first second" in text
    assert "Assistant (unverified)" in text

    events.clear()

    class BrokenLive:
        def __init__(self, *args, **kwargs):
            pass

        def start(self, *, refresh):
            raise RuntimeError("no terminal")

        def update(self, renderable):
            raise AssertionError("must not update a failed live display")

        def stop(self):
            events.append(("broken-stop",))

    monkeypatch.setattr(ui_mod, "Live", BrokenLive)
    broken, broken_out = rich_ui(100)
    broken.begin_task()
    broken.stream("part one ")
    broken.stream("part two\n")
    broken.end_stream()
    broken_text = visible(broken_out.getvalue())
    assert ("broken-stop",) in events
    assert "part one part two" in broken_text

    # Non-terminal rich console never starts Live; final rendering still works.
    calls = []
    monkeypatch.setattr(
        ui_mod,
        "Live",
        lambda *args, **kwargs: calls.append("live"),
    )
    out2 = io.StringIO()
    console = Console(file=out2, width=90, color_system=None)
    ui2 = TerminalUI(
        plain=False,
        console=console,
        stdout=out2,
        input_func=lambda prompt: "",
        history=False,
        force_prompt_toolkit=False,
    )
    ui2.stream("plain **final**\n")
    ui2.end_stream()
    assert calls == []
    assert "plain final" in visible(out2.getvalue())

    # A narrow terminal skips Live updates but renders the final Markdown.
    monkeypatch.setattr(ui_mod, "Live", lambda *args, **kwargs: calls.append("live"))
    narrow, narrow_out = rich_ui(30)
    narrow.stream("narrow **markdown**\n")
    narrow.end_stream()
    assert calls == []
    assert "narrow markdown" in visible(narrow_out.getvalue())


def test_state_and_planning_activity():
    ui, out = plain_ui()
    ui.begin_task()
    ui.state("PLANNING")
    ui.state("PLANNING")
    ui.state("EXECUTING", "working")
    assert out.getvalue() == "Planning locally...\n"
    out.seek(0)
    out.truncate()
    ui.begin_task()
    ui.state("PLANNING")
    assert out.getvalue() == "Planning locally...\n"

    rich, rich_out = rich_ui(100)
    rich.state("PLANNING")
    assert "Planning locally..." in visible(rich_out.getvalue())


def test_tool_preview_bounds():
    lines = "\n".join(f"line {i}" for i in range(1, 61))
    preview, omitted, where = TerminalUI._tool_preview("read_file", "ok", "")
    assert (preview, omitted, where) == ([], 0, "head")
    preview, omitted, where = TerminalUI._tool_preview("read_file", "ok", lines)
    assert preview == [f"line {i}" for i in range(1, 13)]
    assert (omitted, where) == (48, "head")
    preview, omitted, where = TerminalUI._tool_preview("run_tests", "error", lines)
    assert preview == [f"line {i}" for i in range(31, 61)]
    assert (omitted, where) == (30, "tail")
    preview, omitted, where = TerminalUI._tool_preview("run_command", "ok", lines)
    assert preview == [f"line {i}" for i in range(1, 21)]
    assert (omitted, where) == (40, "head")
    preview, omitted, where = TerminalUI._tool_preview("list_files", "error", "a\nb")
    assert (preview, omitted, where) == (["a", "b"], 0, "all")


def test_notify_plan_tools_and_notices():
    ui, out = plain_ui()
    ui.notify("")
    ui.notify("   \n")
    ui.notify("1. Read code\n2. Run tests")
    ui.notify("Requested: read_file")
    ui.notify("read_file: ok\n" + "\n".join(f"line {i}" for i in range(15)))
    ui.notify("run_tests: error\n" + "\n".join(f"fail {i}" for i in range(45)))
    ui.notify("run_command: ok\n" + "\n".join(f"out {i}" for i in range(45)))
    ui.notify("search_code: denied\nsmall output")
    ui.notify("timeout tool")
    ui.notify("Controller: verify")
    text = out.getvalue()
    assert "Proposed plan" in text
    assert "1. Read code" in text and "2. Run tests" in text
    assert "Planned files: none named in the plan steps" in text
    assert "No changes have been made." in text
    assert "Pending: read_file" in text
    assert "Completed: read_file" in text
    assert "line 0" in text and "line 11" in text
    assert "line 12" not in text
    assert "... 3 more lines omitted ..." in text
    assert "Failed: run_tests" in text and "fail 44" in text and "fail 14" not in text
    assert "... 15 earlier lines omitted ..." in text
    assert "Completed: run_command" in text
    assert "out 19" in text and "out 20" not in text
    assert "... 25 more lines omitted ..." in text
    assert "Blocked: search_code" in text and "  small output" in text
    assert "timeout tool" in text
    assert "Controller: verify" in text

    rich, rich_out = rich_ui(100)
    rich.notify("1. First\n2. Second")
    rich.notify("Requested: write_file")
    rich.notify("list_files: ok\n" + "\n".join(f"item {i}" for i in range(15)))
    rich.notify("run_tests: error\n" + "\n".join(f"bad {i}" for i in range(45)))
    rich.notify("read_file: timeout\npartial")
    rich.notify("Empty model response. Retrying the plan request.")
    rich.notify("ordinary [bold]notice\x1b[31m")
    rich_text = visible(rich_out.getvalue())
    assert "Proposed plan" in rich_text and "2. Second" in rich_text
    assert "Planned files: none named in the plan steps" in rich_text
    assert "Pending: write_file" in rich_text
    assert "Completed: list_files" in rich_text and "item 11" in rich_text
    assert "... 3 more lines omitted ..." in rich_text
    assert "Failed: run_tests" in rich_text and "bad 44" in rich_text
    assert "... 15 earlier lines omitted ..." in rich_text
    assert "Failed: read_file" in rich_text and "timed out" in rich_text
    assert "Empty model response." in rich_text
    assert "ordinary [bold]notice[31m" in rich_text
    assert "\x1b" not in rich_text


def test_notify_rich_non_plan_and_non_tool():
    rich, out = rich_ui(100)
    rich.notify("1. numbered\nnot a full plan")
    rich.notify("ordinary notice")
    text = visible(out.getvalue())
    assert "1. numbered" in text and "ordinary notice" in text
    assert "Proposed plan" not in text


@pytest.mark.parametrize("answer", ["yes", "1"])
def test_approve_exact_yes_plain_and_rich(answer):
    meta = json.dumps({"file": "a.py", "before": None, "after": "sha256:abc"})
    action = (
        meta + "\ndiff --git a/a.py b/a.py\n"
        "--- /dev/null\n"
        "+++ b/a.py\n"
        "@@ -0,0 +1 @@\n"
        "+answer = 4\n"
    )
    responses = [answer, "yes"] if answer == "1" else [answer]
    ui, out = plain_ui(responses)
    assert ui.approve(action) is True
    text = out.getvalue()
    assert "--- ForgeAI approval request ---" in text
    assert "Action: Create file" in text
    assert "Path: a.py" in text
    assert "Before SHA-256: (absent)" in text
    assert "After SHA-256: sha256:abc" in text
    assert "Warning: Changes only this relative workspace file after approval." in text
    assert "Decision options:" in text
    assert "[1] Approve exact action" in text
    assert "+answer = 4" in text
    assert meta not in text

    rich, rich_out = rich_ui(120, responses)
    assert rich.approve(action) is True
    rich_text = visible(rich_out.getvalue())
    assert "Approval required" in rich_text
    assert "Create file" in rich_text and "a.py" in rich_text
    assert "Before SHA-256" in rich_text and "After SHA-256" in rich_text
    assert "Full change" in rich_text and "answer = 4" in rich_text
    assert "Warning" in rich_text
    assert "Decision options:" in rich_text
    assert meta not in rich_text


@pytest.mark.parametrize(
    "action,expected",
    [
        (
            'Plan:\n["Create ok.py", "Verify"]',
            [
                "Action: Approve plan",
                "1. Create ok.py",
                "2. Verify",
                "Planned files: ok.py",
            ],
        ),
        (
            "Undo key123\n"
            + json.dumps({"file": "a.py", "before": "oldhash", "after": "newhash"})
            + "\n--- a.py\n+++ a.py\n@@ -1 +1 @@\n-old\n+new",
            [
                "Action: Undo recorded file change",
                "Path: a.py",
                "Checkpoint: key123",
                "Full change (5 of 5 diff lines):",
                "-old",
                "+new",
            ],
        ),
        (
            "Runs with your privileges; may access outside files and network.\n"
            + json.dumps(
                {
                    "argv": ["python", "demo.py"],
                    "cwd": ".",
                    "timeout": 30,
                    "script_sha256": "abc123",
                }
            ),
            [
                "Action: Run local command",
                'Command argv: ["python", "demo.py"]',
                "Working directory: .",
                "Timeout limit: 30 seconds",
                "Script SHA-256: abc123",
            ],
        ),
        (
            "Permanently delete local history and undo snapshots for sid-1?",
            [
                "Action: Forget local session",
                "Requested action: Permanently delete local history and undo snapshots for sid-1?",
            ],
        ),
        (
            'Create C:\\work\\demo\\user.toml with:\nmodel = "demo:1"\n',
            [
                "Action: Create local configuration",
                "Path: C:\\work\\demo\\user.toml",
                'model = "demo:1"',
            ],
        ),
        (
            "Ask local Ollama to download qwen3:1.7b?",
            [
                "Action: Download model with local Ollama",
                "Requested action: Ask local Ollama to download qwen3:1.7b?",
            ],
        ),
        (
            "Unrecognized exact action payload",
            [
                "Action: Approve requested action",
                "Requested action: Unrecognized exact action payload",
            ],
        ),
    ],
)
def test_approval_cards_are_human_readable_and_exact(action, expected):
    ui, out = plain_ui(["yes"])
    assert ui.approve(action) is True
    text = out.getvalue()
    assert "--- ForgeAI approval request ---" in text
    for item in expected:
        assert item in text
    assert "Warning:" in text
    assert "[2] Reject" in text and "[3] Cancel task" in text

    rich, rich_out = rich_ui(120, ["yes"])
    assert rich.approve(action) is True
    rich_text = visible(rich_out.getvalue())
    assert "Approval required" in rich_text
    for item in expected:
        wanted = item.removeprefix("Action: ")
        if wanted.startswith("Full change ("):
            assert "Full change (" in rich_text
        else:
            assert wanted in rich_text
    assert "Warning" in rich_text
    assert "[1] Approve exact action" in rich_text


def test_verbose_approval_includes_exact_payload_and_tool_diagnostics():
    action = 'Plan:\n["One", "Two"]'
    ui, out = plain_ui(["yes"])
    ui.set_verbose(True)
    ui.verbose = True
    assert ui.approve(action) is True
    assert "Exact callback payload (verbatim):" in out.getvalue()
    assert action in out.getvalue()

    rich, rich_out = rich_ui(100, ["yes"])
    rich.verbose = True
    assert rich.approve(action) is True
    assert "Exact callback payload (verbatim):" in rich_out.getvalue()

    tool = SimpleNamespace(
        name="run_tests",
        status="ok",
        output="passed",
        exit_code=0,
        tests_passed=2,
        duration=0.25,
        path=None,
        checkpoint=None,
    )
    verbose, verbose_out = rich_ui(100)
    verbose.verbose = True
    verbose.tool_event("done", "run_tests", tool)
    text = visible(verbose_out.getvalue())
    assert "tests passed: 2" in text
    assert "duration=0.250s" in text
    assert "passed" in text


@pytest.mark.parametrize(
    "answer", ["Yes", "yes ", " yes", "no", "2", "", "y", "1 ", "random"]
)
def test_approve_requires_exact_yes(answer):
    ui, _ = plain_ui([answer])
    assert ui.approve('Plan:\n["x"]') is False


@pytest.mark.parametrize("answer", ["3", "cancel"])
def test_approve_cancel_interrupts(answer):
    ui, _ = plain_ui([answer])
    with pytest.raises(KeyboardInterrupt):
        ui.approve('Plan:\n["x"]')


def test_approve_long_diff_pages_and_decision_prompt():
    diff_lines = [
        "diff --git a/big.py b/big.py",
        "--- a/big.py",
        "+++ b/big.py",
        "@@ -1,80 +1,80 @@",
    ]
    diff_lines += [f"-old line {i}" for i in range(80)]
    diff_lines += [f"+new line {i}" for i in range(80)]
    raw_total = len(diff_lines)
    meta = json.dumps({"file": "big.py", "before": "a", "after": "b"})
    action = meta + "\n" + "\n".join(diff_lines) + "\n"
    ui, out = plain_ui(["more", "m", "yes"])
    assert ui.approve(action) is True
    text = out.getvalue()
    assert f"Full change (120 of {raw_total} diff lines):" in text
    assert f"Full change continued (lines 121-{raw_total} of {raw_total}):" in text
    assert "+new line 79" in text
    # "more" after the last page asks again instead of rejecting.
    assert text.count("Full change") == 2
    assert text.count("End of diff; decide with yes, no/2, or cancel/3.") == 1
    assert text.count("--- ForgeAI approval request ---") == 1
    assert "+new line 79" in text and text.index("+new line 0") > text.index(
        "-old line 79"
    )

    rich, rich_out = rich_ui(120, ["yes", "more", "m", "yes"])
    assert rich.approve(action) is True
    rich_text = visible(rich_out.getvalue())
    assert "type more for the next page" in rich_text
    assert "Review the remaining lines" in rich_text
    assert "Diff paused after 120 of 160 lines" in rich_text
    assert "new line 79" in rich_text
    assert rich_text.count("End of diff; decide with yes, no/2, or cancel/3.") == 1
    assert rich_text.count("Approval required") == 1


def test_diff_source_that_looks_like_headers_and_numeric_consent():
    from forgeai.changes import preview

    change = preview("a/code.py", b"-- previous\n", b"++ updated\nanswer = 42")
    view, out = rich_ui(100, ["1", ""])
    assert view.approve(change) is False
    text = visible(out.getvalue())
    assert "Modified a/code.py  +2 -1" in text
    assert "--- previous" in text and "+++ updated" in text
    assert "+answer = 42" in text and "No newline at end of file" in text
    assert text.count("Approval required") == 1


def test_edit_plan_keep_or_replace():
    ui, out = plain_ui(["", "Keep tests | Verify"])
    assert ui.edit_plan(["One", "Two"]) == ["One", "Two"]
    assert ui.edit_plan(["One", "Two"]) == ["Keep tests", "Verify"]
    text = out.getvalue()
    assert text.count("Plan draft") == 2
    assert "1. One" in text and "2. Two" in text
    assert "Planned files: none named in the plan steps" in text
    assert "Send a replacement below" in text

    rich, rich_out = rich_ui(100, [""])
    assert rich.edit_plan(["Step"]) == ["Step"]
    assert "Plan draft" in visible(rich_out.getvalue())


def test_read_uses_prompt_toolkit_or_fallback(monkeypatch, tmp_path):
    # Fallback uses input_func when stdin/stdout are not TTYs.
    seen = []

    def answer(prompt):
        seen.append(prompt)
        return "fallback"

    out = io.StringIO()
    ui = TerminalUI(
        plain=True,
        stdout=out,
        stdin=io.StringIO(),
        input_func=answer,
        history=True,
        history_path=tmp_path / "history",
    )
    assert ui.read("ask> ", multiline=True) == "fallback"
    assert ui.read("Confirm: ", multiline=False, use_history=False) == "fallback"
    assert seen == ["ask> ", "Confirm: "]
    assert ui._prompt_disabled is True
    assert ui._prompt_input is None

    created = []

    class FakePrompt:
        def __init__(self, *, plain, history_path, status_provider=None, theme="dark"):
            self.plain = plain
            self.history_path = history_path
            self.status_provider = status_provider
            self.theme = theme
            self.calls = []
            created.append(self)

        def read(self, prompt, *, multiline=False, use_history=True):
            if prompt == "boom> ":
                raise OSError("terminal gone")
            if prompt == "interrupt> ":
                raise KeyboardInterrupt
            self.calls.append((prompt, multiline, use_history))
            return "from-toolkit"

    monkeypatch.setattr(ui_mod, "PromptInput", FakePrompt)
    rich_out = io.StringIO()
    console = Console(file=rich_out, force_terminal=True, width=80)
    rich = TerminalUI(
        plain=False,
        console=console,
        stdout=rich_out,
        stdin=io.StringIO(),
        input_func=lambda prompt: "fallback-after-error",
        history=True,
        history_path=tmp_path / "rich-history",
        force_prompt_toolkit=True,
    )
    assert rich.read("build> ", multiline=True) == "from-toolkit"
    assert (
        rich.read("Plan replacement: ", multiline=False, use_history=False)
        == "from-toolkit"
    )
    assert len(created) == 1
    assert created[0].plain is False
    assert created[0].history_path == tmp_path / "rich-history"
    assert created[0].theme == "dark"
    assert created[0].status_provider is not None
    toolbar = created[0].status_provider().lower()
    assert "ask" in toolbar and "help" in toolbar
    assert created[0].calls == [
        ("build> ", True, True),
        ("Plan replacement: ", False, False),
    ]
    with pytest.raises(KeyboardInterrupt):
        rich.read("interrupt> ")
    assert rich.read("boom> ") == "fallback-after-error"
    assert rich._prompt_disabled is True
    assert rich.read("again> ") == "fallback-after-error"
    assert len(created) == 1

    def broken_prompt(**kwargs):
        raise RuntimeError("no prompt support")

    monkeypatch.setattr(ui_mod, "PromptInput", broken_prompt)
    fallback = TerminalUI(
        plain=True,
        stdout=io.StringIO(),
        input_func=lambda prompt: "plain-fallback",
        history=False,
        force_prompt_toolkit=True,
    )
    assert fallback.read("x> ", multiline=True) == "plain-fallback"
    assert fallback._prompt_disabled is True


def test_plain_detection_tty_and_width(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("TERM", raising=False)

    class TTY(io.StringIO):
        def isatty(self):
            return True

    console = Console(file=io.StringIO(), force_terminal=True)
    assert TerminalUI(console=console, stdout=TTY(), history=False).plain is False
    monkeypatch.setenv("NO_COLOR", "1")
    assert TerminalUI(console=console, stdout=TTY(), history=False).plain is True
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("TERM", "dumb")
    assert TerminalUI(console=console, stdout=TTY(), history=False).plain is True
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("TERM", raising=False)
    assert TerminalUI(plain=True, history=False).width >= 20
    assert TerminalUI(plain=True, history=False, width=77).width == 77
    assert TerminalUI(stdout=io.StringIO(), history=False).plain is True
    monkeypatch.setenv("NO_COLOR", "1")
    assert TerminalUI(stdout=io.StringIO(), history=False).plain is True
    monkeypatch.delenv("NO_COLOR")
    monkeypatch.setenv("TERM", "dumb")
    assert TerminalUI(stdout=io.StringIO(), history=False).plain is True
    monkeypatch.delenv("TERM")

    assert TerminalUI._tty(SimpleNamespace(isatty=lambda: True)) is True
    assert TerminalUI._tty(SimpleNamespace(isatty=lambda: False)) is False

    def bad_isatty():
        raise ValueError("closed")

    assert TerminalUI._tty(SimpleNamespace(isatty=bad_isatty)) is False
    assert TerminalUI._tty(object()) is False

    out = io.StringIO()
    console = Console(file=out, width=64)
    ui = TerminalUI(
        plain=False,
        console=console,
        stdout=out,
        input_func=lambda prompt: "",
        history=False,
        force_prompt_toolkit=False,
    )
    assert ui.width == 64
    assert ui._can_prompt() is False


def test_safe_history_private_sanitized_and_bounded(tmp_path, monkeypatch):
    assert isinstance(_safe_history(None), InMemoryHistory)
    path = tmp_path / "private" / "prompt_history"
    history = _safe_history(path)
    assert isinstance(history, FileHistory)
    assert path.exists()
    if os.name != "nt":
        assert path.stat().st_mode & 0o777 == 0o600
        assert path.parent.stat().st_mode & 0o777 == 0o700

    history.append_string("first line\nsecond line")
    history.append_string("password=supersecret")
    history.append_string("   \n  ")
    stored = path.read_text(encoding="utf-8")
    assert "+first line" in stored and "+second line" in stored
    assert "+[redacted]" in stored
    assert "supersecret" not in stored
    assert stored.count("\n# ") == 2
    reloaded = _safe_history(path)
    assert set(reloaded.load_history_strings()) == {
        "[redacted]",
        "first line\nsecond line",
    }
    # Existing history files are sanitized when read, even if edited externally.
    path.write_text("# old\n+token=leakedvalue\n# old\n+ordinary\n", encoding="utf-8")
    assert list(_safe_history(path).load_history_strings()) == [
        "ordinary",
        "[redacted]",
    ]

    # A directory or non-directory parent is rejected in favor of memory history.
    directory = tmp_path / "as-directory"
    directory.mkdir()
    assert isinstance(_safe_history(directory), InMemoryHistory)
    blocker = tmp_path / "blocker"
    blocker.write_text("not a directory", encoding="utf-8")
    assert isinstance(_safe_history(blocker / "history"), InMemoryHistory)

    # Linked files and parent directories are rejected.
    linked_path = tmp_path / "linked" / "history"
    real_linked = _safe_history(linked_path)
    assert isinstance(real_linked, FileHistory)
    monkeypatch.setattr(
        ui_mod, "linked", lambda target: Path(target) == linked_path.parent
    )
    assert isinstance(_safe_history(linked_path), InMemoryHistory)
    monkeypatch.setattr(ui_mod, "linked", lambda target: Path(target) == linked_path)
    assert isinstance(_safe_history(linked_path), InMemoryHistory)
    real_linked.append_string("must not write")
    assert "must not write" not in linked_path.read_text(encoding="utf-8")

    # The size cap prevents unbounded prompt history growth.
    capped = tmp_path / "capped"
    capped.write_text("x" * 20, encoding="utf-8")
    monkeypatch.setattr(ui_mod, "MAX_HISTORY_BYTES", 10)
    assert MAX_HISTORY_BYTES == 1_000_000
    assert isinstance(_safe_history(capped), InMemoryHistory)
    assert capped.read_text(encoding="utf-8") == "x" * 20

    # Entries that would cross the byte cap are not persisted.
    small = tmp_path / "small"
    monkeypatch.setattr(ui_mod, "MAX_HISTORY_BYTES", 30)
    bounded = _safe_history(small)
    assert isinstance(bounded, FileHistory)
    bounded.append_string("tiny")
    before = small.read_bytes()
    bounded.append_string("x" * 100)
    assert small.read_bytes() == before


def test_slash_completer():
    completer = _make_completer()
    assert [c.text for c in completer.get_completions(Document("/se", 3), None)] == [
        "/sessions"
    ]
    assert [c.text for c in completer.get_completions(Document("/a", 2), None)] == [
        "/about",
        "/ask",
    ]
    assert [c.text for c in completer.get_completions(Document("/t", 2), None)] == [
        "/theme",
    ]
    assert [c.text for c in completer.get_completions(Document("/v", 2), None)] == [
        "/verbose",
    ]
    assert list(completer.get_completions(Document("abc", 3), None)) == []
    assert list(completer.get_completions(Document("/help ", 6), None)) == []
    assert list(completer.get_completions(Document("/ask\nmore", 9), None)) == []


def test_prompt_input_keys_completion_and_errors(tmp_path):
    history_path = tmp_path / "prompt_history"
    with create_pipe_input() as pipe:
        prompt = PromptInput(
            plain=True,
            history_path=history_path,
            input=pipe,
            output=DummyOutput(),
        )
        pipe.send_text("first line\x0asecond line\r")
        assert prompt.read("ask> ", multiline=True) == "first line\nsecond line"
        pipe.send_text("esc\x1b\renter\r")
        assert prompt.read("ask> ", multiline=True) == "esc\nenter"
        pipe.send_text("/he\t\r")
        assert prompt.read("ask> ", multiline=True) == "/help"
        pipe.send_text("/mo\t\r")
        assert prompt.read("ask> ", multiline=True) == "/model "
        pipe.send_text("/s\t\r")
        assert prompt.read("ask> ", multiline=True) == "/s"
        pasted = "explain\n" + "a long prompt " * 90 + "\n/exit"
        pipe.send_text("\x1b[200~" + pasted + "\x1b[201~\r")
        assert prompt.read("ask> ", multiline=True) == pasted
        pipe.send_text("plain tab\ttext\r")
        assert prompt.read("ask> ", multiline=True) == "plain tab    text"
        pipe.send_text("aux answer\r")
        assert (
            prompt.read("Confirm: ", multiline=False, use_history=False) == "aux answer"
        )
        pipe.send_text("\x1b[A\r")
        assert prompt.read("Next consent: ", use_history=False) == ""
        pipe.send_text("bc\x1b[Ha\x1b[Fd\r")
        assert prompt.read("ask> ", multiline=True) == "abcd"
        pipe.send_text("\x03")
        with pytest.raises(KeyboardInterrupt):
            prompt.read("ask> ", multiline=True)
        pipe.send_text("\x04")
        with pytest.raises(EOFError):
            prompt.read("ask> ", multiline=True)
    stored = history_path.read_text(encoding="utf-8")
    assert "+first line" in stored and "+second line" in stored
    assert "aux answer" not in stored


def test_prompt_input_history_and_completion(tmp_path):
    history_path = tmp_path / "prompt_history"
    with create_pipe_input() as pipe:
        prompt = PromptInput(
            history_path=history_path,
            input=pipe,
            output=DummyOutput(),
        )
        pipe.send_text("fresh\r")
        assert prompt.read("ask> ", multiline=True) == "fresh"

    # A second session loads the persisted file and recalls entries with Up.
    with create_pipe_input() as pipe:
        prompt = PromptInput(
            history_path=history_path,
            input=pipe,
            output=DummyOutput(),
        )

        def send_history():
            time.sleep(0.2)
            pipe.send_text("\x1b[A")
            time.sleep(0.05)
            pipe.send_text("\r")

        sender = threading.Thread(target=send_history)
        sender.start()
        try:
            assert prompt.read("ask> ", multiline=True) == "fresh"
        finally:
            sender.join(timeout=5)


def test_small_terminal_renders_all_views():
    ui, out = rich_ui(20)
    info = StatusInfo(
        "0.1.0",
        r"C:\very\long\workspace\path\project",
        "build",
        "qwen3:1.7b",
        "ready",
        ("completion", "tools"),
        prior=True,
    )
    ui.begin_task()
    ui.welcome(info)
    ui.status(info)
    ui.models(MODELS, "qwen3:1.7b")
    ui.sessions(
        [
            {
                "id": "a" * 32,
                "mode": "build",
                "model": "qwen3:1.7b",
                "status": "COMPLETED",
                "updated_at": "2026-12-26T00:00:00",
            }
        ]
    )
    ui.help()
    ui.diff("ok", "--- a\n+++ b\n@@ -1 +1 @@\n-" + "x" * 60 + "\n+" + "y" * 60)
    ui.notify("run_tests: error\n" + "failure " * 20)
    ui.stream("**bold** text with " + "long " * 10 + "\n")
    ui.end_stream()
    ui.evidence(Outcome(state="COMPLETED", reason="done"))
    text = visible(out.getvalue())
    joined = " ".join(text.split())
    assert "ForgeAI 0.1.0" in joined
    assert "Workspace " in text
    assert "Installed local models (* = current)" in joined
    assert "Sessions in this workspace" in joined
    assert "Modes" in joined
    assert "Git (ok)" in joined
    assert "Failed: run_tests" in joined
    assert "bold text with" in joined
    assert "Result: COMPLETED" in joined
    assert HELP_TEXT


def test_theme_environment_resolution_and_switching(monkeypatch):
    for name in (
        "NO_COLOR",
        "TERM",
        "FORGEAI_THEME",
        "FORGEAI_REDUCED_COLOR",
        "FORGEAI_ASCII",
        "COLORFGBG",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FORGEAI_THEME", "light")
    assert ui_mod._default_theme() == "light"
    monkeypatch.setenv("FORGEAI_THEME", "dark")
    assert ui_mod._default_theme() == "dark"
    monkeypatch.delenv("FORGEAI_THEME")
    monkeypatch.setenv("COLORFGBG", "0;15")
    assert ui_mod._default_theme() == "light"
    monkeypatch.setenv("COLORFGBG", "0;0")
    assert ui_mod._default_theme() == "dark"
    monkeypatch.delenv("COLORFGBG")

    ui, _ = rich_ui(100)
    assert ui.set_theme("bogus")[0] is False
    assert "Usage: /theme dark|light|plain" in ui.set_theme("bogus")[1]
    assert ui.set_theme("light") == (
        True,
        "Theme: light (local colors; status labels stay explicit).",
    )
    assert ui.theme == "light" and ui.plain is False
    assert ui.set_theme("dark")[0] is True and ui.theme == "dark"
    assert ui.set_theme("plain")[0] is True and ui.plain is True
    # An interactive /theme plain can be reversed when colors were not forced.
    assert ui.set_theme("light")[0] is True and ui.plain is False

    class TTY(io.StringIO):
        encoding = "utf-8"

        def isatty(self):
            return True

    for variable, value in (
        ("FORGEAI_REDUCED_COLOR", "1"),
        ("FORGEAI_THEME", "plain"),
        ("NO_COLOR", "1"),
        ("TERM", "dumb"),
    ):
        for name in (
            "FORGEAI_REDUCED_COLOR",
            "FORGEAI_THEME",
            "NO_COLOR",
            "TERM",
        ):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setenv(variable, value)
        forced = TerminalUI(stdout=TTY(), history=False)
        assert forced.plain is True, variable
        ok, message = forced.set_theme("dark")
        assert ok is False and "Theme unchanged" in message, variable
        assert forced.set_theme("plain")[0] is True

    for name in ("FORGEAI_REDUCED_COLOR", "FORGEAI_THEME", "NO_COLOR", "TERM"):
        monkeypatch.delenv(name, raising=False)
    themed = TerminalUI(stdout=TTY(), history=False, theme="light")
    assert themed.plain is False and themed.theme == "light"
    assert ui_mod._env_flag("FORGEAI_ASCII") is False
    monkeypatch.setenv("FORGEAI_ASCII", "yes")
    assert ui_mod._supports_unicode(io.StringIO()) is False


def test_ascii_wordmark_and_widths_render_consistently():
    out = io.StringIO()
    console = Console(
        file=out,
        force_terminal=True,
        width=100,
        color_system="standard",
        safe_box=True,
        highlight=False,
        markup=False,
    )
    ascii_ui = TerminalUI(
        plain=False,
        console=console,
        stdout=out,
        input_func=lambda prompt: "yes",
        history=False,
        force_prompt_toolkit=False,
        ascii_only=True,
    )
    ascii_ui.welcome(INFO)
    ascii_text = visible(out.getvalue())
    assert "+===+ +===+ +===+ +===+ +===+ +===+ +===+" in ascii_text
    assert "| F | | O | | R | | G | | E | | A | | I |" in ascii_text
    assert "ForgeAI 0.1.0" in ascii_text
    assert "╭" not in ascii_text

    file_diff = (
        '{"file": "a.py", "before": null, "after": "abc"}\n'
        "diff --git a/a.py b/a.py\n"
        "--- /dev/null\n"
        "+++ b/a.py\n"
        "@@ -0,0 +1,2 @@\n"
        "+answer = 4\n"
        "+print(answer)\n"
    )
    for width in (60, 80, 100, 120):
        ui, buffer = rich_ui(width, answers=("yes",))
        ui.welcome(INFO)
        ui.status(INFO)
        ui.mode_banner("plan")
        ui._render_plan("1. Edit src/a.py\n2. Recheck src/a.py\n3. Run tests")
        ui.about(INFO)
        ui.doctor(INFO)
        ui.commands()
        ui.models(MODELS, "qwen3:1.7b")
        ui.session_summary(
            "20261226-000000-abcdef12",
            "COMPLETED; no actions replayed.",
            mode="build",
            model="qwen3:1.7b",
            status="COMPLETED",
            workspace=r"C:\work\project",
        )
        ui.diff("ok", file_diff)
        assert ui.approve(file_diff) is True
        ui.evidence(Outcome(state="COMPLETED", reason="done"))
        text = visible(buffer.getvalue())
        joined = " ".join(text.split())
        assert "ForgeAI 0.1.0" in joined
        assert "Local intelligence. Your control." in joined
        assert "Mode set to plan" in joined
        assert "Proposed plan" in joined
        assert "Planned files: src/a.py" in joined
        assert "Warning:" in joined
        assert "ForgeAI doctor" in joined and "[OK]" in joined
        assert "Commands (details with /help)" in joined
        assert "/verbose" in joined and "Source" in joined
        assert "20261226-000000-abcdef12" in joined
        assert "Read-only context preview" in joined
        assert "Added a.py" in joined and "answer = 4" in joined
        assert "Approval required" in joined
        assert "Next" in joined and "COMPLETED" in joined
        assert max(len(line) for line in text.splitlines()) <= width


def test_commands_about_doctor_and_mode_banner_plain():
    ui, out = plain_ui()
    ui.commands()
    ui.about()
    ui.about(INFO)
    for mode in ("ask", "plan", "build", "custom"):
        ui.mode_banner(mode)
    ui.doctor(
        StatusInfo(
            version="0.1.0",
            workspace=r"C:\work",
            mode="ask",
            model="tiny:1",
            runtime="ready",
            capabilities=("completion",),
        )
    )
    ui.doctor(
        StatusInfo(
            version="0.1.0",
            workspace=r"C:\work",
            mode="ask",
            model="tiny:1",
            runtime="unavailable",
            detail="Start Ollama",
        )
    )
    ui.session_summary(
        "sid-1", "", mode="build", model="demo:1", status="COMPLETED", workspace="W"
    )
    text = out.getvalue()
    assert "Commands (details with /help):" in text
    assert "/doctor" in text and "re-check Ollama" in text
    assert "ForgeAI 0.1.0 | experimental preview | local-only" in text
    assert "Source: https://github.com/vijayaragavan-dev/ForgeAI" in text
    assert "Workspace: C:\\work\\project" in text
    assert "Mode set to ask." in text and "read-only" in text
    assert "Mode set to build." in text and "Build:" in text and "approval" in text
    assert "Mode set to custom." in text
    assert "Switching modes never approves actions or weakens permissions." in text
    assert "ForgeAI doctor (interactive):" in text
    assert "[OK] Local Ollama + model - ready" in text
    assert "[WARN] Model capabilities" in text and "Build needs tools" in text
    assert "[FAIL] Local Ollama + model - unavailable - Start Ollama" in text
    assert "Next: Start local Ollama" in text
    assert "Details: build | demo:1 | COMPLETED" in text
    assert "Workspace: W" in text
    assert "Read-only context preview:" in text
    assert "  (no recorded context preview)" in text
    assert "No actions, approvals or side effects are replayed" in text
    assert "\x1b" not in text


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("ok", "Completed"),
        ("completed", "Completed"),
        ("error", "Failed"),
        ("timeout", "Failed"),
        ("denied", "Rejected"),
        ("rejected", "Rejected"),
        ("invalid", "Blocked"),
        ("blocked", "Blocked"),
        ("cancelled", "Cancelled"),
        ("running", "Running"),
        ("pending", "Pending"),
        ("something-else", "Blocked"),
    ],
)
def test_tool_status_mapping(raw, expected):
    assert TerminalUI._ui_tool_status(raw) == expected


def test_tool_events_notifications_and_hints():
    ui, out = plain_ui()
    ui.tool_event("pending", "write_file")
    ui.tool_event("running", "write_file")
    ui.tool_event("cancelled", "write_file")
    ui.tool_event("unknown", "ignored")
    ui.notify("Running: run_command")
    ui.notify("Cancelled: run_tests")
    ui.notify("Requested: read_file")
    ui.tool_event(
        "done",
        "write_file",
        SimpleNamespace(
            name="write_file",
            status="ok",
            output="Changed a.py",
            exit_code=None,
            tests_passed=0,
            duration=0,
            path="a.py",
            checkpoint="cp1",
        ),
    )
    ui.tool_event(
        "done",
        "run_command",
        SimpleNamespace(
            name="run_command",
            status="denied",
            output="Command declined.",
            exit_code=None,
            tests_passed=0,
            duration=0,
            path=None,
            checkpoint=None,
        ),
    )
    ui.tool_event(
        "done",
        "search_code",
        SimpleNamespace(
            name="search_code",
            status="denied",
            output="Protected path.",
            exit_code=None,
            tests_passed=0,
            duration=0,
            path=None,
            checkpoint=None,
        ),
    )
    ui.tool_event(
        "done",
        "run_command",
        SimpleNamespace(
            name="run_command",
            status="timeout",
            output="late",
            exit_code=None,
            tests_passed=0,
            duration=0,
            path=None,
            checkpoint=None,
        ),
    )
    text = out.getvalue()
    assert "Pending: write_file" in text
    assert "Running: write_file" in text and "Running: run_command" in text
    assert "Cancelled: write_file" in text and "Cancelled: run_tests" in text
    assert "Completed: write_file" in text and "Changed a.py" in text
    assert "Rejected: run_command" in text
    assert "Blocked: search_code" in text
    assert "Failed: run_command  (timed out)" in text

    rich, rich_out = rich_ui(100)
    rich.verbose = True
    rich.tool_event(
        "done",
        "edit_file",
        SimpleNamespace(
            name="edit_file",
            status="ok",
            output="Changed",
            exit_code=None,
            tests_passed=0,
            duration=0.125,
            path="a.py",
            checkpoint="cp2",
        ),
    )
    rich_text = visible(rich_out.getvalue())
    assert "Completed: edit_file" in rich_text
    assert "diagnostics: duration=0.125s  path=a.py  checkpoint=cp2" in rich_text
    assert "Changed" in rich_text

    assert "No partial tool calls" in ui_mod._outcome_hint(
        "FAILED", "Model output reached the 512-token generation limit"
    )
    assert "Inspect files" in ui_mod._outcome_hint("CANCELLED", "Interrupted. Inspect")
    assert "Run forgeai models" in ui_mod._outcome_hint("BLOCKED", "Model missing.")
    assert "Review /diff" in ui_mod._outcome_hint("FAILED", "Undo conflict.")
    assert "Review the evidence" in ui_mod._outcome_hint("COMPLETED", "done")
    assert "Start local Ollama" in ui_mod._actionable_hint("Ollama unavailable")
    assert "Run forgeai models" in ui_mod._actionable_hint("Model catalog failed")
    assert "Use Ask or Plan" in ui_mod._actionable_hint(
        "Selected model lacks native tools"
    )
    assert "No partial tool calls" in ui_mod._actionable_hint(
        "Model output ended before completion"
    )
    assert "Nothing was approved" in ui_mod._actionable_hint("Write declined.")
    assert "Review current files" in ui_mod._actionable_hint("Undo conflict.")
    assert "Inspect the output" in ui_mod._actionable_hint("Tests exited 1")
    assert "The limit stopped it" in ui_mod._actionable_hint("Process timed out.")
    assert "Run ForgeAI in an interactive terminal" in ui_mod._actionable_hint(
        "Build requires an interactive terminal."
    )
    assert "Close the other ForgeAI session" in ui_mod._actionable_hint(
        "Another ForgeAI process owns this workspace."
    )
    assert "shorter task" in ui_mod._actionable_hint("Task exceeds the context budget.")
    assert "Close another ForgeAI session" in ui_mod._actionable_hint(
        "Local history is locked."
    )
    assert "regular Git worktree" in ui_mod._actionable_hint("Git worktree required")
    assert "Inspect recorded effects" in ui_mod._actionable_hint("Interrupted stream")
    assert "Check workspace paths" in ui_mod._actionable_hint("Filesystem path error")
    assert "Check .forgeai.toml" in ui_mod._actionable_hint("Configuration is invalid.")
    assert "Review the message above" in ui_mod._actionable_hint("unexpected")


def test_plan_files_diff_rendering_and_proposal_edges():
    files = TerminalUI._plan_files(
        [
            "Update src/app.py and README.md; recheck src/app.py",
            "Ignore ../escape.py, ./keep.txt and /absolute.py",
            r"Edit docs\guide.md now",
        ]
    )
    assert files == ["src/app.py", "README.md", "keep.txt", "docs/guide.md"]

    rich, out = rich_ui(120)
    rich.diff(
        "ok",
        "diff --git a/new.py b/new.py\n"
        "--- /dev/null\n"
        "+++ b/new.py\n"
        "@@ -0,0 +1,2 @@\n"
        "+first\n"
        "+second\n"
        "diff --git a/bin.dat b/bin.dat\n"
        "Binary files a/bin.dat and b/bin.dat differ\n",
    )
    text = visible(out.getvalue())
    assert "Summary  2 files changed, +2 -0" in text
    assert "Added new.py  +2 -0" in text
    assert "   1 +" in text and "first" in text
    assert "Binary file changed; content not shown." in text

    long, long_out = rich_ui(100)
    lines = [
        "diff --git a/big.py b/big.py",
        "--- a/big.py",
        "+++ b/big.py",
        "@@ -1,250 +1,250 @@",
        *[f"+line {i}" for i in range(250)],
    ]
    long.diff("ok", "\n".join(lines))
    long_text = visible(long_out.getvalue())
    assert "Summary  1 file changed, +250 -0" in long_text
    assert "diff truncated after 240 of 250 lines" in long_text
    assert "250 +" in long_text

    def proposal(action):
        return TerminalUI._parse_proposal(action)

    meta = json.dumps({"file": "a.py", "before": "old", "after": "new"})
    modify = proposal(meta + "\n--- a.py\n+++ a.py\n@@ -1 +1 @@\n-old\n+new")
    assert (modify.kind, modify.title, modify.path) == (
        "file",
        "Modify file",
        "a.py",
    )
    deleted = proposal(
        json.dumps({"file": "gone.py", "before": "old", "after": None})
        + "\n--- gone.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-old"
    )
    assert (deleted.kind, deleted.title) == ("file", "Delete file")
    assert proposal(meta + "\nnot actually a diff").kind == "generic"
    assert proposal("Plan:\nnot-json").kind == "generic"
    assert proposal("Runs with your privileges\nnot-json").kind == "generic"
    sid = "20261226-101010-abcdef12"
    forget = proposal(f"Permanently delete local history and undo snapshots for {sid}?")
    assert forget.kind == "delete" and forget.identifier == sid

    rich_plan, plan_out = rich_ui(60)
    rich_plan._render_plan("1. Edit a.py\n2. Edit a.py\n3. Run tests", title="Plan X")
    plan_text = visible(plan_out.getvalue())
    assert "Plan X" in plan_text
    assert "Planned files: a.py" in plan_text

    assert ui_mod._parse_unified_diff(
        "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n\\ No newline\n+new"
    )
    assert ui_mod._parse_unified_diff("just text") == []


def test_model_picker_choices_and_errors():
    def picker(answers, *, show_list=True, infos=MODELS):
        ui, out = plain_ui(answers)
        ui._can_prompt = lambda: True
        ui._prompt_disabled = True  # use the scripted input fallback
        result = ui.pick_model(infos, "qwen3:1.7b", show_list=show_list)
        return result, out.getvalue()

    result, text = picker(["2"])
    assert result == "tiny:1"
    assert "Installed local models (* = current):" in text

    result, text = picker(["QWEN3:1.7B"], show_list=False)
    assert result == "qwen3:1.7b"
    assert "Installed local models" not in text

    result, text = picker([""])
    assert result is None

    result, text = picker(["9"])
    assert result is None
    assert "Error: Choose a number from 1 to 2." in text
    assert "Model unchanged; no download was started." in text

    result, text = picker(["missing:1"])
    assert result is None
    assert "Error: Model missing:1 is not installed" in text
    assert "never downloads automatically" in text

    ui, out = plain_ui([])
    ui._can_prompt = lambda: True
    assert ui.pick_model([], "qwen3:1.7b", show_list=False) is None
    assert out.getvalue() == ""

    # Without an interactive terminal the picker prints the list and stops.
    ui, out = plain_ui([])
    assert ui.pick_model(MODELS, "qwen3:1.7b") is None
    assert "Installed local models" in out.getvalue()


def test_prompt_input_light_theme_and_toolbar():
    with create_pipe_input() as pipe:
        light = PromptInput(
            plain=False,
            theme="light",
            input=pipe,
            output=DummyOutput(),
            status_provider=lambda: "LIGHT | ready",
        )
        assert light.plain is False and light.theme == "light"
        assert light._toolbar() == "LIGHT | ready"

        def broken():
            raise RuntimeError("status failed")

        failing = PromptInput(
            plain=False,
            theme="light",
            input=pipe,
            output=DummyOutput(),
            status_provider=broken,
        )
        assert failing._toolbar() == ""
        plain = PromptInput(plain=True, input=pipe, output=DummyOutput())
        assert plain.plain is True and plain._toolbar() == ""
        assert plain.read and light.read


def test_toolbar_provider_fallbacks_and_metrics():
    fresh, _ = plain_ui()
    assert fresh._toolbar_text().startswith("ASK | /help for commands")

    ui, _ = plain_ui()
    ui.welcome(INFO)
    assert "BUILD | qwen3:1.7b | local ready" in ui._toolbar_text()
    info = StatusInfo(
        version="0.1.0",
        workspace=r"C:\work\project",
        mode="plan",
        model="demo:1",
        runtime="ready",
        prior=True,
        session="20261226-101010-abcdef12",
        context=4096,
        theme="light",
        verbose=True,
    )
    ui.set_status_provider(lambda: info)
    toolbar = ui._toolbar_text()
    assert "PLAN | demo:1 | local ready" in toolbar
    assert "session 20261226-101010-abcdef12" in toolbar
    assert "context loaded" in toolbar
    assert "ctx budget 4096" in toolbar and "verbose" in toolbar
    for width in (40, 60, 80, 100, 120):
        short = ui_mod._render_toolbar_text(info, width)
        assert (
            short.startswith("PLAN") and short.endswith("/help") and len(short) < width
        )
    assert ui_mod._short_session("20261226-101010-abcdef12", width=40).endswith(
        "abcdef12"
    )

    ui.set_status_provider(lambda: (_ for _ in ()).throw(RuntimeError("no")))
    assert "BUILD | qwen3:1.7b" in ui._toolbar_text()
    ui.set_status_provider(lambda: None)
    assert "BUILD | qwen3:1.7b" in ui._toolbar_text()

    report = SimpleNamespace(
        elapsed=65.2,
        usage=[
            {"eval_count": 10, "prompt_eval_count": 20, "eval_duration": 2_000_000_000},
            {"eval_count": 0, "prompt_eval_count": "bad", "eval_duration": None},
            "bad",
        ],
        results=[SimpleNamespace(status="ok"), SimpleNamespace(status="error")],
        retries=1,
        state="COMPLETED",
        reason="done",
        evidence=lambda: "COMPLETED: done",
    )
    metrics = ui_mod.format_metrics(report)
    assert "elapsed 1m 05s" in metrics
    assert "10 generated tokens, 20 prompt" in metrics
    assert "5.0 tok/s" in metrics and "2 tool calls" in metrics
    assert "1 tool issue" in metrics and "1 retry" in metrics
    assert ui_mod.format_metrics(SimpleNamespace()) == ""
    assert (
        ui_mod.format_metrics(SimpleNamespace(elapsed=0.0, usage=[])) == "elapsed 0.0s"
    )
    partial = SimpleNamespace(
        usage=[{"eval_count": 12}, {"eval_count": 8, "eval_duration": 100}]
    )
    assert "20 generated tokens" in ui_mod.format_metrics(partial)
    assert "tok/s" not in ui_mod.format_metrics(partial)
    assert ui_mod._format_elapsed(-1) == "0.0s"
    assert ui_mod._format_elapsed(2.25) == "2.2s"

    ui.begin_task()
    assert ui.last_metrics == ""
    assert ui.cancelled() is False
    ui.cancel()
    assert ui.cancelled() is True
    ui.begin_task()
    assert ui.cancelled() is False
    assert ui.set_verbose(True) is True
    ui.evidence(report)
    assert ui.last_metrics == metrics


def test_session_summary_parser_handles_recorded_event_shapes():
    lines = TerminalUI._format_session_summary(
        "COMPLETED; no actions replayed.\n"
        'task: {"text": "Build thing"}\n'
        'answer: {"text": "Done"}\n'
        'plan: ["One", "Two"]\n'
        'result: {"name": "run_tests", "status": "ok"}\n'
        "checkpoint abc a.py applied\n"
        'step: {"step": 1, "status": "done"}\n'
        "task: not-json\n"
        "step: []\n"
        "plain line"
    )
    assert "Task: Build thing" in lines
    assert "Answer: Done" in lines
    assert "Plan: 1. One; 2. Two" in lines
    assert "Result: run_tests ok" in lines
    assert "Checkpoint: abc a.py (applied)" in lines
    assert "Step 1: done" in lines
    assert "task: not-json" in lines and "plain line" in lines
