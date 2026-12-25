import pytest
from conftest import request

from forgeai.agent import Agent, clause_for, create_prompt, edit_prompt
from forgeai.model import Reply

PLAN = '{"steps":["Implement","Test"]}'


class Fake:
    def __init__(self, *replies):
        self.responses = iter(replies)
        self.messages = []

    def check(self):
        return {"completion", "tools"}

    def chat(self, messages, **kwargs):
        self.messages.append(messages)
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
