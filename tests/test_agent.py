import pytest
from conftest import request

from forgeai.agent import Agent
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
