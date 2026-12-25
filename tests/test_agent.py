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
