"""Small routing and planning hints derived only from the original request."""

import re
from dataclasses import dataclass, field
from decimal import Decimal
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


def _numeric(value: str) -> bool:
    return bool(re.fullmatch(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)", value))


@dataclass(frozen=True)
class FormatContract:
    uppercase: bool = False
    lowercase: bool = False
    separator: str = ""
    no_spaces: bool = False
    numeric: bool = False
    order: str = ""
    single_line: bool = False
    single_token: bool = False
    max_words: int = 0
    max_chars: int = 0

    @property
    def active(self) -> bool:
        return bool(
            self.uppercase
            or self.lowercase
            or self.separator
            or self.no_spaces
            or self.numeric
            or self.single_line
            or self.single_token
            or self.max_words
            or self.max_chars
        )

    def hint(self) -> str:
        parts = []
        if self.uppercase:
            parts.append("uppercase only")
        if self.lowercase:
            parts.append("lowercase only")
        if self.numeric:
            parts.append("numeric values only")
        if self.order:
            parts.append(self.order + " order")
        if self.separator:
            parts.append(f"separator {self.separator!r}")
        if self.no_spaces:
            parts.append("no spaces")
        if self.single_token:
            parts.append("one token with no extra text")
        elif self.single_line:
            parts.append("one plain line with no explanation")
        if self.max_words:
            parts.append(f"at most {self.max_words} words")
        if self.max_chars:
            parts.append(f"at most {self.max_chars} characters")
        return "Required output format: " + "; ".join(parts) + "." if parts else ""

    def issue(self, answer: str) -> str:
        value = answer.strip()
        if not value:
            return "Answer was empty."
        if self.single_line and ("\n" in value or "\r" in value or "```" in value):
            return "Answer must be one plain line with no Markdown or extra lines."
        if self.single_token and any(ch.isspace() for ch in value):
            return "Answer must be one token with no spaces or explanation."
        if self.uppercase and any(ch.islower() for ch in value):
            return "Answer must use uppercase letters."
        if self.lowercase and any(ch.isupper() for ch in value):
            return "Answer must use lowercase letters."
        if self.separator:
            parts = value.split(self.separator)
            if len(parts) < 2 or any(not part for part in parts):
                return f"Answer must separate values with {self.separator!r}."
            if self.numeric and any(not _numeric(part.strip()) for part in parts):
                return "Answer must contain only numeric values."
            if self.order:
                values = [Decimal(part.strip()) for part in parts]
                if values != sorted(values, reverse=self.order == "descending"):
                    return "Check the requested numeric ordering."
        elif self.numeric and not _numeric(value):
            return "Answer must be numeric only."
        if self.no_spaces and any(ch.isspace() for ch in value):
            return "Answer must not contain spaces."
        if self.max_words and len(value.split()) > self.max_words:
            return f"Answer must be at most {self.max_words} words."
        if self.max_chars and len(value) > self.max_chars:
            return f"Answer must be at most {self.max_chars} characters."
        if self.single_token:
            if (
                len(value) >= 2
                and value[0] in ('"', "'", "`")
                and value[-1] == value[0]
            ):
                return "Answer must not be wrapped in quotes or Markdown."
            if re.search(r"[.!?]\s*$", value) and not self.numeric:
                return (
                    "Answer must contain only the requested value without "
                    "sentence punctuation."
                )
        return ""


def _output_limit(task, unit):
    match = re.search(
        rf"\b(?:(under|below|less than|fewer than)|at most|no more than|up to"
        rf"|maximum(?: of)?)\s+(\d{{1,4}})\s+{unit}\b",
        task,
        re.IGNORECASE,
    )
    if match:
        return max(0, int(match[2]) - bool(match[1]))
    match = re.search(
        rf"\b(\d{{1,4}})\s+{unit}\s+(?:or fewer|or less|maximum|max)\b",
        task,
        re.IGNORECASE,
    )
    return int(match[1]) if match else 0


def format_contract(task: str) -> FormatContract:
    """Extract conservative explicit output-format constraints from the task."""
    limits = {
        "max_words": _output_limit(task, "words?"),
        "max_chars": _output_limit(task, "(?:characters?|chars?)"),
    }
    # A question about a format is not a request to use it.
    directive = re.search(
        r"\b(?:answer|reply|respond|return|output|give|print|list|write|show)\b"
        r"(?!\s+(?:does|means|is)\b)|\b(?:no explanation|one word only)\b",
        task,
        re.IGNORECASE,
    )
    if not directive:
        return FormatContract(**limits)
    output = task[directive.start() :]
    if re.search(
        r"\b(?:json|code block|poem|paragraphs?|sentences?|multiple lines)\b",
        output,
        re.IGNORECASE,
    ):
        return FormatContract(**limits)
    order = ""
    if re.search(
        r"\b(?:descending|largest to smallest|highest to lowest)\b", task, re.IGNORECASE
    ):
        order = "descending"
    elif re.search(
        r"\b(?:ascending|smallest to largest|lowest to highest)\b", task, re.IGNORECASE
    ):
        order = "ascending"
    task = output
    uppercase = bool(
        re.search(r"\b(?:uppercase|upper-case|all caps)\b", task, re.IGNORECASE)
    )
    lowercase = bool(
        re.search(r"\b(?:lowercase|lower-case|all lowercase)\b", task, re.IGNORECASE)
    )
    separator = ""
    match = re.search(
        r"\bseparated by\s+([`'\"]?)([a-z]+|[|,;:/-])\1", task, re.IGNORECASE
    )
    if match:
        token = match[2]
        mapping = {
            "comma": ",",
            "commas": ",",
            "pipe": "|",
            "pipes": "|",
            "semicolon": ";",
            "colon": ":",
            "hyphen": "-",
            "dash": "-",
        }
        if token.casefold() in mapping:
            separator = mapping[token.casefold()]
        elif len(token) == 1 and token in "|,;:-/":
            separator = token
    if not separator:
        if re.search(r"\bcomma[- ]separated\b", task, re.IGNORECASE):
            separator = ","
        elif re.search(r"\bpipe[- ]separated\b", task, re.IGNORECASE):
            separator = "|"
    no_spaces = bool(
        re.search(
            r"\b(?:no|without)\s+(?:any\s+)?(?:spaces?|whitespace)\b",
            task,
            re.IGNORECASE,
        )
    )
    numeric = bool(
        re.search(
            r"\b(?:numbers?\s+only|digits?\s+only"
            r"|only\s+(?:the\s+)?(?:numeric\s+)?(?:number|numbers|integer|digits?)"
            r"|(?:a|the)\s+(?:single\s+)?number\s+alone"
            r"|comma[- ]separated\s+numbers?"
            r"|only\s+(?:the\s+)?(?:numeric|numerical))\b",
            task,
            re.IGNORECASE,
        )
    )
    single_token = bool(
        re.search(
            r"\b(?:one|single)\s+(?:(?:lowercase|uppercase)\s+)?(?:word|token|name)\b"
            r"|\b(?:name|word|number|filename|path)\s+alone\b",
            task,
            re.IGNORECASE,
        )
    )
    bare = bool(
        re.search(
            r"\b(?:with\s+)?no\s+explanation\b"
            r"|\bwithout\s+(?:any\s+)?explanation\b"
            r"|\bdo not explain\b"
            r"|\b(?:answer|reply|respond|return|output|give)\s+(?:with\s+)?(?:only|just)\b"
            r"|\b(?:name|word|value|number|filename|path)\s+(?:alone|only)\b",
            task,
            re.IGNORECASE,
        )
    )
    single_line = bare or bool(
        re.search(
            r"\bone (?:plain )?line\b|\bsingle[- ]line\b|\bno line breaks?\b",
            task,
            re.IGNORECASE,
        )
    )
    return FormatContract(
        uppercase=uppercase and not lowercase,
        lowercase=lowercase and not uppercase,
        separator=separator,
        no_spaces=no_spaces,
        numeric=numeric,
        order=order if numeric and separator else "",
        single_line=single_line,
        single_token=single_token,
        **limits,
    )


@dataclass(frozen=True)
class TaskBrief:
    scope: str
    complexity: str
    files: tuple[str, ...]
    required: tuple[str, ...]
    preserve_tests: bool
    objective: str = ""
    requirements: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    acceptance: tuple[str, ...] = ()
    format: FormatContract = field(default_factory=FormatContract)

    def planning_hint(self) -> str:
        hints = [f"Scope: {self.complexity}."]
        if self.files:
            hints.append("Referenced files: " + ", ".join(self.files[:8]) + ".")
        if self.requirements:
            hints.append("Requirements: " + " ".join(self.requirements[:5]))
        if self.risks:
            hints.append("Risks: " + " ".join(self.risks[:4]))
        if self.acceptance:
            hints.append("Acceptance: " + " ".join(self.acceptance[:4]))
        if self.preserve_tests:
            hints.append("Leave tests unchanged.")
        if self.complexity == "multi-file":
            hints.append("Order provider changes before their callers.")
        elif self.complexity == "diagnostic":
            hints.append("Diagnose the observed failure before repairing it.")
        elif self.complexity == "multi-step":
            hints.append("Keep each step in prerequisite order.")
        else:
            hints.append("Use the fewest steps that complete the task.")
        return " ".join(hints)

    def build_hint(self) -> str:
        hints = []
        if self.files:
            hints.append("Files: " + ", ".join(self.files[:8]) + ".")
        if self.requirements:
            hints.append("Requirements: " + " ".join(self.requirements[:5]))
        if self.risks:
            hints.append("Risks: " + " ".join(self.risks[:4]))
        if self.acceptance:
            hints.append("Acceptance: " + " ".join(self.acceptance[:4]))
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


def requested_field(task: str) -> str:
    """Recognize a literal short field request, not a free-form summary."""
    match = re.search(
        r"\b(?:give|return|output|reply with|answer with)\s+(?:only|just)\s+"
        r"(?:the\s+)?(?:numeric\s+)?([\w-]+(?:[ \t]+[\w-]+){0,4})[.?!;]?(?=\s*$|[.?!;]\s)",
        task,
        re.IGNORECASE,
    )
    return match[1].casefold() if match else ""


def field_observation(source, label):
    """Bind an entire, unique key-value line. No prose or embedded directives."""
    matches = []
    for line in source.splitlines():
        key, sep, raw = line.partition(":")
        if sep and key.strip().casefold() == label:
            matches.append(raw.strip())
    if not matches:
        return None
    if len(matches) != 1:
        return ""
    match = re.fullmatch(r"([+-]?[\w-]+(?:\.[\w-]+){0,3})\.?", matches[0])
    return match[1] if match and len(match[1]) <= 80 else ""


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
    preserve_tests = bool(NO_TEST_EDITS.search(task))
    requirements, risks, acceptance = [], [], []
    contract = format_contract(task)
    if required:
        requirements.append("Change " + ", ".join(required[:8]) + ".")
        acceptance.append("Check every requested change against the final diff.")
    if preserve_tests:
        acceptance.append("Existing tests must remain intact.")
    if re.search(
        r"\b(?:refactor|preserve (?:the )?(?:API|behavior)|keep behavior)\b",
        task,
        re.IGNORECASE,
    ):
        requirements.append("Preserve observable behavior and interfaces.")
    if re.search(r"\b(?:test[s]?|verify|check|unittest|pytest)\b", task, re.IGNORECASE):
        acceptance.append("Verify the requested behavior; report observed results.")
    if len(files) > 1:
        risks.append("Check imports and callers against definitions.")
    if re.search(
        r"\b(?:empty|boundary|negative|zero|edge case)\b", task, re.IGNORECASE
    ):
        risks.append("Check boundary and ordinary inputs.")
    if complexity == "diagnostic":
        risks.append("Use failure evidence; avoid unrelated edits.")
    if contract.active and not required:
        acceptance.append(contract.hint())
    return TaskBrief(
        scope,
        complexity,
        files,
        required,
        preserve_tests,
        objective=" ".join(task.split())[:240],
        requirements=tuple(requirements),
        risks=tuple(risks),
        acceptance=tuple(acceptance),
        format=contract,
    )
