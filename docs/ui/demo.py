"""Offline screenshot fixtures. No inference, shell commands or storage writes."""

import argparse
from functools import partial

from forgeai.agent import Outcome
from forgeai.changes import preview
from forgeai.model import ModelInfo
from forgeai.tools import Result
from forgeai.tui.app import CyberForgeApp
from forgeai.tui.dialogs import CommandPalette
from forgeai.ui import StatusInfo

SCENES = (
    "welcome",
    "conversation",
    "ask",
    "plan",
    "build",
    "diff",
    "approval",
    "models",
    "palette",
    "sessions",
    "narrow",
    "cyan",
)
PROJECT = "ember-notes"
MODEL = "qwen3:1.7b"
BEFORE = b'''"""Search the local notebook."""


def matches(title: str, query: str) -> bool:
    """Return whether the title matches the search."""
    return query in title
'''
AFTER = BEFORE.replace(
    b"    return query in title",
    b"    needle = query.strip().casefold()\n"
    b"    return bool(needle) and needle in title.casefold()",
)
CHANGE = preview("notes/search.py", BEFORE, AFTER)
PATCH = (
    "diff --git a/notes/search.py b/notes/search.py\n"
    + CHANGE.partition("\n")[2]
    + (
        "diff --git a/tests/test_search.py b/tests/test_search.py\n"
        "--- a/tests/test_search.py\n+++ b/tests/test_search.py\n@@ -1,2 +1,7 @@\n"
        " from notes.search import matches\n \n+\n+def test_casefold():\n"
        '+    assert matches("Campfire", "FIRE")\n'
        '+    assert matches("Straße", "strasse")\n'
        '+    assert not matches("Campfire", "  ")\n'
    )
)
STEPS = [
    "Read notes/search.py and the existing tests in tests/test_search.py.",
    "Trim the query and compare both strings with str.casefold().",
    "Cover mixed case, Unicode and whitespace-only queries.",
    "Run the search tests and check that blank queries return no matches.",
]


def fixture(scene, ui, *, workspace=None, app_version=None):
    """Deliver synthetic public events to the same adapter as the shared CLI."""
    if scene == "cyan":
        ui.set_theme("cyan")
    mode = {"plan": "plan", "build": "build", "approval": "build", "diff": "build"}.get(
        scene, "ask"
    )
    ui.set_workspace(PROJECT)
    ui.welcome(
        StatusInfo(
            app_version,
            PROJECT,
            mode,
            MODEL,
            "ready",
            ("tools", "thinking"),
            context=8192,
        )
    )
    if scene == "models":
        ui.pick_model(
            [
                ModelInfo(
                    MODEL,
                    1360000000,
                    "Q4_K_M",
                    "qwen3",
                    "1.7B",
                    capabilities=("tools", "thinking"),
                ),
                ModelInfo(
                    "qwen3:4b",
                    2500000000,
                    "Q4_K_M",
                    "qwen3",
                    "4B",
                    capabilities=("tools", "thinking"),
                ),
                ModelInfo(
                    "granite-code:3b",
                    2000000000,
                    "Q4_0",
                    "granite",
                    "3B",
                    capabilities=("completion",),
                ),
            ],
            MODEL,
        )
    elif scene == "sessions":
        ui.sessions(
            [
                {
                    "id": f"demo-{26 - i:03}",
                    "mode": mode_name,
                    "status": status,
                    "model": MODEL,
                    "updated_at": f"2026-12-{26 - i}T14:20:00+00:00",
                }
                for i, (mode_name, status) in enumerate(
                    [
                        ("build", "COMPLETED"),
                        ("ask", "COMPLETED"),
                        ("plan", "COMPLETED"),
                        ("build", "CANCELLED"),
                        ("ask", "COMPLETED"),
                    ]
                )
            ],
            PROJECT,
        )
    elif scene == "palette":
        ui._dialog(CommandPalette)
    elif scene == "diff":
        ui.diff("ok", PATCH)
    elif scene == "approval":
        ui.state("AWAITING_APPROVAL")
        ui.approve(CHANGE)
    elif scene not in ("welcome", "cyan"):
        ui.session_header("demo-026", mode, MODEL)
        ui.begin_task()
        if mode == "ask":
            ui.user("Why does searching for FIRE miss a note titled Campfire?", mode)
            ui.state("EXECUTING")
            ui.notify("Pending: read_file")
            ui.tool_event(
                "done",
                "read_file",
                Result(
                    "1",
                    "read_file",
                    "ok",
                    "return query in title",
                    path="notes/search.py",
                ),
            )
            ui.stream(
                "The search in `notes/search.py` compares the original text. "
                "Python treats **FIRE** and **fire** as different strings.\n\n"
                "```python\n>>> 'FIRE' in 'Campfire'\nFalse\n"
                ">>> 'FIRE'.casefold() in 'Campfire'.casefold()\nTrue\n```\n"
            )
            ui.end_stream()
            ui.evidence(
                Outcome(
                    state="COMPLETED",
                    reason="Answer returned. No tests run.",
                    elapsed=1.42,
                )
            )
            if scene == "conversation":
                ui.begin_task()
                ui.user("Why casefold instead of lower?", mode)
                ui.state("EXECUTING")
                ui.stream(
                    "`casefold()` handles more Unicode equivalents. For example, "
                    "`'Straße'.casefold()` and `'STRASSE'.casefold()` both produce `strasse`. "
                    "Keep the original title for display.\n"
                )
                ui.end_stream()
                ui.evidence(
                    Outcome(state="COMPLETED", reason="Answer returned.", elapsed=0.82)
                )
        else:
            ui.user(
                "Make notebook search case-insensitive and ignore blank queries.", mode
            )
            ui.state("PLANNING")
            ui.notify("\n".join(f"{i}. {step}" for i, step in enumerate(STEPS, 1)))
            if mode == "plan":
                ui.evidence(
                    Outcome(
                        state="COMPLETED",
                        reason="Proposed plan only. No changes.",
                        plan=STEPS,
                        elapsed=1.84,
                    )
                )
            else:
                ui.state("EXECUTING")
                for result in [
                    Result(
                        "1",
                        "read_file",
                        "ok",
                        "Read 6 lines",
                        path="notes/search.py",
                        duration=0.02,
                    ),
                    Result(
                        "2",
                        "edit_file",
                        "ok",
                        "Search comparison updated",
                        path="notes/search.py",
                        checkpoint="demo-024",
                        duration=0.03,
                    ),
                    Result(
                        "3",
                        "run_tests",
                        "error",
                        "FAILED test_whitespace: expected no match",
                        exit_code=1,
                        duration=0.82,
                    ),
                ]:
                    ui.notify(f"Pending: {result.name}")
                    ui.notify(f"Running: {result.name}")
                    ui.tool_event("done", result.name, result)
                ui.notify(
                    "Controller: Rechecking the blank-query case before proposing a repair."
                )
                ui.notify("Pending: read_file")
                ui.notify("Running: read_file")
                ui.app.closed.wait()
                return
    ui.read("demo> ", multiline=True)


def demo_app(scene):
    return CyberForgeApp(demo=partial(fixture, scene))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", choices=SCENES)
    raise SystemExit(demo_app(parser.parse_args().scene).run())
