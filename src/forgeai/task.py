"""Small routing and planning hints derived only from the original request."""

import re
from dataclasses import dataclass

FILE = re.compile(r"(?<![\w./\\:-])[\w/-]+\.(?:py|txt|md|toml|json)\b")
PROJECT = re.compile(
    r"\b(?:this|our|my|current|the)\s+(?:code|app|project|repo\w*|workspace|"
    r"package|module|implementation|tests?|files?|changes?|branch|build)\b"
    r"|\b(?:here|codebase|workspace|readme|git status|git diff|tracked|"
    r"failing|defined|usages?|callers?)\b"
    r"|\b(?:list|inspect|find|locate|search|show|review|read)\b.*"
    r"\b(?:files?|directories|folder|source|changes?|tests?|project|repo\w*)\b"
    r"|\b(?:where|find|locate|trace|which|explain|inspect)\b.*(?:\b\w+_\w+\b|\b\w+\(\))",
    re.IGNORECASE | re.DOTALL,
)
EDIT = re.compile(
    r"\b(?:create|write|edit|fix|refactor|change|update|implement|modify|add)"
    r"\s+(?:the\s+)?[`'\"]?$",
    re.IGNORECASE,
)
NO_TEST_EDITS = re.compile(
    r"\b(?:(?:do not|don't|never|without)\s+(?:chang|modif|edit|touch|weaken)\w*"
    r"\s+(?:the\s+)?tests?|keep (?:the )?tests? unchanged|preserve (?:the )?tests?)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class TaskBrief:
    scope: str
    complexity: str
    files: tuple[str, ...]
    required: tuple[str, ...]
    preserve_tests: bool

    def planning_hint(self) -> str:
        hints = [f"Scope: {self.complexity}."]
        if self.files:
            hints.append("Referenced files: " + ", ".join(self.files[:8]) + ".")
        if self.preserve_tests:
            hints.append("Leave tests unchanged.")
        return " ".join(hints)


def requested_reads(task: str, available) -> tuple[str, ...]:
    """Focus an explicit read request, not a question about how tools work."""
    if re.search(
        r"^\s*how (?:do I|can I|to)\b|\b(?:do not|don't|without|never)\s+(?:call|use|using|run)\b",
        task,
        re.IGNORECASE,
    ):
        return ()
    return tuple(
        name
        for name in available
        if re.search(
            rf"\b(?:use|using|call|via|run)\s+(?:(?:a|the|one|only)\s+)*\x60?{re.escape(name)}\b",
            task,
            re.IGNORECASE,
        )
    )


def understand(task: str) -> TaskBrief:
    """Hints can narrow access or require evidence, never authorize an action."""
    matches = list(FILE.finditer(task))
    files = tuple(dict.fromkeys(m[0] for m in matches))
    required = tuple(
        dict.fromkeys(
            m[0]
            for m in matches
            if EDIT.search(task[max(0, m.start() - 64) : m.start()])
            and not re.search(
                r"\b(?:not|never|don't)\s+\w+\s+(?:the\s+)?[`'\"]?$",
                task[max(0, m.start() - 64) : m.start()],
                re.IGNORECASE,
            )
        )
    )
    if re.fullmatch(
        r"(?:please\s+)?(?:fix|change|edit|update|implement|do)\s+(?:this|that|it)[.!?]*",
        task.strip(),
        re.IGNORECASE,
    ):
        scope = "missing"
    elif re.search(
        r"\b(?:no (?:tool calls|tools)|(?:without|do not|don't|never) "
        r"(?:call|calling|use|using|invoke) (?:any )?tools)\b",
        task,
        re.IGNORECASE,
    ):
        scope = (
            "context"
            if files
            and re.search(r"\b(?:supplied|provided) context\b", task, re.IGNORECASE)
            else "restricted"
        )
    elif re.search(
        r"\b(?:without|do not|don't|never) (?:reading|read|inspect|scan|use|using) (?:any |the )?(?:files|repo\w*|workspace)\b",
        task,
        re.IGNORECASE,
    ):
        scope = "restricted"
    elif (
        not files
        and re.match(
            r"^(?:what (?:is|are) (?:a |an )?|how (?:do i|can i|to) |what does (?:git|python) )",
            task.strip(),
            re.IGNORECASE,
        )
        and not re.search(
            r"\b(?:this|my|our|current|the) (?:repo(?:sitory)?|project|workspace|codebase|file|branch)\b",
            task,
            re.IGNORECASE,
        )
    ):
        scope = "direct"
    elif files or PROJECT.search(task):
        scope = "project"
    elif re.fullmatch(
        r"(?:explain|inspect|review|summarize|check)[.!?]*", task.strip(), re.IGNORECASE
    ):
        scope = "unspecified"
    else:
        scope = "direct"
    if len(files) > 1:
        complexity = "multi-file"
    elif re.search(
        r"\b(?:bug|fail\w*|repair|diagnose|regression)\b", task, re.IGNORECASE
    ):
        complexity = "diagnostic"
    elif re.search(r"\b(?:then|after|before|and|depends)\b", task, re.IGNORECASE):
        complexity = "multi-step"
    else:
        complexity = "single-step"
    return TaskBrief(
        scope, complexity, files, required, bool(NO_TEST_EDITS.search(task))
    )
