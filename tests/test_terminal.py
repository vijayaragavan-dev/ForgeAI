import time

import pytest
from conftest import request


@pytest.mark.parametrize(
    "argv",
    [
        ["cmd", "/c", "echo"],
        ["sudo"],
        ["evil.cmd"],
        ["bash"],
        ["python", "-c", "pass"],
        ["python", "-m", "pip"],
        ["python", "../x.py"],
        ["python", "a.py", ".env"],
        ["ruff", "check", "--fix"],
        ["python", "-m", "pytest", "--basetemp=../cache"],
        ["pytest", "--collect-only"],
        ["pytest", "--junitxml=out.xml"],
        ["ruff", "check", "--extend-exclude=../tests"],
    ],
)
def test_block(reg, argv):
    assert reg.dispatch(request("run_command", argv=argv)).status == "denied"


def test_frozen_runtime_requires_external_python(repo, monkeypatch):
    from forgeai import terminal

    monkeypatch.setattr(terminal.sys, "frozen", True, raising=False)
    monkeypatch.setenv("PATH", str(repo.root))
    with pytest.raises(terminal.Failure, match="Missing external executable"):
        terminal.executable("python", repo.root)


def test_command(reg, monkeypatch):
    monkeypatch.setenv("PRIVATE_TEST_VAR", "present")
    f = reg.repo.root / "example.py"
    f.write_text(
        "import os\nprint(os.getenv('PRIVATE_TEST_VAR'))\nprint('x'*70000)\nraise SystemExit(7)"
    )
    reg.approve = lambda action: False
    assert (
        reg.dispatch(request("run_command", argv=["python", "example.py"])).status
        == "denied"
    )
    reg.approve = lambda action: "example.py" in action
    r = reg.dispatch(request("run_command", "2", argv=["python", "example.py"]))
    assert (
        r.exit_code == 7
        and r.output.startswith("None")
        and r.output.endswith("[truncated]")
    )
    assert len(r.output) <= 32768
    assert (
        reg.dispatch(
            request("run_command", "3", argv=["python", "example.py"], cwd="..")
        ).status
        == "denied"
    )


def test_timeout_cancel(reg):
    (reg.repo.root / "pause.py").write_text("import time\ntime.sleep(10)")
    assert (
        reg.dispatch(
            request("run_command", argv=["python", "pause.py"], timeout=1)
        ).status
        == "timeout"
    )
    start = time.monotonic()
    reg.cancelled = lambda: time.monotonic() - start > 0.25
    with pytest.raises(KeyboardInterrupt):
        reg.dispatch(request("run_command", "2", argv=["python", "pause.py"]))
    assert time.monotonic() - start < 5


def test_script_swap_during_approval(reg):
    f = reg.repo.root / "demo.py"
    f.write_text("print(1)")

    def approve(action):
        assert "script_sha256" in action
        f.write_text("print(2)")
        return True

    reg.approve = approve
    assert (
        reg.dispatch(request("run_command", argv=["python", "demo.py"])).status
        == "denied"
    )
