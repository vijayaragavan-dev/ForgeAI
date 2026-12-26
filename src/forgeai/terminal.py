"""Bounded subprocesses. Approved code runs as the user, not in a sandbox."""

import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .config import SECRET, Blocked, Failure, clean, linked
from .workspace import digest, sensitive

OUTPUT_LIMIT = 32768


@dataclass(frozen=True)
class Process:
    status: str
    output: str
    exit_code: int


def executable(name, root):
    if name in ("python", "python3") and not getattr(sys, "frozen", False):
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
            or any(c in arg for c in ':\\|;&><`$"')
            or ".." in arg.replace("=", "/").split("/")
            or arg.startswith(("/", "~", "@"))
            or "=/" in arg
            or any(
                sensitive(p) or p.endswith((" ", ".")) and p != "."
                for p in arg.replace("=", "/").split("/")
            )
        ):
            raise Blocked("Unsafe argument or protected path.")
    if name == "pytest" or args[:2] in (["-m", "pytest"], ["-m", "unittest"]):
        options = args if name == "pytest" else args[2:]
        for option in options:
            if option.startswith("-") and option not in (
                "-q",
                "-v",
                "-vv",
                "-s",
                "-x",
                "-k",
                "-f",
                "--failfast",
                "--disable-warnings",
                "--tb=short",
            ):
                raise Blocked("Unsupported test option.")
            if not option.startswith("-") and (
                "/" in option or (directory / option).exists()
            ):
                repo.path(
                    (Path(cwd) / option).as_posix(),
                    directory=(directory / option).is_dir(),
                )
    script_hash = None
    if name.startswith("python"):
        if args[:1] == ["-m"]:
            if args[1:2] not in (["pytest"], ["unittest"]):
                raise Blocked("Unsupported Python module.")
        elif args not in (["--version"], ["-V"]):
            if not args or args[0].startswith("-") or not args[0].endswith(".py"):
                raise Blocked("Use a reviewed .py script or test module.")
            script_hash = digest(repo.read((Path(cwd) / args[0]).as_posix()))
    if name == "ruff":
        if args[:1] != ["check"] or any(a.startswith("-") for a in args[1:]):
            raise Blocked("Use ruff check with workspace paths only.")
        for item in args[1:]:
            repo.path(
                (Path(cwd) / item).as_posix(), directory=(directory / item).is_dir()
            )
        args = ["check", "--isolated", "--no-cache", *args[1:]]
    return (executable(name, repo.root), *args), directory, script_hash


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
        # A same-size edit in the same second can otherwise reuse stale bytecode.
        PYTHONPYCACHEPREFIX=os.path.join(
            tempfile.gettempdir(), "forgeai-" + uuid4().hex
        ),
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
    folder = repo.path(".", directory=True) / ".git"
    if not os.path.lexists(folder) or linked(folder) or not folder.is_dir():
        raise Failure("A regular Git worktree root is required.")
    for name in (
        "commondir",
        "config.worktree",
        "objects/info/alternates",
        "objects/info/http-alternates",
    ):
        if os.path.lexists(folder / name):
            raise Blocked("Unsupported Git metadata.")
    for name in ("HEAD", "config", "index", "objects", "objects/info", "refs", "info"):
        item = folder / name
        if os.path.lexists(item) and (
            linked(item)
            or (not item.is_dir() and (not item.is_file() or item.stat().st_nlink != 1))
        ):
            raise Blocked("Unsafe Git metadata.")
    config = folder / "config"
    if (
        not config.is_file()
        or config.stat().st_size > 65536
        or re.search(
            rb"include|filter|fsmonitor|worktree|diff|external|hooks|submodule|attributesfile|excludesfile|alternate|promisor|partialclone|\\\r?\n",
            config.read_bytes(),
            re.IGNORECASE,
        )
    ):
        raise Blocked("Unsupported repository configuration for read-only Git.")
    paths = []
    for name in repo.files(limit=200):
        try:
            repo.read(name)
            paths.append(name)
        except (OSError, Failure):
            continue
    if not paths:
        return Process("ok", "No visible files.", 0)
    if sum(len(path) + 3 for path in paths) > 24000:
        raise Blocked("Too many Git path arguments.")
    command = (
        [
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            "--ignore-submodules=all",
            "--",
            *paths,
        ]
        if diff
        else [
            "status",
            "--porcelain",
            "--no-renames",
            "--ignore-submodules=all",
            "--untracked-files=all",
            "--",
            *paths,
        ]
    )
    result = execute(
        [
            executable("git", repo.root),
            "--no-pager",
            "--no-optional-locks",
            "--literal-pathspecs",
            "-c",
            "core.fsmonitor=false",
            "-c",
            f"core.hooksPath={os.devnull}",
            *command,
        ],
        repo.root,
        10,
    )
    if result.status != "ok":
        return Process(
            result.status, "Git could not inspect this repository.", result.exit_code
        )
    if not diff:
        visible = []
        for line in result.output.splitlines():
            if line[3:] not in paths:
                continue
            try:
                repo.path(
                    line[3:].rstrip("/"), directory=line.endswith("/"), missing=True
                )
                visible.append(line)
            except (OSError, Failure):
                continue
        result = Process(result.status, "\n".join(visible), result.exit_code)
    if repo.truncated:
        return Process(
            result.status, result.output + "\n[scan truncated]", result.exit_code
        )
    return result
