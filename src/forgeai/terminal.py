"""Bounded subprocesses. Approved code runs as the user, not in a sandbox."""

import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .config import SECRET, Blocked, Failure, clean
from .workspace import sensitive

OUTPUT_LIMIT = 32768


@dataclass(frozen=True)
class Process:
    status: str
    output: str
    exit_code: int


def executable(name, root):
    if name in ("python", "python3"):
        return sys.executable
    for directory in os.get_exec_path():
        base = Path(directory)
        if not base.is_absolute() or base.resolve().is_relative_to(root):
            continue
        path = base / (name + ".exe" if os.name == "nt" else name)
        if (
            path.is_file()
            and os.access(path, os.X_OK)
            and not path.resolve().is_relative_to(root)
        ):
            return str(path.resolve())
    raise Failure(f"Missing external executable: {name}")


def validate(repo, argv, cwd):
    directory = repo.path(cwd, directory=True)
    name, *args = argv
    if name not in {"python", "python3", "pytest", "ruff"}:
        raise Blocked("Only Python scripts, pytest and Ruff are supported.")
    for arg in argv:
        if (
            not arg
            or len(arg) > 512
            or not arg.isprintable()
            or SECRET.search(arg)
            or any(c in arg for c in ":\\|;&><`$")
            or ".." in arg.split("/")
            or arg.startswith(("/", "~", "@"))
            or "=/" in arg
            or any(sensitive(p) for p in arg.split("=")[-1].split("/"))
        ):
            raise Blocked("Unsafe argument or protected path.")
    if name.startswith("python"):
        if args[:1] == ["-m"]:
            if args[1:2] not in (["pytest"], ["unittest"]):
                raise Blocked("Unsupported Python module.")
        elif args not in (["--version"], ["-V"]):
            if not args or args[0].startswith("-") or not args[0].endswith(".py"):
                raise Blocked("Use a reviewed .py script or test module.")
            repo.read((Path(cwd) / args[0]).as_posix())
    if name == "ruff" and (
        args[:1] != ["check"]
        or any(
            a.startswith(("--fix", "--output", "--config", "--unsafe", "--add-noqa"))
            for a in args
        )
    ):
        raise Blocked("Use ruff check without edits.")
    return (executable(name, repo.root), *args), directory


def kill_tree(proc):
    if os.name == "nt":
        taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
        try:
            subprocess.run(
                [str(taskkill), "/T", "/F", "/PID", str(proc.pid)],
                capture_output=True,
                timeout=4,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=5)


def execute(argv, cwd, timeout, cancelled=lambda: False):
    env = {
        k: os.environ[k]
        for k in ("SystemRoot", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL")
        if k in os.environ
    }
    env.update(
        PATH=os.pathsep.join(d for d in os.get_exec_path() if os.path.isabs(d)),
        PYTHONIOENCODING="utf-8",
        PYTHONDONTWRITEBYTECODE="1",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_OPTIONAL_LOCKS="0",
        GIT_PAGER="cat",
        GIT_ALLOW_PROTOCOL="",
        GIT_NO_LAZY_FETCH="1",
    )
    if cancelled():
        raise KeyboardInterrupt
    proc = subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=os.name != "nt",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
    )
    data = bytearray()

    def drain():
        with proc.stdout as pipe:
            while chunk := pipe.read1(8192):
                if len(data) <= OUTPUT_LIMIT:
                    data.extend(chunk[: OUTPUT_LIMIT + 1 - len(data)])

    reader = threading.Thread(target=drain, daemon=True)
    deadline = time.monotonic() + timeout
    status = "ok"
    try:
        reader.start()
        while proc.poll() is None:
            if cancelled():
                raise KeyboardInterrupt
            if time.monotonic() >= deadline:
                status = "timeout"
                kill_tree(proc)
                break
            time.sleep(0.03)
    except BaseException:
        kill_tree(proc)
        raise
    reader.join(timeout=1)
    if reader.is_alive():
        raise Blocked("Output pipe still open; check for surviving child processes.")
    if status == "ok" and proc.returncode:
        status = "error"
    out = clean(data[:OUTPUT_LIMIT].decode("utf8", "replace"))
    if len(data) > OUTPUT_LIMIT:
        out = out[: OUTPUT_LIMIT - 20] + "\n[truncated]"
    return Process(status, out, proc.returncode)


def git(repo, diff=False):
    from .config import linked

    folder = repo.root / ".git"
    if not folder.is_dir() or linked(folder):
        raise Failure("A regular Git worktree root is required.")
    config = folder / "config"
    if (
        not config.is_file()
        or linked(config)
        or config.stat().st_size > 65536
        or any(
            x in config.read_bytes().lower()
            for x in (
                b"include",
                b"filter",
                b"fsmonitor",
                b"worktree",
                b"diff ",
                b"external",
                b"hooks",
                b"submodule",
            )
        )
    ):
        raise Blocked("Unsupported repository configuration for read-only Git.")
    paths = []
    for name in repo.files(limit=200):
        try:
            repo.read(name)
            if diff:
                paths.append(name)
        except (OSError, Failure):
            continue
    if diff and not paths:
        return Process("ok", "No visible files.", 0)
    command = (
        [
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--ignore-submodules=all",
            "--",
            *paths,
        ]
        if diff
        else [
            "status",
            "--porcelain",
            "--ignore-submodules=all",
            "--untracked-files=normal",
        ]
    )
    result = execute(
        [
            executable("git", repo.root),
            "--no-pager",
            "--literal-pathspecs",
            "-c",
            "core.fsmonitor=false",
            *command,
        ],
        repo.root,
        10,
    )
    if not diff:
        visible = []
        for line in result.output.splitlines():
            try:
                repo.path(
                    line[3:].rstrip("/"), directory=line.endswith("/"), missing=True
                )
                visible.append(line)
            except (OSError, Failure):
                continue
        return Process(result.status, "\n".join(visible), result.exit_code)
    return result
