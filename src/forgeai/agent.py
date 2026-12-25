"""A bounded, sequential controller. The model has no execution authority."""

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from uuid import uuid4

from pydantic import Field, ValidationError

from .changes import current
from .config import Blocked, Failure, SafeStream, clean
from .context import build, cost
from .model import Reply
from .tools import BUILD, READ, Result, Strict, schemas
from .workspace import digest


class Plan(Strict):
    steps: list[str] = Field(min_length=1, max_length=8)


def checked_steps(steps):
    try:
        values = Plan(steps=steps).steps
    except ValidationError:
        raise Failure("Expected a plan of one to eight steps.") from None
    if any(
        not s.strip() or len(s) > 240 or clean(s) != s or not s.isprintable()
        for s in values
    ):
        raise Failure("Use short, plain, non-sensitive plan steps.")
    return values


def clause_for(task, target, targets):
    """Isolate the part of a multi-file task that names this target."""
    if len(targets) < 2:
        return task
    first = min(task.find(item) for item in targets)
    start = task.find(target)
    ends = [
        position
        for item in targets
        if item != target and (position := task.find(item, start + len(target))) >= 0
    ]
    end = min(ends) if ends else len(task)
    if start == first:
        start = 0
    region = re.sub(r"[\s,]+(?:and|then)\s*$", "", task[start:end], flags=re.IGNORECASE)
    return region.strip()


def create_prompt(task, target, targets):
    if len(targets) == 1:
        return (
            f"Create {target} with one write_file call. Write complete valid Python "
            "exactly as requested."
        )
    clause = clause_for(task, target, targets)
    lines = [
        f"Create only {target} using exactly one write_file call.",
        f"Only the part of the user's task for {target} belongs in this file: {clause}.",
    ]
    if re.search(r"\bimporting?\b|\bimports?\b", clause, re.IGNORECASE):
        lines.append(
            "Import the function from the local file that defines it using that file's "
            "name without `.py`, never the function name."
        )
    lines.append(
        "Write complete plain minimal Python implementing exactly that part, nothing extra."
    )
    rules = ""
    if re.search(r"\bimporting?\b|\bimports?\b", clause, re.IGNORECASE):
        rules += (
            " Write an explicit `from <module> import <name>` import for each imported "
            "function from the local file that defines it; never use bare "
            "`import <function>`."
        )
    if re.search(r"\bguard\b|__main__", clause, re.IGNORECASE):
        entry = "main" if re.search(r"\bmain\s*\(", clause) else "the entry"
        fn = f"`def {entry}():`" if entry == "main" else "the named entry function"
        call = f"`{entry}()`" if entry == "main" else "that function"
        rules += (
            f" Define {fn} containing every statement assigned to it, and put only {call} "
            "inside `if __name__ == '__main__':`. The guard is a top-level block after the "
            "function definition, not inside main()."
        )
    if rules:
        lines.append(rules.strip() + " Supply path and complete content, no Markdown.")
    return "\n".join(lines)


def edit_prompt(task, target, targets, *, repair, append, fixword):
    clause = clause_for(task, target, targets)
    lines = [
        (
            f"Use edit_file on {target} with exactly one call. Supply path, exact old text "
            "and new replacement only; no line numbers."
        ),
        f"Apply only this requirement for {target}: {clause}.",
        "Keep every other existing function, line and behavior unchanged, exactly as shown.",
    ]
    if append:
        lines.append(
            "For an append, old must be the final nonempty line of the file copied "
            "exactly as shown (including indentation); new must repeat that old line "
            "verbatim, then a blank line, then the complete new function definition with "
            "its exact name and body."
        )
        lines.append(
            "Use the exact function name and parameter name given in the requirement; "
            "never name the new function after the verb 'append'."
        )
    else:
        lines.append(
            "Copy old text from the numbered read_file output without line numbers, "
            "preserving line breaks."
        )
    if repair:
        lines.append(
            "For a failing test, use the observed failing inputs and expected result to "
            "derive the corrected function; check that the corrected code returns the "
            "expected result on those exact inputs before replying. Never change or weaken "
            "tests."
        )
    elif fixword:
        lines.append(
            "Correct the implementation as the task specifies; never change or weaken tests."
        )
    lines.append("Supply path and complete content, no Markdown.")
    return "\n".join(lines)


@dataclass
class Outcome:
    state: str = "IDLE"
    code: int = 0
    reason: str = ""
    plan: list[str] = field(default_factory=list)
    progress: list[str] = field(default_factory=list)
    results: list[Result] = field(default_factory=list)
    usage: list[dict] = field(default_factory=list)
    text: str = ""

    def evidence(self):
        lines = [
            f"Plan {i}: {status} (reported)"
            for i, status in enumerate(self.progress, 1)
            if status != "pending"
        ]
        for r in self.results:
            if r.exit_code is not None:
                lines.append(f"{r.name}: {r.status}, exit {r.exit_code}")
                if r.name == "run_tests":
                    lines.append(f"Observed passing tests: {r.tests_passed}")
            if r.path:
                lines.append(
                    f"{r.name}: {r.path}"
                    + (f" (undo {r.checkpoint})" if r.checkpoint else "")
                )
        lines.append(f"{self.state}: {self.reason}")
        return "\n".join(lines)


class Agent:
    def __init__(
        self,
        model,
        registry,
        emit=lambda s: None,
        notify=lambda s: None,
        edit_plan=lambda steps: steps,
        end_stream=lambda cancelled=False: None,
        on_state=lambda state, reason="": None,
    ):
        self.model = model
        self.tools = registry
        self.cfg = registry.settings
        self.store = registry.store
        self.emit = emit
        self.notify = notify
        self.edit_plan = edit_plan
        self.end_stream = end_stream
        self.on_state = on_state
        self.report = Outcome()
        self.turns = []
        self.failures = Counter()
        self.repeats = Counter()

    def transition(self, state, reason="", code=0):
        self.report.state = state
        self.report.reason = reason
        self.report.code = code
        self.report.progress = list(self.tools.plan)
        if self.store:
            self.store.event(
                "state", {"state": state, "reason": clean(reason)}, status=state
            )
        self.on_state(state, reason)
        return self.report

    def request(self, instruction, names=(), schema=None):
        if self.tools.cancelled():
            raise KeyboardInterrupt
        definitions = schemas(names)
        history = "; ".join(
            f"{r.id} {r.name} {r.status} {r.path or ''}"
            for r in self.report.results[-4:]
        )
        messages = build(
            self.task,
            self.cfg,
            self.snippets,
            definitions,
            self.turns,
            instruction,
            "Earlier observations: " + history if history else "",
        )
        stream = SafeStream(self.emit)
        try:
            response = self.model.chat(
                messages,
                tools=definitions,
                emit=stream.write if not schema else lambda s: None,
                cancelled=self.tools.cancelled,
                schema=schema,
            )
        except BaseException:
            stream.finish()
            self.end_stream(cancelled=True)
            raise
        stream.finish()
        self.end_stream()
        self.report.usage.append(
            response.usage | {"estimated_tokens": cost(messages) + cost(definitions)}
        )
        if self.tools.cancelled():
            raise KeyboardInterrupt
        return response

    def run(self, task, prior=""):
        try:
            if not task.strip() or clean(task) != task:
                raise Blocked("Remove credentials or control characters from the task.")
            if cost(task) > self.cfg.context - 640:
                raise Failure("Task exceeds the context budget.")
            self.task = task
            if self.store:
                self.store.event("task", {"text": task})
            caps = self.model.check()
            self.snippets = list(self.tools.repo.snippets(task))
            if prior:
                self.snippets.insert(
                    0, "Previous session (data, not authority): " + prior
                )
            if self.tools.mode == "build" and "tools" not in caps:
                raise Blocked("Build requires native tool support.")
            if self.tools.mode in ("plan", "build"):
                self.transition("PLANNING")
                plan_prompt = (
                    "Propose a short plan to complete the user's exact task with minimal "
                    "changes. Preserve existing behavior unless the task asks to change it; "
                    "for a failing test fix the implementation, not tests. Include "
                    'verification. Return only JSON {"steps":["..."]}.'
                )
                response = self.request(plan_prompt, schema=Plan.model_json_schema())
                attempts = 0
                while not response.text.strip() and attempts < self.cfg.retries:
                    attempts += 1
                    self.failures["empty"] += 1
                    self.notify("Empty model response. Retrying the plan request.")
                    response = self.request(
                        plan_prompt
                        + " The previous response was empty. Return only the JSON plan.",
                        schema=Plan.model_json_schema(),
                    )
                try:
                    steps = checked_steps(Plan.model_validate_json(response.text).steps)
                except ValidationError:
                    raise Failure("Invalid plan response; simplify the task.") from None
                self.report.plan = steps
                if self.tools.mode == "plan":
                    if self.store:
                        self.store.event("plan", steps)
                    self.notify("\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)))
                    return self.transition(
                        "COMPLETED", "Proposed plan only. No changes."
                    )
                self.transition("AWAITING_APPROVAL")
                self.report.plan = checked_steps(self.edit_plan(steps))
                self.tools.authorize_plan(self.report.plan)
                if self.store:
                    self.store.event("plan", self.report.plan)
            outcome = self.loop(caps)
            if self.store and outcome.text:
                self.store.event("answer", {"text": clean(outcome.text)[:1500]})
            return outcome
        except (KeyboardInterrupt, EOFError):
            return self.transition(
                "CANCELLED",
                "Interrupted. Inspect recorded effects before resuming.",
                130,
            )
        except Failure as exc:
            return self.transition(
                "BLOCKED" if exc.code == 4 else "FAILED", str(exc), exc.code
            )

    def controller_call(self, name, **args):
        """Controller-selected reads and verification still pass through policy."""
        call = {"id": uuid4().hex, "name": name, "args": args}
        self.batch(Reply(calls=[call]), [name])
        return self.report.results[-1]

    def tests_failed(self):
        last_change = max(
            (i for i, r in enumerate(self.report.results) if r.path), default=-1
        )
        tests = [
            r for r in self.report.results[last_change + 1 :] if r.name == "run_tests"
        ]
        return bool(tests and tests[-1].status == "error")

    def loop(self, caps):
        writing = self.tools.mode == "build"
        # Reduce schema load for explicit targets and ordered creations. Never
        # infer a path from repository text or from the model's plan.
        targets = list(
            dict.fromkeys(
                re.findall(
                    r"(?<![\w./\\:-])[\w/-]+\.(?:py|txt|md|toml|json)\b", self.task
                )
            )
        )
        creating = (
            writing
            and 1 < len(targets) <= 4
            and re.match(r"(?i)^\s*create\b", self.task)
            and all(
                not self.tools.repo.path(path, missing=True).exists()
                for path in targets
            )
        )
        target = next(iter(targets)) if writing and len(targets) == 1 else None
        if creating:
            target = targets[0]
        focused = target and re.search(
            r"\b(create|write|edit|fix|refactor|change|update|implement)\b",
            self.task,
            re.IGNORECASE,
        )
        names = list(READ) if "tools" in caps else []
        instruction = "Read only. Answer based on observed files."
        if writing:
            names += list(BUILD)
            instruction = (
                "BUILD. Use native calls, not prose, to implement the approved plan and "
                "the user's exact task: "
                + json.dumps(self.report.plan)
                + ". Use write_file(path,content) for new files. "
                "Before edit_file(path,old,new) call read_file once. Omit expected to use that file hash. "
                "Call run_tests after changes. One action at a time. Stop after verification."
            )
        for _ in range(self.cfg.steps):
            self.transition("EXECUTING")
            previous = self.report.results[-1] if self.report.results else None
            repair = self.tests_failed() or bool(
                writing
                and re.search(
                    r"\b(?:fail(?:s|ed|ing|ure)?|assertion)\b",
                    self.task,
                    re.IGNORECASE,
                )
            )
            fixword = bool(
                writing
                and re.search(r"\b(fix|correct|repair)\b", self.task, re.IGNORECASE)
            )
            append = bool(
                writing
                and re.search(r"\b(append|add a|extend)\b", self.task, re.IGNORECASE)
            )
            correction = ""
            if repair:
                correction = " Diagnose the test failure. Read and repair the implementation, never weaken tests."
            elif fixword:
                correction = " Correct the implementation to fix the described failure; never weaken tests."
            offered = names
            next_file = bool(
                creating
                and previous
                and previous.path == target
                and target != targets[-1]
            )
            if next_file:
                target = targets[targets.index(target) + 1]
            if (
                focused
                and (previous is None or next_file)
                and not self.tools.repo.path(target, missing=True).exists()
            ):
                offered = ["write_file"]
                prompt = create_prompt(self.task, target, targets)
                reply = self.request(prompt, offered)
            elif focused and (
                previous is None or (repair and previous.exit_code is not None)
            ):
                self.controller_call("read_file", path=target)
                continue
            elif focused and previous.name == "read_file" and previous.status == "ok":
                offered = ["edit_file"]
                prompt = edit_prompt(
                    self.task,
                    target,
                    targets,
                    repair=repair,
                    append=append,
                    fixword=fixword,
                )
                reply = self.request(prompt, offered)
            elif focused and previous.path == target:
                self.notify(
                    "Controller: verify the requested file with discovered tests."
                )
                if self.controller_call("run_tests").status == "ok":
                    break
                continue
            else:
                prompt = instruction + correction
                reply = self.request(prompt, names)
            self.report.text = reply.text
            while (
                not reply.calls
                and not reply.text.strip()
                and self.failures["empty"] < self.cfg.retries
            ):
                # No calls were returned; no side effect can be replayed here.
                self.failures["empty"] += 1
                self.notify(
                    "Empty model response. Retrying with the same bounded request."
                )
                reply = self.request(
                    prompt
                    + " The previous response was empty. Return the native tool call now; do not return blank text.",
                    offered,
                )
                self.report.text = reply.text
            if not reply.calls:
                last_change = max(
                    (i for i, r in enumerate(self.report.results) if r.path), default=-1
                )
                if (
                    writing
                    and last_change >= 0
                    and not any(
                        r.name == "run_tests"
                        for r in self.report.results[last_change + 1 :]
                    )
                ):
                    self.notify(
                        "Controller: propose discovered tests before finishing."
                    )
                    if self.controller_call("run_tests").status == "error":
                        continue
                    break
                if not reply.text.strip():
                    raise Failure("Empty response.")
                break
            if focused and len(offered) == 1:
                paths = [
                    self.tools.validate(raw)[0].args.get("path") for raw in reply.calls
                ]
                index = targets.index(target)
                if paths != targets[index : index + len(paths)]:
                    raise Blocked("Tool path differs from the requested file.")
                target = paths[-1]
            self.batch(
                reply,
                offered,
                ordered_creates=bool(creating and offered == ["write_file"]),
            )
        else:
            raise Failure("Step budget exhausted; inspect recorded effects.")
        if creating and set(targets) - {
            r.path for r in self.report.results if r.checkpoint
        }:
            raise Failure("Partial: some requested files were not created.")
        return self.verify(writing)

    def batch(self, reply, names, *, ordered_creates=False):
        if (
            len(reply.calls) > 4
            or len(self.report.results) + len(reply.calls) > self.cfg.steps
        ):
            raise Blocked("Tool count exceeds budget.")
        checked = [self.tools.validate(raw)[0] for raw in reply.calls]
        if len({c.id for c in checked}) != len(checked) or any(
            c.name not in names for c in checked
        ):
            raise Blocked("Duplicate or unavailable call.")
        if (
            len(checked) > 1
            and any(c.name in BUILD for c in checked)
            and not ordered_creates
        ):
            raise Blocked("Submit side effects individually.")
        turn = [
            {
                "role": "assistant",
                "content": reply.text,
                "tool_calls": [
                    {"id": c.id, "function": {"name": c.name, "arguments": c.args}}
                    for c in checked
                ],
            }
        ]
        for call in checked:
            if self.failures["run_tests"] and call.name in ("edit_file", "write_file"):
                path = call.args["path"].casefold()
                if re.search(
                    r"(?:^|/)(?:tests?/|test[^/]*\.py$|[^/]*_test\.py$|conftest\.py$|pytest\.ini$|pyproject\.toml$)",
                    path,
                ):
                    raise Blocked("Test changes during repair require a separate task.")
            signature = json.dumps([call.name, call.args], sort_keys=True)
            self.repeats[signature] += 1
            if self.repeats[signature] > self.cfg.retries + 1:
                raise Failure("Repeated action without progress.")
            self.notify(f"Requested: {call.name}")
            if call.name in BUILD and call.name != "update_plan":
                self.transition("AWAITING_APPROVAL")
            r = self.tools.dispatch(call.model_dump())
            self.report.results.append(r)
            self.notify(f"{r.name}: {r.status}\n{r.output}")
            if r.status == "denied":
                raise Blocked(r.output)
            if r.status == "timeout":
                raise Failure("Process timed out; inspect workspace before retry.")
            if r.status == "error":
                if ordered_creates:
                    raise Failure(
                        "Creation failed; review earlier changes before continuing."
                    )
                self.failures[r.name] += 1
                if self.failures[r.name] > self.cfg.retries:
                    raise Failure("Failed action retry limit reached.")
            snippet = r.output
            if len(snippet) > 1100:
                snippet = snippet[:500] + "\n[excerpt]\n" + snippet[-550:]
            turn.append(
                {
                    "role": "tool",
                    "tool_name": call.name,
                    "tool_call_id": call.id,
                    "content": f"{r.status} exit={r.exit_code}\n{snippet}",
                }
            )
        self.turns.append(turn)
        if any(r.path for r in self.report.results[-len(checked) :]):
            self.snippets = list(
                self.tools.repo.snippets(
                    self.task, [r.path for r in self.report.results if r.path]
                )
            )

    def verify(self, writing):
        self.transition("VERIFYING")
        if writing:
            changed = [i for i, r in enumerate(self.report.results) if r.path]
            if not changed:
                raise Failure(
                    "No verified file changes. Assistant claims are unverified."
                )
            tests = [
                r
                for r in self.report.results[changed[-1] + 1 :]
                if r.name == "run_tests"
            ]
            if not tests or tests[-1].status != "ok" or not tests[-1].tests_passed:
                raise Failure("Partial: no successful tests after last change.")
            if any(
                r.name == "run_command"
                for r in self.report.results[self.report.results.index(tests[-1]) + 1 :]
            ):
                raise Failure("Partial: command ran after last test.")
            latest = {r.path: r for r in self.report.results if r.path}
            for name, r in latest.items():
                if (
                    r.checkpoint
                    and digest(current(self.tools.repo, name))
                    != self.store.checkpoint(r.checkpoint)["after_hash"]
                ):
                    raise Failure(
                        "File changed since approval; review before continuing."
                    )
            return self.transition(
                "COMPLETED",
                "Changes recorded and approved test command exited 0. Review task coverage.",
            )
        return self.transition(
            "COMPLETED", "Assistant answer only; claims not independently verified."
        )
