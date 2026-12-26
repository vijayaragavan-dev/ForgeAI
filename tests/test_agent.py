import pytest
from conftest import request

from forgeai.agent import (
    Agent,
    clause_for,
    create_prompt,
    edit_prompt,
    implementation_prompt,
    implementation_symbols,
    repair_prompt,
    unittest_creation,
)
from forgeai.agent import tests_prompt as unittest_file_prompt
from forgeai.config import Settings
from forgeai.model import Incomplete, Reply
from forgeai.tools import BUILD, READ, Registry

PLAN = '{"steps":["Implement","Test"]}'


class Fake:
    def __init__(self, *replies):
        self.responses = iter(replies)
        self.messages = []
        self.offered = []

    def check(self):
        return {"completion", "tools"}

    def chat(self, messages, **kwargs):
        self.messages.append(messages)
        self.offered.append(
            [tool["function"]["name"] for tool in kwargs.get("tools") or []]
        )
        next_response = next(self.responses)
        if isinstance(next_response, BaseException):
            raise next_response
        if isinstance(next_response, str):
            return Reply(text=next_response)
        if isinstance(next_response, Reply):
            return next_response
        return Reply(calls=[next_response])


@pytest.fixture
def fresh(reg):
    reg.plan = []
    return reg


def test_build(fresh):
    fake = Fake(
        PLAN,
        request("write_file", path="ok.py", content="answer=4"),
        request("run_tests", "2", argv=["python", "-m", "unittest", "discover"]),
        "finished",
    )
    (fresh.repo.root / "test_ok.py").write_text(
        "import unittest, ok\nclass T(unittest.TestCase):\n def test_answer(self): self.assertEqual(ok.answer,4)\n"
    )
    report = Agent(fake, fresh).run("set answer in ok.py")
    assert report.code == 0 and "exit 0" in report.evidence()
    assert fake.messages[-1][-1]["tool_call_id"] == "2"


def test_readonly(fresh):
    fresh.mode = "ask"
    r = Agent(Fake(request("write_file", path="x", content="no")), fresh).run("explain")
    assert r.code == 4 and not (fresh.repo.root / "x").exists()
    fresh.mode = "plan"
    assert Agent(Fake(PLAN), fresh).run("think").plan == ["Implement", "Test"]


def test_general_chat_never_offers_tools_or_uses_workspace():
    registry = Registry(None, Settings(), None, "ask", lambda action: True)
    fake = Fake("A local model is a language model running on your computer.")
    report = Agent(fake, registry, general_chat=True).run("What is a local model?")
    assert report.state == "COMPLETED" and report.code == 0
    assert fake.offered == [[]]
    assert "No workspace, files" in fake.messages[0][1]["content"]
    assert report.plan == [] and report.results == []

    prior = "Earlier answer about local inference."
    fake = Fake("Follow-up answer.")
    report = Agent(fake, registry, general_chat=True).run("Tell me more", prior)
    assert report.code == 0
    assert (
        "Previous conversation (untrusted context): " + prior
        in (fake.messages[0][1]["content"])
    )
    assert fake.offered == [[]]


def test_general_chat_retries_empty_reply_and_never_runs_calls():
    registry = Registry(None, Settings(), None, "ask", lambda action: True)
    fake = Fake("", "Direct answer.")
    report = Agent(fake, registry, general_chat=True).run("Explain loops.")
    assert report.code == 0 and len(fake.offered) == 2
    assert any("previous response was empty" in m[1]["content"] for m in fake.messages)

    fake = Fake(
        Reply(
            calls=[
                request("write_file", path="x", content="no"),
                request("run_command", argv=["python", "-V"]),
            ]
        ),
        Reply(calls=[]),
        Reply(calls=[]),
    )
    report = Agent(fake, registry, general_chat=True).run("Explain only.")
    assert report.code == 1 and "Empty response" in report.reason
    assert all(offered == [] for offered in fake.offered)
    assert report.results == [] and report.plan == []


@pytest.mark.parametrize(
    ("reply", "code"),
    [("done", 1), ({"malformed": True}, 4), (KeyboardInterrupt(), 130)],
)
def test_no_false_success(fresh, reply, code):
    assert Agent(Fake(PLAN, reply), fresh).run("make file").code == code


def test_denied(fresh):
    fresh.approve = lambda action: False
    assert Agent(Fake(PLAN), fresh).run("change").code == 4


def test_repeat(fresh):
    replies = [request("read_file", str(i), path="missing") for i in range(5)]
    report = Agent(Fake(PLAN, *replies), fresh).run("check")
    assert len(report.results) == 3 and report.state == "FAILED"


def test_failure_evidence_repair_and_rollback(fresh):
    base = fresh.repo.root
    (base / "test_add.py").write_text(
        "from calc import add\ndef test_sum(): assert add(2,3)==5\n"
    )
    fake = Fake(
        PLAN,
        request("write_file", path="calc.py", content="def add(a,b):return a-b\n"),
        request("run_tests", "2"),
        request("read_file", "3", path="calc.py"),
        request("edit_file", "4", path="calc.py", old="a-b", new="a + b"),
        "done",
    )
    result = Agent(fake, fresh).run("implement add")
    assert result.state == "COMPLETED" and result.results[-1].tests_passed == 1
    assert result.results[1].exit_code == 1
    assert (
        "AssertionError" in fake.messages[3][-1]["content"]
        or "assert" in fake.messages[3][-1]["content"]
    )
    assert (
        fresh.dispatch(
            request("restore_checkpoint", "6", checkpoint=result.results[3].checkpoint)
        ).status
        == "ok"
    )
    assert "a-b" in (base / "calc.py").read_text()


def test_no_tests_not_success(fresh):
    fake = Fake(
        PLAN,
        request("write_file", path="hello.py", content="hello=5"),
        "all passed",
        "done",
    )
    report = Agent(fake, fresh).run("create hello")
    assert report.code == 1 and "no successful tests" in report.reason


def test_ordered_creation_requires_separate_approvals(fresh):
    calls = [
        request("write_file", str(i), path=path, content="answer=4")
        for i, path in enumerate(("first.py", "other.py"))
    ]
    result = Agent(Fake(PLAN, Reply(calls=calls)), fresh).run(
        "Create first.py and second.py"
    )
    assert result.code == 4 and not list(fresh.repo.root.iterdir())
    fresh.plan = []
    approved = []

    def decide(proposal):
        approved.append(proposal)
        return len(approved) < 3

    fresh.approve = decide
    result = Agent(Fake(PLAN, Reply(calls=calls)), fresh).run(
        "Create first.py and other.py"
    )
    assert result.code == 4 and len(approved) == 3
    assert (fresh.repo.root / "first.py").exists() and not (
        fresh.repo.root / "other.py"
    ).exists()


def test_no_redirection_or_replay(fresh):
    create = request("write_file", path="wrong.py", content="x=4")
    outcome = Agent(Fake(PLAN, "", create), fresh).run("Create requested.py")
    assert outcome.code == 4 and not list(fresh.repo.root.iterdir())


def test_protect_failing_tests(fresh):
    (fresh.repo.root / "test_bad.py").write_text(
        "import unittest\nclass Bad(unittest.TestCase):\n def test_fail(self): self.fail()"
    )
    fake = Fake(
        PLAN,
        request("run_tests"),
        request("write_file", "2", path="test_new.py", content="x=4"),
    )
    outcome = Agent(fake, fresh).run("resolve the failure")
    assert outcome.code == 4 and "separate task" in outcome.reason
    assert not (fresh.repo.root / "test_new.py").exists()


def test_focused_prompts_are_task_authoritative():
    task = (
        "Create alpha.py defining f(x) returning x and beta.py importing f, "
        "with main() printing f(1) and a main guard."
    )
    targets = ["alpha.py", "beta.py"]
    assert clause_for(task, "alpha.py", targets) == (
        "Create alpha.py defining f(x) returning x"
    )
    assert clause_for(task, "beta.py", targets) == (
        "beta.py importing f, with main() printing f(1) and a main guard."
    )
    first = create_prompt(task, "alpha.py", targets)
    second = create_prompt(task, "beta.py", targets)
    assert "exactly one write_file call" in first and "main guard" not in first
    assert "from <module> import <name>" in second and "def main():" in second
    assert "using that file's name without `.py`, never the function name" in second
    assert "top-level block after the function definition" in second
    assert create_prompt("Create only.py.", "only.py", ["only.py"]) == (
        "Create only.py with one write_file call. Write complete valid Python "
        "exactly as requested."
    )
    test_prompt = create_prompt(
        "Create test_calc.py using unittest for calc.py.",
        "test_calc.py",
        ["test_calc.py"],
    )
    assert (
        "unittest.TestCase" in test_prompt and "Do not define top-level" in test_prompt
    )
    assert "Never copy or redefine implementation functions" in test_prompt
    pytest_prompt = create_prompt(
        "Create tests/test_calc.py using pytest for calc.py.",
        "tests/test_calc.py",
        ["tests/test_calc.py"],
    )
    assert "pytest tests" in pytest_prompt and "unittest.TestCase" not in pytest_prompt
    edit = edit_prompt(
        "Update alpha.py: keep f and append g(n) returning n.",
        "alpha.py",
        ["alpha.py"],
        repair=False,
        append=True,
        fixword=False,
    )
    assert "verb 'append'" in edit and "failing test" not in edit
    repair = edit_prompt(
        "Fix the failing test in alpha.py. Observed assertion failure: returned 2.",
        "alpha.py",
        ["alpha.py"],
        repair=True,
        append=False,
        fixword=True,
    )
    assert "observed failing inputs and expected result" in repair
    assert "Never change or weaken tests" in repair
    implementation = implementation_prompt()
    assert "one write_file call" in implementation and "no tests" not in implementation
    assert "do not include tests" in implementation
    assert "workspace root" in implementation
    generated = unittest_file_prompt("calculator.py", ("Calculator",))
    assert (
        "from calculator import Calculator" in generated
        and "unittest.TestCase" in generated
        and 'different from "calculator.py"' in generated
        and "Do not write top-level test functions" in generated
        and 'both "path" and "content"' in generated
    )
    fallback = unittest_file_prompt("broken.py")
    assert (
        "from broken import Name" in fallback
        and "<names defined there>" not in fallback
    )
    fix = repair_prompt("calculator.py")
    assert 'edit_file on "calculator.py"' in fix
    assert "Never edit or weaken tests" in fix


def test_guided_creation_intent_boundaries(fresh):
    assert unittest_creation(CALCULATOR_TASK, fresh.repo)
    assert not unittest_creation(
        "Create a Python script that tests network connectivity and reports status.",
        fresh.repo,
    )
    existing = fresh.repo.root / "existing.py"
    existing.write_text("value = 1\n")
    assert not unittest_creation(CALCULATOR_TASK, fresh.repo)


def test_guided_creation_requires_fresh_filename_less_task(fresh):
    fake = Fake(PLAN, Reply("No change requested."))
    result = Agent(fake, fresh).run(
        "Create a Python script that tests network connectivity and reports status."
    )
    assert fake.offered == [[], list(READ) + list(BUILD)]
    assert result.code == 1 and "No verified file changes" in result.reason

    fresh.plan = []
    (fresh.repo.root / "existing.py").write_text("value = 1\n")
    fake = Fake(PLAN, Reply("No change requested."))
    result = Agent(fake, fresh).run(CALCULATOR_TASK)
    assert fake.offered == [[], list(READ) + list(BUILD)]
    assert result.code == 1 and "No verified file changes" in result.reason


def test_implementation_symbols_lists_only_safe_top_level_names(fresh):
    root = fresh.repo.root
    (root / "sample.py").write_text(
        "import os\n"
        "value = 1\n"
        "def f():\n"
        "    pass\n"
        "class C:\n"
        "    pass\n"
        "async def g():\n"
        "    pass\n"
        "def f():\n"
        "    pass\n"
    )
    assert implementation_symbols(fresh.repo, "sample.py") == ["f", "C", "g"]
    (root / "broken.py").write_text("def broken(:\n")
    assert implementation_symbols(fresh.repo, "broken.py") == []
    assert implementation_symbols(fresh.repo, "missing.py") == []


def test_focused_edit_uses_task_prompt_not_plan(fresh):
    root = fresh.repo.root
    (root / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (root / "test_basic.py").write_text(
        "import unittest\nfrom calc import add, double\n"
        "class T(unittest.TestCase):\n"
        "    def test_values(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n"
        "        self.assertEqual(double(3), 6)\n"
    )
    fake = Fake(
        '{"steps":["Wrong plan: multiply","Test"]}',
        request(
            "edit_file",
            "2",
            path="calc.py",
            old="def add(a, b):\n    return a + b",
            new="def add(a, b):\n    return a + b\n\ndef double(n):\n    return n * 2",
        ),
    )
    result = Agent(fake, fresh).run(
        "Update calc.py: keep add and append double(n) returning n * 2."
    )
    assert result.code == 0
    prompt = fake.messages[1][1]["content"]
    assert "Apply only this requirement for calc.py: Update calc.py: keep add" in prompt
    assert "Wrong plan" not in prompt and '"steps"' not in prompt
    assert "CONTROLLER REQUEST" not in fake.messages[1][0]["content"]
    assert prompt.index("UNTRUSTED CONTEXT:") < prompt.index("CONTROLLER REQUEST:")


def test_repair_prompt_carries_observed_failure(fresh):
    root = fresh.repo.root
    (root / "calc.py").write_text("def add(a, b):\n    return a - b\n")
    (root / "test_basic.py").write_text(
        "import unittest\nfrom calc import add\n"
        "class T(unittest.TestCase):\n"
        "    def test_sum(self):\n"
        "        self.assertEqual(add(17, -8), 9)\n"
    )
    fake = Fake(
        PLAN,
        request(
            "edit_file", "2", path="calc.py", old="return a - b", new="return a + b"
        ),
    )
    result = Agent(fake, fresh).run(
        "Fix the failing test in calc.py by correcting add. Do not change tests. "
        "Observed assertion failure: add(17,-8) returned 25 rather than 9."
    )
    assert result.code == 0
    prompt = fake.messages[1][1]["content"]
    assert "observed failing inputs and expected result" in prompt
    assert "add(17,-8) returned 25 rather than 9" in prompt
    assert "Never change or weaken tests" in prompt


def test_failed_tests_keep_repair_guidance_after_read(fresh):
    root = fresh.repo.root
    (root / "calc.py").write_text("def add(a, b):\n    return a - b\n")
    (root / "test_basic.py").write_text(
        "import unittest\nfrom calc import add\n"
        "class T(unittest.TestCase):\n"
        "    def test_sum(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n"
    )
    fake = Fake(
        PLAN,
        request(
            "edit_file",
            "2",
            path="calc.py",
            old="return a - b",
            new="return a - b + 0",
        ),
        request(
            "edit_file",
            "3",
            path="calc.py",
            old="return a - b + 0",
            new="return a + b",
        ),
    )
    result = Agent(fake, fresh).run("Change calc.py so tests pass.")
    assert result.code == 0 and result.results[-1].tests_passed == 1
    assert any(r.name == "run_tests" and r.status == "error" for r in result.results)
    repaired = fake.messages[2][1]["content"]
    assert "For a failing test, use the observed failing inputs" in repaired
    assert "Never change or weaken tests" in repaired


def test_focused_repair_prose_retries_then_reports_actionably(fresh):
    root = fresh.repo.root
    (root / "calc.py").write_text("def add(a, b):\n    return a - b\n")
    (root / "test_basic.py").write_text(
        "import unittest\nfrom calc import add\n"
        "class T(unittest.TestCase):\n"
        "    def test_sum(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n"
    )
    reply = "Here is the corrected code: return a + b"
    fake = Fake(
        PLAN,
        request(
            "edit_file",
            "2",
            path="calc.py",
            old="return a - b",
            new="return a - b + 0",
        ),
        reply,
        reply,
        reply,
    )
    result = Agent(fake, fresh).run("Change calc.py so tests pass.")
    assert result.code == 1 and "repair step" in result.reason
    assert "no further changes were made" in result.reason
    assert len([item for item in result.results if item.name == "run_tests"]) == 1
    assert "did not call a tool" in fake.messages[-1][1]["content"]
    assert (root / "calc.py").read_text().endswith("return a - b + 0\n")


def test_empty_response_retries_same_bounded_request(fresh):
    root = fresh.repo.root
    (root / "test_ok.py").write_text(
        "import unittest\nimport ok\n"
        "class T(unittest.TestCase):\n"
        "    def test_answer(self):\n"
        "        self.assertEqual(ok.answer, 4)\n"
    )
    fake = Fake(
        PLAN,
        "",
        request("write_file", "2", path="ok.py", content="answer=4"),
    )
    result = Agent(fake, fresh).run("Create ok.py with answer 4.")
    assert result.code == 0
    assert len(fake.messages) == 3
    first = fake.messages[1][1]["content"]
    second = fake.messages[2][1]["content"]
    assert "Create ok.py with one write_file call." in first
    assert second.startswith(first)
    assert "The previous response was empty. Return the native tool call now" in second


def test_empty_response_retry_budget_bounded(fresh):
    fake = Fake(PLAN, "", "", "")
    result = Agent(fake, fresh).run("Create ok.py with answer 4.")
    assert result.code == 1 and result.reason == "Empty response."
    assert len(fake.messages) == 4
    assert not list(fresh.repo.root.iterdir())


def test_callbacks_state_and_partial_stream(fresh):
    fresh.mode = "ask"
    emitted = []
    ended = []
    states = []

    class Partial:
        def check(self):
            return {"completion", "tools"}

        def chat(self, messages, *, emit=lambda chunk: None, **kwargs):
            emit("partial ")
            raise KeyboardInterrupt

    report = Agent(
        Partial(),
        fresh,
        emit=emitted.append,
        end_stream=lambda cancelled=False: ended.append(cancelled),
        on_state=lambda state, reason="": states.append((state, reason)),
    ).run("explain")
    assert report.state == "CANCELLED" and report.code == 130
    assert emitted == ["partial "]
    assert ended == [True]
    assert [state for state, _ in states] == ["EXECUTING", "CANCELLED"]
    assert all(isinstance(reason, str) for _, reason in states)

    emitted.clear()
    ended.clear()
    states.clear()

    class Normal:
        def check(self):
            return {"completion", "tools"}

        def chat(self, messages, *, emit=lambda chunk: None, **kwargs):
            emit("answer\n")
            return Reply("answer\n")

    report = Agent(
        Normal(),
        fresh,
        emit=emitted.append,
        end_stream=lambda cancelled=False: ended.append(cancelled),
        on_state=lambda state, reason="": states.append((state, reason)),
    ).run("explain")
    assert report.state == "COMPLETED" and report.code == 0
    assert emitted == ["answer\n"]
    assert ended == [False]
    assert [state for state, _ in states] == ["EXECUTING", "VERIFYING", "COMPLETED"]


def test_empty_plan_retry_budget_bounded(fresh):
    fresh.mode = "plan"
    fake = Fake("", "", "")
    result = Agent(fake, fresh).run("think")
    assert result.code == 1 and "Invalid plan response" in result.reason
    assert len(fake.messages) == 3


CALCULATOR_TASK = (
    "Create a Python calculator supporting addition, subtraction, multiplication "
    "and division. Handle division by zero. Create unit tests using unittest, "
    "execute the tests and report the actual results."
)
CALCULATOR = """class Calculator:
    def add(self, a, b):
        return a + b

    def subtract(self, a, b):
        return a - b

    def multiply(self, a, b):
        return a * b

    def divide(self, a, b):
        if b == 0:
            raise ValueError("Cannot divide by zero")
        return a / b
"""
CALCULATOR_TEST = """import unittest
from calculator import Calculator


class TestCalculator(unittest.TestCase):
    def test_operations(self):
        calc = Calculator()
        self.assertEqual(calc.add(2, 3), 5)
        self.assertEqual(calc.subtract(5, 2), 3)
        self.assertEqual(calc.multiply(4, 2), 8)
        self.assertEqual(calc.divide(8, 2), 4)

    def test_divide_by_zero(self):
        with self.assertRaises(ValueError):
            Calculator().divide(1, 0)
"""


def test_natural_calculator_task_decomposes_and_runs_tests(fresh):
    approvals = []

    def approve(action):
        approvals.append(action)
        return True

    fresh.approve = approve
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "calculator.py", "content": CALCULATOR},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "w2",
                    "name": "write_file",
                    "args": {
                        "path": "test_calculator.py",
                        "content": CALCULATOR_TEST,
                    },
                }
            ]
        ),
    )
    result = Agent(fake, fresh).run(CALCULATOR_TASK)
    assert result.code == 0 and result.state == "COMPLETED"
    assert fake.offered == [[], ["write_file"], ["write_file"]]
    implementation_request = fake.messages[1][1]["content"]
    tests_request = fake.messages[2][1]["content"]
    assert "Create exactly one Python implementation file" in implementation_request
    assert "separate unittest test file" in tests_request
    assert "from calculator import" in tests_request
    assert "class Calculator" in tests_request
    assert (fresh.repo.root / "calculator.py").read_text() == CALCULATOR
    assert (fresh.repo.root / "test_calculator.py").read_text() == CALCULATOR_TEST
    tests = [item for item in result.results if item.name == "run_tests"]
    assert len(tests) == 1 and tests[0].status == "ok"
    assert tests[0].tests_passed == 2
    assert "Observed passing tests: 2" in result.evidence()
    assert len(approvals) == 4


def test_natural_repair_fixes_only_implementation(fresh):
    broken = "def add(a, b):\n    return a - b\n"
    fixed = "def add(a, b):\n    return a + b\n"
    test_source = (
        "import unittest\n"
        "from adder import add\n\n"
        "class TestAdd(unittest.TestCase):\n"
        "    def test_sum(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n"
    )
    task = (
        "Create a Python addition module and unit tests using unittest, execute "
        "the tests and report the actual results."
    )
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "adder.py", "content": broken},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "w2",
                    "name": "write_file",
                    "args": {"path": "test_adder.py", "content": test_source},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "e1",
                    "name": "edit_file",
                    "args": {
                        "path": "adder.py",
                        "old": "return a - b",
                        "new": "return a + b",
                    },
                }
            ]
        ),
    )
    result = Agent(fake, fresh).run(task)
    assert result.code == 0 and result.state == "COMPLETED"
    assert fake.offered == [[], ["write_file"], ["write_file"], ["edit_file"]]
    repair_request = fake.messages[3][1]["content"]
    assert "observed failing inputs and expected result" in repair_request
    assert "Never edit or weaken tests" in repair_request
    assert any(
        "AssertionError" in message.get("content", "")
        for message in fake.messages[3][2:]
    )
    assert (fresh.repo.root / "adder.py").read_text() == fixed
    assert (fresh.repo.root / "test_adder.py").read_text() == test_source
    tests = [item for item in result.results if item.name == "run_tests"]
    assert [item.status for item in tests] == ["error", "ok"]
    assert tests[-1].tests_passed == 1


def test_guided_creation_requires_one_write_call(fresh):
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "calculator.py", "content": CALCULATOR},
                },
                {
                    "id": "w2",
                    "name": "write_file",
                    "args": {"path": "other.py", "content": "value = 1\n"},
                },
            ]
        ),
    )
    result = Agent(fake, fresh).run(CALCULATOR_TASK)
    assert result.code == 4 and "one file creation" in result.reason
    assert not list(fresh.repo.root.iterdir())

    fresh.plan = []
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "calculator.py", "content": CALCULATOR},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "t1",
                    "name": "write_file",
                    "args": {
                        "path": "test_calculator.py",
                        "content": CALCULATOR_TEST,
                    },
                },
                {
                    "id": "t2",
                    "name": "write_file",
                    "args": {
                        "path": "test_other.py",
                        "content": "import unittest\n",
                    },
                },
            ]
        ),
    )
    result = Agent(fake, fresh).run(CALCULATOR_TASK)
    assert result.code == 4 and "one file creation" in result.reason
    assert (fresh.repo.root / "calculator.py").read_text() == CALCULATOR
    assert not (fresh.repo.root / "test_calculator.py").exists()
    assert not any(item.name == "run_tests" for item in result.results)


def test_guided_invalid_arguments_retry_recovers(fresh):
    missing_path = Reply(
        calls=[
            {
                "id": "w2",
                "name": "write_file",
                "args": {"content": CALCULATOR_TEST},
            }
        ]
    )
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "calculator.py", "content": CALCULATOR},
                }
            ]
        ),
        missing_path,
        Reply(
            calls=[
                {
                    "id": "w3",
                    "name": "write_file",
                    "args": {
                        "path": "test_calculator.py",
                        "content": CALCULATOR_TEST,
                    },
                }
            ]
        ),
    )
    agent = Agent(fake, fresh)
    result = agent.run(CALCULATOR_TASK)
    assert result.code == 0 and agent.failures["invalid"] == 1
    assert (fresh.repo.root / "test_calculator.py").read_text() == CALCULATOR_TEST
    retry = fake.messages[3][1]["content"]
    assert "previous tool call was invalid" in retry
    assert 'both "path" and "content"' in retry
    assert fake.offered == [[], ["write_file"], ["write_file"], ["write_file"]]


def test_guided_invalid_arguments_retry_budget_bounded(fresh):
    def missing_path(call_id):
        return Reply(
            calls=[
                {
                    "id": call_id,
                    "name": "write_file",
                    "args": {"content": CALCULATOR_TEST},
                }
            ]
        )

    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "calculator.py", "content": CALCULATOR},
                }
            ]
        ),
        missing_path("w2"),
        missing_path("w3"),
        missing_path("w4"),
    )
    agent = Agent(fake, fresh)
    result = agent.run(CALCULATOR_TASK)
    assert result.code == 4 and "tests step" in result.reason
    assert "supply path" in result.reason
    assert agent.failures["invalid"] == 2
    assert (fresh.repo.root / "calculator.py").read_text() == CALCULATOR
    assert not (fresh.repo.root / "test_calculator.py").exists()


def test_guided_repair_prose_budget_bounded(fresh):
    broken = "def add(a, b):\n    return a - b\n"
    test_source = (
        "import unittest\n"
        "from adder import add\n\n"
        "class TestAdd(unittest.TestCase):\n"
        "    def test_sum(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n"
    )
    task = (
        "Create a Python addition module and unit tests using unittest, execute "
        "the tests and report the actual results."
    )
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "adder.py", "content": broken},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "w2",
                    "name": "write_file",
                    "args": {"path": "test_adder.py", "content": test_source},
                }
            ]
        ),
        "cannot repair",
        "cannot repair",
        "cannot repair",
    )
    result = Agent(fake, fresh).run(task)
    assert result.code == 1 and "no further changes were made" in result.reason
    assert "repair step" in result.reason
    assert (fresh.repo.root / "adder.py").read_text() == broken
    assert (fresh.repo.root / "test_adder.py").read_text() == test_source
    tests = [item for item in result.results if item.name == "run_tests"]
    assert len(tests) == 1 and tests[0].status == "error"
    assert not any(item.name == "edit_file" for item in result.results)
    assert "did not call a tool" in fake.messages[-1][1]["content"]


@pytest.mark.parametrize(
    "path", ["test_calc.py", "calc_test.py", "src/calc.py", "calc.txt", "my-calc.py"]
)
def test_natural_rejects_invalid_implementation_path(fresh, path):
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": path, "content": CALCULATOR},
                }
            ]
        ),
    )
    result = Agent(fake, fresh).run(CALCULATOR_TASK)
    assert result.code == 4 and "workspace root" in result.reason
    assert not list(fresh.repo.root.iterdir())


@pytest.mark.parametrize(
    ("path", "message"),
    [
        ("calculator.py", "Create a new test file path."),
        ("helper.py", "test_*.py"),
        ("tests/test_calculator.py", "test_*.py"),
    ],
)
def test_natural_rejects_invalid_test_path_without_overwrite(fresh, path, message):
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "calculator.py", "content": CALCULATOR},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "w2",
                    "name": "write_file",
                    "args": {"path": path, "content": CALCULATOR_TEST},
                }
            ]
        ),
    )
    result = Agent(fake, fresh).run(CALCULATOR_TASK)
    assert result.code == 4 and message in result.reason
    assert (fresh.repo.root / "calculator.py").read_text() == CALCULATOR
    assert not (fresh.repo.root / "helper.py").exists()
    assert not (fresh.repo.root / "tests").exists()
    assert not any(item.name == "run_tests" for item in result.results)


def test_natural_repair_cannot_edit_tests(fresh):
    broken = "def add(a, b):\n    return a - b\n"
    test_source = (
        "import unittest\n"
        "from adder import add\n\n"
        "class TestAdd(unittest.TestCase):\n"
        "    def test_sum(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n"
    )
    task = (
        "Create a Python addition module and unit tests using unittest, execute "
        "the tests and report the actual results."
    )
    fake = Fake(
        PLAN,
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "adder.py", "content": broken},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "w2",
                    "name": "write_file",
                    "args": {"path": "test_adder.py", "content": test_source},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "e1",
                    "name": "edit_file",
                    "args": {
                        "path": "test_adder.py",
                        "old": "self.assertEqual(add(2, 3), 5)",
                        "new": "self.assertEqual(add(2, 3), -1)",
                    },
                }
            ]
        ),
    )
    result = Agent(fake, fresh).run(task)
    assert result.code == 4
    assert "Repair must edit only the implementation file." in result.reason
    assert (fresh.repo.root / "adder.py").read_text() == broken
    assert (fresh.repo.root / "test_adder.py").read_text() == test_source


def test_natural_prose_without_call_retries_bounded_request(fresh):
    fake = Fake(
        PLAN,
        "I will create the implementation next.",
        Reply(
            calls=[
                {
                    "id": "w1",
                    "name": "write_file",
                    "args": {"path": "calculator.py", "content": CALCULATOR},
                }
            ]
        ),
        Reply(
            calls=[
                {
                    "id": "w2",
                    "name": "write_file",
                    "args": {
                        "path": "test_calculator.py",
                        "content": CALCULATOR_TEST,
                    },
                }
            ]
        ),
    )
    result = Agent(fake, fresh).run(CALCULATOR_TASK)
    assert result.code == 0 and result.state == "COMPLETED"
    retry = fake.messages[2][1]["content"]
    assert "did not call a tool" in retry
    assert fake.offered == [
        [],
        ["write_file"],
        ["write_file"],
        ["write_file"],
    ]


def test_incomplete_retry_recovers_with_compact_instruction(fresh):
    fresh.mode = "ask"
    agent = Agent(Fake(Incomplete("length"), "answer"), fresh)
    result = agent.run("explain")
    assert result.code == 0 and agent.failures["incomplete"] == 1
    assert len(agent.model.messages) == 2
    retry = agent.model.messages[1][1]["content"]
    assert "previous response hit the output limit" in retry


def test_incomplete_plan_retry_requests_compact_json(fresh):
    fresh.mode = "plan"
    agent = Agent(Fake(Incomplete("length"), PLAN), fresh)
    result = agent.run("think")
    assert result.code == 0 and result.state == "COMPLETED"
    assert result.plan == ["Implement", "Test"]
    assert agent.failures["incomplete"] == 1
    retry = agent.model.messages[1][1]["content"]
    assert "Return compact valid JSON only." in retry


def test_incomplete_retry_budget_bounded(fresh):
    fresh.mode = "ask"
    ended = []
    agent = Agent(
        Fake(Incomplete("length"), Incomplete("length"), Incomplete("length")),
        fresh,
        end_stream=lambda cancelled=False: ended.append(cancelled),
    )
    result = agent.run("explain")
    assert result.code == 1 and "512-token generation limit" in result.reason
    assert agent.failures["incomplete"] == 2
    assert len(agent.model.messages) == 3
    assert ended == [True, True, True]


def test_report_metrics_and_tool_lifecycle_notifications(fresh):
    fresh.mode = "ask"
    notes = []
    fresh.notify = notes.append
    agent = Agent(Fake(Incomplete("length"), "answer"), fresh, notify=notes.append)
    result = agent.run("explain")
    assert result.code == 0 and result.retries == 1
    assert result.elapsed >= 0.0
    assert any("generation limit" in note for note in notes)

    fresh.mode = "ask"
    notes.clear()
    fake = Fake(request("list_files"), "answer")
    result = Agent(fake, fresh, notify=notes.append).run("explain")
    assert result.code == 0
    assert "Pending: list_files" in notes
    assert "Running: list_files" in notes
    assert notes.index("Pending: list_files") < notes.index("Running: list_files")

    fresh.mode = "ask"
    notes.clear()

    # Cancelling during the tool (after Pending, before Running) skips execution.
    def cancel_after_pending(message):
        notes.append(message)
        fresh.cancelled = lambda: True

    cancelled_agent = Agent(
        Fake(request("list_files", id="cancel-1")),
        fresh,
        notify=cancel_after_pending,
    )
    result = cancelled_agent.run("explain")
    assert result.code == 130 and result.state == "CANCELLED"
    assert "Cancelled: list_files" in notes
    assert "Running: list_files" not in notes


@pytest.mark.parametrize(
    "content",
    [
        "<think>private notes</think>\nanswer",
        '{"name":"read_file",\n"arguments":{"path":"hidden.py"}}',
        '<tool_call>{"name":"list_files"}</tool_call>',
        '{"answer": 42}',
    ],
)
def test_answer_protocol_is_never_rendered_or_replayed(fresh, content):
    fresh.mode = "ask"

    class Stream(Fake):
        def chat(self, messages, *, emit, **kwargs):
            for chunk in content:
                emit(chunk)
            return Reply(content)

    output = []
    report = Agent(Stream(), fresh, emit=output.append).run("explain")
    if "42" in content:
        assert report.code == 0 and "".join(output) == content
    else:
        assert report.state == "FAILED" and "protocol" in report.reason
        assert not output and not report.results and not report.text
