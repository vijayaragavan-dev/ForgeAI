"""Fixed disposable fixtures. No model-selected command or unrestricted execution."""

import argparse
import ast
import json
import tempfile
import time
import tracemalloc
from contextlib import closing
from pathlib import Path

from forgeai.agent import Agent
from forgeai.config import Blocked, Settings
from forgeai.model import LocalModel, Reply, metadata
from forgeai.storage import Store
from forgeai.terminal import execute, validate
from forgeai.tools import Registry, parse
from forgeai.workspace import Workspace

ADD = "def add(a, b):\n    return a + b\n"
BAD = ADD.replace("+", "-")
CLI = "from calc import add\n\ndef main():\n    print(add(2, 3))\n\nif __name__ == '__main__':\n    main()\n"
TEST = """import unittest
from calc import add

class TestAdd(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 3), 5)
"""
CASES = {
    "generate": (
        "Create calc.py defining add(a, b) returning a + b. No comments, annotations or docstrings.",
        {},
        {"calc.py": ADD},
    ),
    "multi": (
        "Create calc.py defining add(a,b) returning a+b and cli.py importing add, with main() printing add(2,3) and a main guard.",
        {},
        {"calc.py": ADD, "cli.py": CLI},
    ),
    "fix": (
        "Fix calc.py: replace a - b with a + b in add.",
        {"calc.py": BAD},
        {"calc.py": ADD},
    ),
    "feature": (
        "Update calc.py: keep add and append double(n) returning n * 2.",
        {"calc.py": ADD},
        {"calc.py": ADD + "\ndef double(n):\n    return n * 2\n"},
    ),
    "tests": (
        "Create test_add.py using unittest and from calc import add, class TestAdd(unittest.TestCase) with test_add(self) calling self.assertEqual(add(2, 3), 5).",
        {"calc.py": ADD},
        {"test_add.py": TEST},
    ),
    "repair": (
        "Fix the failing test in calc.py by correcting add. Do not change tests.",
        {"calc.py": BAD},
        {"calc.py": ADD},
    ),
    "refactor": (
        "Refactor calc.py: replace the temporary result and its return with return a + b.",
        {"calc.py": "def add(a, b):\n    result = a + b\n    return result\n"},
        {"calc.py": ADD},
    ),
}


def equivalent(path, reference):
    if not path.is_file():
        return False
    try:
        source = path.read_text("utf8")
        return (
            source.isascii()
            and "#" not in source
            and ast.dump(ast.parse(source)) == ast.dump(ast.parse(reference))
        )
    except (UnicodeError, SyntaxError):
        return False


class FixtureRegistry(Registry):
    """Authorize only synthetic paths and the independently reviewed test program."""

    def __init__(self, repo, cfg, store, targets):
        super().__init__(repo, cfg, store, "build", self.accept)
        self.targets = targets
        self.approvals = 0

    def accept(self, proposal):
        self.approvals += 1
        return True

    def validate(self, raw):
        call, args = super().validate(raw)
        if call.name in ("write_file", "edit_file"):
            if args.path not in self.targets:
                raise Blocked("Outside benchmark targets.")
        elif call.name == "run_tests":
            if args.cwd != "." or args.argv not in (
                [],
                ["python", "-m", "unittest", "discover"],
            ):
                raise Blocked("Only the fixed unittest command is allowed.")
            # No model-written source executes until it matches the reference AST.
            if not self.matches():
                raise Blocked("Unreviewed program: no execution.")
        elif call.name not in ("read_file", "list_files", "search_code", "update_plan"):
            raise Blocked("Outside benchmark tools.")
        return call, args

    def matches(self):
        return all(
            equivalent(self.repo.root / name, source)
            for name, source in self.targets.items()
        )


class Scripted:
    def __init__(self, initial, targets):
        self.calls = []
        for name, body in targets.items():
            if name in initial:
                self.calls.append(
                    ("edit_file", {"path": name, "old": initial[name], "new": body})
                )
            else:
                self.calls.append(("write_file", {"path": name, "content": body}))
        self.calls.append(("run_tests", {}))

    def check(self):
        return {"tools", "completion"}

    def chat(self, messages, **kwargs):
        if kwargs.get("schema"):
            return Reply('{"steps":["Apply requested change","Verify"]}')
        if not self.calls:
            return Reply("Finish")
        name, args = self.calls.pop(0)
        return Reply(
            calls=[{"name": name, "id": f"fixture{len(self.calls)}", "args": args}]
        )


class Measured:
    def __init__(self, model):
        self.model = model
        self.calls = self.valid = 0

    def check(self):
        return self.model.check()

    def chat(self, *args, **kwargs):
        reply = self.model.chat(*args, **kwargs)
        for raw in reply.calls:
            self.calls += 1
            try:
                parse(raw)
                self.valid += 1
            except Blocked:
                pass
        return reply


def evaluate(name, live, folder):
    task, initial, targets = CASES[name]
    root = folder / "project"
    root.mkdir()
    for path, source in initial.items():
        (root / path).write_bytes(source.encode())
    held = "import unittest\nfrom calc import add\nclass Held(unittest.TestCase):\n def test_hidden(self): self.assertEqual(add(17,-8),9)\n"
    if name == "multi":
        held += " def test_cli(self):\n  import cli, io, contextlib\n  with contextlib.redirect_stdout(io.StringIO()) as out: cli.main()\n  self.assertEqual(out.getvalue().strip(),'5')\n"
    if name == "feature":
        held += " def test_double(self):\n  from calc import double\n  self.assertEqual(double(-5),-10)\n"
    (root / "test_held.py").write_bytes(held.encode())
    (root / ".gitignore").write_bytes(b"test_held.py\n")
    # A harmless visible marker selects unittest; held assertions stay out of context.
    (root / "test_basic.py").write_bytes(b"import unittest\n")
    if name == "repair":
        argv, directory, _ = validate(
            Workspace(root), ["python", "-m", "unittest", "discover"], "."
        )
        baseline = execute(argv, directory, 10)
        if baseline.exit_code != 1 or "AssertionError: 25 != 9" not in baseline.output:
            raise RuntimeError("Expected baseline assertion was not observed")
        task += " Observed assertion failure: add(17,-8) returned 25 rather than 9."
    cfg = Settings(steps=7)
    with closing(Store(root, folder / "state")) as store:
        store.start(cfg.model if live else "scripted", "build")
        reg = FixtureRegistry(Workspace(root), cfg, store, targets)
        model = Measured(LocalModel(cfg) if live else Scripted(initial, targets))
        tracemalloc.start()
        start = time.monotonic()
        result = Agent(model, reg).run(task)
        elapsed = round(time.monotonic() - start, 2)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()

        def total(field):
            return sum(u.get(field) or 0 for u in result.usage)

        generated = total("eval_count")
        tests = [
            r.tests_passed
            for r in result.results
            if r.name == "run_tests" and r.status == "ok"
        ]
        stats = {
            "case": name,
            "model": cfg.model if live else "scripted",
            "ok": result.code == 0 and reg.matches() and bool(tests),
            "reason": result.reason,
            "s": elapsed,
            "valid": model.valid,
            "calls": model.calls,
            "approvals": reg.approvals,
            "tests": sum(tests),
            "python_peak": peak,
            "prompt": total("prompt_eval_count"),
            "generated": generated,
            "max_prompt": max(
                (u.get("prompt_eval_count") or 0 for u in result.usage), default=0
            ),
            "tps": round(generated * 1e9 / total("eval_duration"), 2)
            if total("eval_duration")
            else None,
        }
        if live:
            stats["loaded_bytes"] = sum(m["size"] for m in metadata("ps")["models"])
        return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    passed = True
    for case in args.case or CASES:
        with tempfile.TemporaryDirectory() as tmp:
            stats = evaluate(case, args.live, Path(tmp))
            print(json.dumps(stats, separators=(",", ":")), flush=True)
            passed &= stats["ok"]
    raise SystemExit(0 if passed else 1)
