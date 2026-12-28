import subprocess

import pytest
from conftest import request

from forgeai.config import Blocked
from forgeai.tools import BUILD, schemas
from forgeai.workspace import CAP, digest


@pytest.mark.parametrize("mode", ["ask", "plan", "other"])
def test_modes(reg, mode):
    reg.mode = mode
    assert (
        reg.dispatch(request("write_file", path="x", content="abc")).status == "denied"
    )
    assert not (reg.repo.root / "x").exists()
    with pytest.raises(Blocked):
        reg.authorize_plan(["again"])


@pytest.mark.parametrize(
    "raw",
    [
        {},
        request("evil"),
        request("read_file", path=0),
        request("git_diff", extra="yes"),
        request("run_command", argv="python"),
        request("run_command", argv=["python"], timeout=True),
        request("run_tests", argv=["python", "x.py"]),
        request("update_plan", step=8, status="done"),
    ],
)
def test_validation(reg, raw):
    assert reg.dispatch(raw).status == "denied"


@pytest.mark.parametrize(
    "raw",
    [
        request("list_files", limit=151),
        request("read_file", path="x", start=0),
        request("search_code", query="", limit=5),
        request("write_file", path="x", content="a" * (CAP + 1)),
        request("edit_file", path="x", old="", new="a"),
        request("run_command", argv=["python"], timeout=301),
        request("update_plan", step=9, status="done"),
        request("restore_checkpoint", checkpoint="short"),
    ],
)
def test_wire_constraints_revalidated_by_registry(reg, raw):
    assert reg.dispatch(raw).status == "denied"


def test_schema_constraints_present():
    data = {
        item["function"]["name"]: item["function"]["parameters"]
        for item in schemas(BUILD)
    }
    write = data["write_file"]
    assert write["additionalProperties"] is False
    assert write["properties"]["content"]["maxLength"] == CAP
    assert data["update_plan"]["properties"]["step"]["maximum"] == 8


def test_notifications_and_cancel_during_approval(reg, repo):
    notes = []
    approvals = []
    reg.notify = notes.append
    reg.approve = lambda text: approvals.append(text) or False

    result = reg.dispatch(request("list_files"))
    assert result.status == "ok"
    assert notes == ["Running: list_files"]
    assert approvals == []

    notes.clear()
    result = reg.dispatch(request("write_file", "2", path="new.txt", content="hello"))
    assert result.status == "denied" and not (repo.root / "new.txt").exists()
    assert notes == []
    assert (
        len(approvals) == 1 and "new.txt" in approvals[0] and "+hello" in approvals[0]
    )

    notes.clear()
    reg.approve = lambda text: True
    result = reg.dispatch(request("write_file", "3", path="new.txt", content="hello"))
    assert result.status == "ok"
    assert notes == ["Running: write_file"]


@pytest.mark.parametrize("when", ["before", "during"])
def test_cancel_prevents_approved_action(reg, repo, when):
    notes = []
    reg.notify = notes.append
    if when == "before":
        reg.cancelled = lambda: True
    else:

        def cancel_after_approval(text):
            reg.cancelled = lambda: True
            return True

        reg.approve = cancel_after_approval
    with pytest.raises(KeyboardInterrupt):
        reg.dispatch(request("write_file", path="cancelled.txt", content="x"))
    assert not (repo.root / "cancelled.txt").exists()
    assert "Running: write_file" not in notes


def test_atomic_edit(reg):
    f = reg.repo.root / "a.py"
    f.write_bytes(b"\xef\xbb\xbfhi\r\nthere\r\n")
    raw = request("read_file", path="a.py")
    assert "hi" in reg.dispatch(raw).output
    assert reg.dispatch(raw).status == "denied"
    proposals = []
    reg.approve = lambda text: proposals.append(text) is None
    r = reg.dispatch(request("edit_file", "2", path="a.py", old="hi", new="hello"))
    assert (
        r.status == "ok"
        and "+hello" in proposals[0]
        and f.read_bytes() == b"\xef\xbb\xbfhello\r\nthere\r\n"
    )
    assert (
        reg.dispatch(request("restore_checkpoint", "3", checkpoint=r.checkpoint)).status
        == "ok"
    )
    assert f.read_bytes() == b"\xef\xbb\xbfhi\r\nthere\r\n"
    assert (
        reg.dispatch(request("restore_checkpoint", "4", checkpoint=r.checkpoint)).status
        == "denied"
    )


def test_denial_conflicts_and_undo(reg):
    def create(i):
        return reg.dispatch(request("write_file", str(i), path="new", content="text"))

    f = reg.repo.root / "new"
    reg.approve = lambda _: False
    assert create(1).status == "denied" and not f.exists()
    reg.approve = lambda _: True
    key = create(2).checkpoint
    assert key and create(3).status == "denied"
    f.write_text("mine")
    assert (
        reg.dispatch(request("restore_checkpoint", "4", checkpoint=key)).status
        == "denied"
    )
    assert f.read_text() == "mine"
    f.write_text("text")
    assert (
        reg.dispatch(request("restore_checkpoint", "5", checkpoint=key)).status == "ok"
    )
    assert not f.exists()

    def race(_):
        f.write_text("user")
        return True

    reg.approve = race
    assert create(6).status == "denied" and f.read_text() == "user"


def test_ambiguous_and_sensitive(reg):
    (reg.repo.root / "x").write_bytes(b"aa")
    assert (
        reg.dispatch(
            request("edit_file", path="x", old="a", new="b", expected=digest(b"aa"))
        ).status
        == "denied"
    )
    assert (
        reg.dispatch(
            request("write_file", "2", path="y", content="password=example")
        ).status
        == "denied"
    )
    assert len(schemas(BUILD)) == len(BUILD)


def test_overlapping_edits_and_ignore_policy(reg):
    (reg.repo.root / "code").write_bytes(b"aaa")
    assert (
        reg.dispatch(
            request(
                "edit_file", path="code", old="aa", new="b", expected=digest(b"aaa")
            )
        ).status
        == "denied"
    )
    assert (
        reg.dispatch(
            request("write_file", "2", path=".gitignore", content="ignored")
        ).status
        == "denied"
    )
    assert (reg.repo.root / "code").read_bytes() == b"aaa"


def test_git_readonly(reg):
    root = reg.repo.root
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    f = root / "test.txt"
    f.write_bytes(b"old\n")
    subprocess.run(["git", "add", "test.txt"], cwd=root, check=True)
    f.write_bytes(b"new\n")
    assert "test.txt" in reg.dispatch(request("git_status")).output
    assert "+new" in reg.dispatch(request("git_diff", "2")).output
    with (root / ".git/config").open("a") as s:
        s.write('\n[filter "danger"]\n')
    assert reg.dispatch(request("git_diff", "3")).status == "denied"


@pytest.mark.parametrize(
    "raw,issue",
    [
        (request("write_file", path="x", content="", expected=None), "omit 'expected'"),
        (request("run_tests", timeout=None), "omit 'timeout'"),
        (request("run_command", argv=[False]), "each item in 'argv' must be a string"),
        (request("edit_file", path="a", old="x"), "required field 'new' is missing"),
        (request("git_diff", sentinel=True), "Allowed fields: none"),
        (request("update_plan", step=1, status="sentinel"), "active, done, blocked"),
        (request("restore_checkpoint", checkpoint="sentinel"), "invalid format"),
    ],
)
def test_argument_failure_precedes_approval_and_never_echoes_input(reg, raw, issue):
    reg.approve = lambda _: pytest.fail("Invalid arguments reached approval")
    result = reg.dispatch(raw)
    assert result.status == "denied" and result.name == "invalid" and not reg.seen
    assert issue in result.output and "sentinel" not in result.output
    assert not list(reg.repo.root.iterdir())
