import io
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
    assert "ForgeAI 0.1.0 | experimental | local-only" in text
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
    assert "ForgeAI 0.1.0  experimental local-only" in text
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
    assert "* qwen3:1.7b | 1.36 GB | Q4_K_M | qwen3 2.0B | completion, tools" in text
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
    assert "abc123 | build | qwen3:1.7b | COMPLETED | 2026-12-26T00:00:00" in text
    assert "def456 |  |  |  | " in text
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
        "abc123 | build / qwen3:1.7b | COMPLETED | 2026-12-26T00:00:00" in narrow_text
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

        def start(self):
            events.append(("start",))

        def update(self, renderable):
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

        def start(self):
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
    assert "1. Read code" in text and "2. Run tests" in text
    assert "Requested: read_file" in text
    assert "read_file: ok" in text and "line 0" in text and "line 11" in text
    assert "line 12" not in text
    assert "... 3 more lines omitted ..." in text
    assert "run_tests: error" in text and "fail 44" in text and "fail 14" not in text
    assert "... 15 earlier lines omitted ..." in text
    assert "run_command: ok" in text and "out 19" in text and "out 20" not in text
    assert "... 25 more lines omitted ..." in text
    assert "search_code: denied" in text and "  small output" in text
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
    assert "Requested: write_file" in rich_text
    assert "list_files: ok" in rich_text and "item 11" in rich_text
    assert "... 3 more lines omitted ..." in rich_text
    assert "run_tests: error" in rich_text and "bad 44" in rich_text
    assert "... 15 earlier lines omitted ..." in rich_text
    assert "read_file: timeout" in rich_text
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


@pytest.mark.parametrize("answer", ["yes"])
def test_approve_exact_yes_plain_and_rich(answer):
    action = (
        '{"file":"a.py","before":null,"after":"abc"}\n'
        "diff --git a/a.py b/a.py\n"
        "--- a.py\n"
        "+++ a.py\n"
        "@@ -0,0 +1 @@\n"
        "+answer = 4\n"
        "Plan:\n"
        '["One", "Two"]\n'
        '{"argv": ["python", "-m", "pytest"], "cwd": ".", "timeout": 60}'
    )
    ui, out = plain_ui([answer])
    assert ui.approve(action) is True
    text = out.getvalue()
    assert "--- ForgeAI approval request ---" in text
    assert action in text

    rich, rich_out = rich_ui(120, [answer])
    assert rich.approve(action) is True
    rich_text = visible(rich_out.getvalue())
    assert "Approval required" in rich_text
    assert action in rich_text


@pytest.mark.parametrize("answer", ["Yes", "yes ", " yes", "no", "", "y"])
def test_approve_requires_exact_yes(answer):
    ui, _ = plain_ui([answer])
    assert ui.approve('Plan:\n["x"]') is False


def test_edit_plan_keep_or_replace():
    ui, out = plain_ui(["", "Keep tests | Verify"])
    assert ui.edit_plan(["One", "Two"]) == ["One", "Two"]
    assert ui.edit_plan(["One", "Two"]) == ["Keep tests", "Verify"]
    text = out.getvalue()
    assert "Plan draft" not in text
    assert "1. One" in text and "2. Two" in text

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
        def __init__(self, *, plain, history_path):
            self.plain = plain
            self.history_path = history_path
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
        "/ask"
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
        pipe.send_text("plain tab\ttext\r")
        assert prompt.read("ask> ", multiline=True) == "plain tab    text"
        pipe.send_text("aux answer\r")
        assert (
            prompt.read("Confirm: ", multiline=False, use_history=False) == "aux answer"
        )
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
    assert "run_tests: error" in joined
    assert "bold text with" in joined
    assert "Result: COMPLETED" in joined
    assert HELP_TEXT
