"""Small routing and planning hints derived only from the original request."""

import re
from dataclasses import dataclass
from itertools import pairwise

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


@dataclass(frozen=True)
class LiteralSearch:
    query: str
    case_sensitive: bool
    whole_project: bool
    paths_only: bool


def literal_search(task):
    """Bind only an explicit, single literal. Never translate regex or paths."""
    if re.search(r"\b(?:regex|regexp|regular expression)\b", task, re.IGNORECASE):
        return None
    matches = list(
        re.finditer(
            r"""\bliteral(?: string)?\s+(?:([`'"])([^\r\n]+?)\1|([\w-]+)(?=\s|$))""",
            task,
            re.IGNORECASE,
        )
    )
    if len(matches) != 1:
        return None
    match = matches[0]
    query = match[2] or match[3]
    suffix = task[match.end() :]
    if (
        match[3]
        and suffix.strip()
        and not re.match(r"\s+(?:in|using|via|with)\b", suffix, re.IGNORECASE)
    ):
        return None
    if len(query) > 200 or re.match(r"\s*(?:,|and\b|or\b)", suffix, re.IGNORECASE):
        return None
    modifiers = task[: match.start()] + suffix
    insensitive = bool(
        re.search(
            r"\b(?:ignore case|case[- ]insensitive(?:ly)?|regardless of case)\b",
            modifiers,
            re.IGNORECASE,
        )
    )
    project = bool(
        re.search(
            r"\b(?:project|repository|workspace|repo)\b", modifiers, re.IGNORECASE
        )
    )
    scoped = bool(
        re.search(
            r"[/\\*]|\b(?:scope|glob|under|within|directory|folder|limit|only in|files? named)\b"
            r"|\bin\s+(?!(?:(?:this|the|my|our)\s+)?(?:project|repository|repo|workspace)\b)",
            modifiers,
            re.IGNORECASE,
        )
        or FILE.search(modifiers)
    )
    paths_only = bool(
        re.search(
            r"\b(?:(?:file ?name|(?:file )?path)s? only|only (?:the )?(?:matching )?(?:file ?name|(?:file )?path)s?)\b",
            modifiers,
            re.IGNORECASE,
        )
    )
    return LiteralSearch(query, not insensitive, project and not scoped, paths_only)


@dataclass(frozen=True)
class PlanConstraints:
    count: int | None
    edges: tuple[tuple[str, str], ...]
    check: str

    def hint(self):
        parts = []
        if self.count:
            parts.append(f"Exactly {self.count} nonblank steps.")
        for first, second in self.edges:
            parts.append(f"Name {first} before {second} in separate steps.")
        if self.check:
            parts.append("End by verifying this requested result: " + self.check)
        return " ".join(parts)

    def issue(self, steps):
        if self.count and len(steps) != self.count:
            return f"Use exactly {self.count} nonblank steps."
        positions = [set(FILE.findall(s)) for s in steps]
        for first, second in self.edges:
            a = next((i for i, files in enumerate(positions) if first in files), None)
            b = next((i for i, files in enumerate(positions) if second in files), None)
            if a is None or b is None or a >= b:
                return (
                    "Name each prerequisite in its own step before its dependent file."
                )
        if self.check and (
            not re.search(
                r"\b(?:test|check|confirm|assert|verify|validate)\b",
                steps[-1],
                re.IGNORECASE,
            )
            or not re.search(
                r"(?<![\w.])" + re.escape(self.check) + r"(?!\w|\.\d)", steps[-1]
            )
        ):
            return "End with a check that includes the requested observable result."
        return ""


def plan_constraints(task):
    """Recognize explicit order, count and verification requests, not inferred edits."""
    words = ["one", "two", "three", "four", "five", "six", "seven", "eight"]
    count = re.search(
        r"\b([1-8]|" + "|".join(words) + r") (?:ordered )?steps?\b", task.lower()
    )
    number = None
    if count:
        number = int(count[1]) if count[1].isdigit() else words.index(count[1]) + 1
    files = list(FILE.finditer(task))
    edges = []
    for a, b in pairwise(files):
        link = task[a.end() : b.start()]
        if re.fullmatch(
            r"\s+(?:depends on|requires|imports from|after)\s+", link, re.IGNORECASE
        ):
            edges.append((b[0], a[0]))
        elif re.fullmatch(
            r"\s*,?\s*(?:then|before|must precede)\s+(?:[\w-]+ +){0,5}",
            link,
            re.IGNORECASE,
        ):
            edges.append((a[0], b[0]))
    # Fail closed on contradictory prerequisites rather than inventing an order.
    pending = set(edges)
    if len(pending) > 28:
        raise ValueError("Too many prerequisites for an eight-step plan.")
    while pending:
        children = {b for _, b in pending}
        rest = {(a, b) for a, b in pending if a in children}
        if rest == pending:
            raise ValueError("Circular prerequisites. Clarify the file order.")
        pending = rest
    check = re.search(
        r"\b(?:verify|confirm|assert|check)\b[^\n;]{0,60}?\b(?:is|equals|returns?|prints?)\s+(-?\d+(?:\.\d+)?)(?!\w|\.\d)",
        task,
        re.IGNORECASE,
    )
    return PlanConstraints(
        number, tuple(dict.fromkeys(edges)), check[1] if check else ""
    )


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
