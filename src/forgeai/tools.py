"""The controller can propose; the registry and policy decide."""

import json
import re
import time
from dataclasses import dataclass
from importlib.util import find_spec
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import changes, terminal
from .config import Blocked, Failure, clean
from .workspace import CAP, digest


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Call(Strict):
    id: str = Field(pattern="^[a-zA-Z0-9_-]{1,80}$")
    name: str = Field(pattern="^[a-z_]{1,32}$")
    args: dict


class ListFiles(Strict):
    directory: str = "."
    limit: int = Field(40, ge=1, le=150)


class Read(Strict):
    path: str
    start: int = Field(1, ge=1, le=100000)
    count: int = Field(60, ge=1, le=500)


class Search(Strict):
    query: str = Field(min_length=1, max_length=200)
    glob: str = Field("*", min_length=1, max_length=120)
    scope: str = Field(".", min_length=1, max_length=512)
    case_sensitive: bool = True
    limit: int = Field(20, ge=1, le=100)


class Write(Strict):
    path: str
    content: str = Field(max_length=CAP)
    expected: str | None = Field(None, pattern="^[a-f0-9]{64}$")


class Edit(Strict):
    path: str
    old: str = Field(min_length=1, max_length=CAP)
    new: str = Field(max_length=CAP)
    expected: str | None = Field(None, pattern="^[a-f0-9]{64}$")


class Command(Strict):
    argv: list[str] = Field(min_length=1, max_length=40)
    cwd: str = "."
    timeout: int | None = Field(None, ge=1, le=300)


class Tests(Command):
    argv: list[str] = Field(default_factory=list, max_length=40)


class Restore(Strict):
    checkpoint: str = Field(pattern="^[a-f0-9]{32}$")


class Update(Strict):
    step: int = Field(ge=1, le=8)
    status: Literal["active", "done", "blocked"]


READ = {
    "list_files": ListFiles,
    "read_file": Read,
    "search_code": Search,
    "git_status": Strict,
    "git_diff": Strict,
}
BUILD = {
    "write_file": Write,
    "edit_file": Edit,
    "run_tests": Tests,
    "run_command": Command,
    "restore_checkpoint": Restore,
    "update_plan": Update,
}
TOOL_DESCRIPTIONS = {
    "list_files": "List workspace files. Optional directory (default .), limit 1-150.",
    "read_file": (
        "Read one file. Supply path as a workspace-relative string. "
        "Omit start (1-100000) and count (1-500) unless a line range is needed."
    ),
    "search_code": (
        "Find literal query (not regex), case_sensitive=true. Omit optional fields "
        "for project-wide search. scope: relative file or directory. glob: path "
        "wildcard filter. limit: 1-100. Returns path:line: text."
    ),
    "git_status": "Show Git status. No arguments.",
    "git_diff": "Show Git diff. No arguments.",
    "write_file": "New file: path and complete content only. Overwrite requires expected (exact SHA256 from read_file).",
    "edit_file": "Replace unique exact old with new at path. Omit expected after read_file; never guess a hash.",
    "run_tests": "Propose tests. Omit argv to discover. Optional cwd, timeout 1-300 s.",
    "run_command": "Propose argv without a shell. Optional cwd, timeout 1-300 s.",
    "restore_checkpoint": "Propose restoring one file by 32-digit hex checkpoint ID.",
    "update_plan": "Report status of one approved step (1-8).",
}


def _parameters(cls):
    """Advertise concrete optional types; omit unused options on the wire."""
    data = cls.model_json_schema()
    data.pop("title", None)
    for prop in data["properties"].values():
        prop.pop("title", None)
        # The locked SDK drops anyOf, including the type and bounds inside
        # optional expected/timeout. Only unwrap a single type plus null.
        options = prop.get("anyOf", [])
        if len(options) == 2 and options[1] == {"type": "null"}:
            prop.pop("anyOf")
            prop.pop("default", None)
            prop.update(options[0])
    return data


def schemas(names, *, focused=False, replacement=False):
    # Project the minimum useful contract; never modify received arguments.
    # parse() and dispatch still enforce the complete schema and policy.
    tools = []
    for name in names:
        params = _parameters((READ | BUILD)[name])
        description = TOOL_DESCRIPTIONS[name]
        if replacement and name == "write_file":
            params["required"] = ["path", "content", "expected"]
            description = "Replace the complete small file using its exact observed SHA-256 as expected."
        elif focused and name in {"edit_file", "write_file", "search_code"}:
            params["properties"] = {
                field: params["properties"][field] for field in params["required"]
            }
            description = {
                "edit_file": "Use path, unique exact old text and new replacement only. Bound to the last read.",
                "write_file": "Create a new file. Only path and complete content, no fences or extra code. End Python files with a newline.",
                "search_code": "Exact case-sensitive project-wide literal. Only query; preserve punctuation. Returns path:line: text.",
            }[name]
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": params,
                },
            }
        )
    return tools


@dataclass
class Result:
    id: str
    name: str
    status: str
    output: str = ""
    exit_code: int | None = None
    path: str | None = None
    checkpoint: str | None = None
    tests_passed: int = 0
    duration: float = 0


class InvalidArguments(Blocked):
    """Only a recognized tool with a malformed argument object is repairable."""


def _arguments_issue(cls, exc):
    """Use only known field names and schema constraints, never model input."""
    fields = _parameters(cls)["properties"]
    issues = []
    for error in exc.errors(include_input=False, include_url=False)[:4]:
        loc = error["loc"]
        if not loc or loc[0] not in fields:
            issue = "unexpected field"
        else:
            name = loc[0]
            label = f"'{name}'" if len(loc) == 1 else f"each item in '{name}'"
            kind = error["type"]
            bounds = error.get("ctx", {})
            if kind == "missing":
                issue = f"required field {label} is missing"
            elif kind == "greater_than_equal":
                issue = f"{label} must be at least {bounds['ge']}"
            elif kind == "less_than_equal":
                issue = f"{label} must be at most {bounds['le']}"
            elif kind in {"string_too_short", "too_short"}:
                issue = f"{label} needs length >= {bounds['min_length']}"
            elif kind in {"string_too_long", "too_long"}:
                issue = f"{label} needs length <= {bounds['max_length']}"
            elif kind == "literal_error":
                issue = f"{label} must be one of " + ", ".join(fields[name]["enum"])
            elif kind == "string_pattern_mismatch":
                issue = f"{label} has an invalid format"
                if name == "expected":
                    issue += "; omit for creation or after reading for edit, otherwise copy the exact 64 lowercase hex digest"
            else:
                expected = {
                    "string_type": "a string",
                    "int_type": "an integer",
                    "list_type": "a list",
                    "bool_type": "a boolean",
                }.get(kind, "valid for its schema")
                issue = f"{label} must be {expected}"
        if issue not in issues:
            issues.append(issue)
    allowed = ", ".join(fields) or "none"
    return f"Invalid tool arguments: {'; '.join(issues)}. Allowed fields: {allowed}."


def parse(raw):
    try:
        call = Call.model_validate(raw)
    except ValidationError:
        raise Blocked("Invalid tool request.") from None
    cls = (READ | BUILD).get(call.name)
    if not cls:
        raise Blocked("Unknown tool.")
    try:
        args = cls.model_validate(call.args)
    except ValidationError as exc:
        raise InvalidArguments(_arguments_issue(cls, exc)) from None
    # None is an internal default for omitted expected/timeout. An explicit
    # null must not silently select a fallback hash or timeout.
    for name in ("expected", "timeout"):
        if name in call.args and call.args[name] is None:
            raise InvalidArguments(
                f"Invalid tool arguments: omit '{name}' instead of supplying null."
            )
    return call, args


def discover(repo, cwd):
    tests = [
        n
        for n in repo.files(cwd)
        if n.endswith(".py")
        and (n.split("/")[-1].startswith("test") or n.endswith("_test.py"))
    ]
    if not tests:
        raise Failure("No Python tests discovered. Ask for a verification fixture.")
    if all(b"unittest" in repo.read(n) for n in tests[:10]):
        subdir = (
            ["-s", "tests"]
            if all(n.startswith("tests/") for n in tests) and cwd == "."
            else []
        )
        return ["python", "-m", "unittest", "discover", *subdir]
    if find_spec("pytest") is None:
        return ["pytest", "-q"]
    return ["python", "-m", "pytest", "-q"]


def passed_count(output):
    matches = re.findall(r"\b(\d{1,8}) passed\b", output)
    if matches:
        return int(matches[-1])
    ran = re.search(r"Ran (\d{1,8}) tests? in ", output)
    if ran and re.search(r"^OK\b", output, re.MULTILINE):
        skipped = re.search(r"skipped=(\d{1,8})", output)
        return max(0, int(ran[1]) - (int(skipped[1]) if skipped else 0))
    return 0


def is_test(argv):
    return argv[0] == "pytest" or (
        argv[0] in ("python", "python3")
        and argv[1:3] in (["-m", "pytest"], ["-m", "unittest"])
    )


class Registry:
    def __init__(
        self,
        repo,
        settings,
        store=None,
        mode="ask",
        approve=lambda action: False,
        cancelled=lambda: False,
        notify=lambda message: None,
    ):
        self.repo, self.settings, self.store = repo, settings, store
        self.mode, self.approve, self.cancelled = mode, approve, cancelled
        self.notify = notify
        self.plan = []
        self.seen = set()
        self.hashes = {}
        self.applied = {}
        self.originals = {}

    def authorize_plan(self, steps):
        if (
            self.mode != "build"
            or not self.store
            or not 1 <= len(steps) <= 8
            or self.plan
        ):
            raise Blocked("Build needs a fresh bounded plan.")
        if not self.confirm("Plan:\n" + json.dumps(steps, ensure_ascii=True)):
            raise Blocked("Plan declined.")
        self.plan = ["pending"] * len(steps)

    def confirm(self, proposal):
        if self.cancelled():
            raise KeyboardInterrupt
        approved = self.approve(proposal) is True
        if self.cancelled():
            raise KeyboardInterrupt
        return approved

    def validate(self, raw):
        call, args = parse(raw)
        if call.id in self.seen:
            raise Blocked("Duplicate call.")
        if call.name in BUILD and (self.mode != "build" or not self.plan):
            raise Blocked("Read-only mode or no approved plan.")
        return call, args

    def dispatch(self, raw):
        start = time.monotonic()
        try:
            call, args = self.validate(raw)
        except Blocked as exc:
            return Result("invalid", "invalid", "denied", str(exc))
        self.seen.add(call.id)
        result = Result(call.id, call.name, "ok")
        if self.store:
            self.store.event("request", {"name": call.name}, call.id)
        deferred = {
            "write_file",
            "edit_file",
            "restore_checkpoint",
            "run_command",
            "run_tests",
        }
        try:
            if self.cancelled():
                raise KeyboardInterrupt
            if call.name not in deferred:
                self.notify(f"Running: {call.name}")
            self._perform(args, result)
        except Blocked as exc:
            result.status, result.output = "denied", str(exc)
        except Failure as exc:
            result.status, result.output = "error", str(exc)
        except OSError:
            result.status, result.output = (
                "denied" if call.name in BUILD else "error",
                "Filesystem or process error. Check workspace permissions.",
            )
        result.duration = round(time.monotonic() - start, 3)
        result.output = clean(result.output)
        if len(result.output) > terminal.OUTPUT_LIMIT:
            result.output = (
                result.output[: terminal.OUTPUT_LIMIT - 20] + "\n[truncated]"
            )
        if self.store:
            self.store.event(
                "result", {k: v for k, v in vars(result).items() if k != "output"}
            )
        return result

    def check_changes(self, *, syntax=False):
        """Verify the last approved bytes, including during a command approval pause."""
        for path, expected in self.applied.items():
            if self.cancelled():
                raise KeyboardInterrupt
            data = changes.current(self.repo, path)
            if digest(data) != expected:
                raise Blocked("File changed since approval; review before continuing.")
            if syntax:
                changes.check_syntax(path, data)
        if len(self.applied) > 1:
            changes.check_interfaces(self.repo, self.applied, set(self.applied))

    def _perform(self, a, r):
        repo = self.repo
        if isinstance(a, ListFiles):
            r.output = "\n".join(repo.files(a.directory, a.limit))
        elif isinstance(a, Read):
            r.output = repo.page(a.path, a.start, a.count)
            if "sha256=" in r.output.splitlines()[0]:
                self.hashes[a.path] = r.output.splitlines()[0].rsplit("=", 1)[1]
        elif isinstance(a, Search):
            hits = repo.search(
                a.query, a.glob, a.limit, scope=a.scope, case_sensitive=a.case_sensitive
            )
            r.output = "\n".join(hits) or "No literal matches in searched files."
            if repo.truncated:
                r.output += "\n[search limited; more matches may exist]"
        elif isinstance(a, (Write, Edit)):
            edit = isinstance(a, Edit)
            expected = a.expected or (self.hashes.get(a.path) if edit else None)

            def confirm_write(action):
                approved = self.confirm(action)
                if approved:
                    self.notify(f"Running: {r.name}")
                return approved

            r.checkpoint = changes.change(
                repo,
                self.store,
                a.path,
                expected,
                a.new if edit else a.content,
                confirm_write,
                a.old if edit else None,
            )
            r.path = a.path
            self.hashes.pop(a.path, None)
            checkpoint = self.store.checkpoint(r.checkpoint)
            self.originals.setdefault(a.path, checkpoint["before_hash"])
            self.applied[a.path] = checkpoint["after_hash"]
            r.output = f"Changed {a.path}. Checkpoint {r.checkpoint}"
        elif isinstance(a, Restore):

            def confirm_restore(action):
                approved = self.confirm(action)
                if approved:
                    self.notify(f"Running: {r.name}")
                return approved

            restored = self.store.checkpoint(a.checkpoint)["before_hash"]
            r.path = changes.undo(repo, self.store, a.checkpoint, confirm_restore)
            self.hashes.pop(r.path, None)
            self.applied[r.path] = restored
            r.output = f"Restored {r.path}"
        elif isinstance(a, Update):
            if a.step > len(self.plan):
                raise Blocked("Unknown step.")
            self.plan[a.step - 1] = a.status
            self.store.event("step", a.model_dump())
            r.output = f"Step {a.step}: {a.status} (reported, not verification)."
        elif isinstance(a, Command):
            self.check_changes(syntax=isinstance(a, Tests))
            argv = a.argv or discover(repo, a.cwd)
            timeout = a.timeout or self.settings.command_timeout
            if timeout > self.settings.command_timeout or (
                isinstance(a, Tests) and not is_test(argv)
            ):
                raise Blocked("Invalid test runner or timeout.")
            vector, directory, script_hash = terminal.validate(repo, argv, a.cwd)
            proposal = json.dumps(
                {
                    "argv": vector,
                    "cwd": str(directory),
                    "timeout": timeout,
                    "script_sha256": script_hash,
                }
            )
            if not self.confirm(
                "Runs with your privileges; may access outside files and network.\n"
                + proposal
            ):
                raise Blocked("Command declined.")
            if (vector, directory, script_hash) != terminal.validate(repo, argv, a.cwd):
                raise Blocked("Command changed.")
            self.check_changes()
            self.notify(f"Running: {r.name}")
            p = terminal.execute(vector, directory, timeout, self.cancelled)
            r.status, r.exit_code, r.output = p.status, p.exit_code, p.output
            if isinstance(a, Tests):
                r.tests_passed = passed_count(p.output)
                if r.status == "ok" and not r.tests_passed:
                    r.status = "error"
                    r.output += "\nNo passing tests observed."
        else:
            p = terminal.git(repo, r.name == "git_diff")
            r.status, r.exit_code, r.output = p.status, p.exit_code, p.output
        if isinstance(a, (Search, ListFiles)) and repo.truncated:
            r.output += "\n[scan truncated]"
