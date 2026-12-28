"""Workspace boundary shared by discovery, context, changes and recovery."""

import ast
import fnmatch
import hashlib
import os
import re
import sys
from pathlib import Path, PureWindowsPath

from pathspec import GitIgnoreSpec

from . import config as _config
from .config import SECRET, Blocked, Failure, clean, linked
from .task import FILE

CAP = 128 * 1024

# Resolve protected locations at call time so per-user/private-state checks stay
# accurate when tests or future installers relocate local data.
PROTECTED_POSIX = (
    "/etc",
    "/usr",
    "/bin",
    "/sbin",
    "/lib",
    "/lib64",
    "/proc",
    "/sys",
    "/dev",
    "/boot",
    "/run",
    "/System",
    "/Library",
    "/Applications",
    "/private/etc",
)


def workspace_policy_issue(path) -> str | None:
    """Return a policy reason if ``path`` must not be used as a project.

    Expected existing ordinary directories have already been checked by the
    caller. Home itself, ancestors of home, filesystem roots, system
    directories and anything overlapping ForgeAI private state are refused.
    """
    resolved = Path(path).resolve()
    home = Path.home().resolve()
    if resolved == home:
        return (
            "The user home directory is not a project workspace. "
            "Choose a project folder or continue without a project."
        )
    if resolved.parent == resolved:
        return "A filesystem root is not a project workspace. Choose a project folder."
    if resolved in home.parents:
        return (
            "A parent of the user home directory is not a project workspace. "
            "Choose a project folder."
        )
    if os.name == "nt":
        bases = {
            os.environ.get(name)
            for name in (
                "SystemRoot",
                "ProgramFiles",
                "ProgramFiles(x86)",
                "ProgramData",
            )
        }
        for base in bases:
            if not base:
                continue
            try:
                protected = Path(base).resolve()
            except OSError:
                continue
            if resolved == protected or resolved.is_relative_to(protected):
                return "A protected Windows system directory cannot be a project workspace."
    else:
        for base in PROTECTED_POSIX:
            candidate = Path(base)
            if not candidate.exists():
                continue
            try:
                protected = candidate.resolve()
            except OSError:
                continue
            if resolved == protected or resolved.is_relative_to(protected):
                return "A protected system directory cannot be a project workspace."
    private_paths = [
        Path(_config.APP_DIR),
        Path(_config.DATA),
        Path(_config.USER_CONFIG),
        Path(_config.SETUP_FILE),
        Path(_config.WORKSPACES_FILE),
        Path(_config.LOGS),
        Path(_config.RUNTIME),
    ]
    install_dir = os.environ.get("FORGEAI_INSTALL_DIR")
    if install_dir and Path(install_dir).is_absolute():
        private_paths.append(Path(install_dir))
    executable_dir = getattr(sys, "executable", "")
    if getattr(sys, "frozen", False) and executable_dir:
        # Bundled application files live next to the packaged executable.
        try:
            private_paths.append(Path(executable_dir).resolve().parent)
        except OSError:
            pass
    for private in private_paths:
        try:
            private_abs = private.absolute()
            private_resolved = private_abs.resolve()
        except OSError:
            continue
        for candidate in (private_abs, private_resolved):
            if (
                resolved == candidate
                or resolved.is_relative_to(candidate)
                or candidate.is_relative_to(resolved)
            ):
                return (
                    "Private ForgeAI state and application files must stay outside "
                    "the workspace. Choose a separate project folder."
                )
    return None


def workspace_name_issue(resolved: Path) -> str | None:
    """Refuse obvious credential, VCS and dependency directories as project roots."""
    name = resolved.name.casefold()
    if not name:
        return "A filesystem root is not a project workspace. Choose a project folder."
    if name in EXCLUDE or name.startswith(".env"):
        return (
            "That folder is reserved for private configuration, dependencies or "
            "version-control metadata. Choose a separate project folder."
        )
    return None


def prepare_new_workspace(value) -> Path:
    """Validate a proposed new project folder without creating anything."""
    text = str(value).strip()
    if not text or "\x00" in text:
        raise Blocked("Enter a project folder path.")
    if text.startswith(("\\\\", "//")):
        raise Blocked("Choose an ordinary local folder on a local drive.")
    raw = Path(text).expanduser()
    if not raw.is_absolute():
        raw = Path.cwd() / raw
    if str(raw).startswith(("\\\\", "//")):
        raise Blocked("Choose an ordinary local folder on a local drive.")
    try:
        resolved = raw.resolve(strict=False)
    except OSError:
        raise Blocked("Check the project folder path and permissions.") from None
    if resolved.parent == resolved or resolved.name in ("", ".", ".."):
        raise Blocked(
            "Choose a new folder inside a drive or home directory, not a root."
        )
    if os.path.lexists(resolved):
        raise Blocked(
            "That path already exists. Choose Open an existing project or a new path."
        )
    parent = resolved.parent
    if not parent.is_dir() or linked(parent):
        raise Blocked("The parent folder must be an existing ordinary directory.")
    if not os.access(parent, os.W_OK | os.X_OK):
        raise Blocked("The parent folder is not writable.")
    issue = workspace_policy_issue(resolved) or workspace_name_issue(resolved)
    if issue:
        raise Blocked(issue)
    return resolved


EXCLUDE = {
    ".git",
    ".hg",
    ".svn",
    ".forgeai-local",
    ".forgeai",
    ".forgeai.toml",
    ".ssh",
    ".aws",
    ".kube",
    ".gnupg",
    ".docker",
    ".config",
    ".netrc",
    ".npmrc",
    ".pypirc",
    ".git-credentials",
    ".gitconfig",
    ".gitmodules",
    ".gitattributes",
    ".venv",
    "venv",
    ".tox",
    ".cache",
    "__pycache__",
    ".ruff_cache",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    "node_modules",
    ".ollama",
    "weights",
    ".secrets",
    "forgeai_master_development.md",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "config.json",
}
SUFFIXES = (
    ".pem",
    ".key",
    ".pfx",
    ".p12",
    ".jks",
    ".kdbx",
    ".der",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".bin",
    ".gguf",
    ".safetensors",
    ".exe",
    ".dll",
    ".so",
    ".pyc",
    ".log",
    ".local",
    ".pt",
    ".onnx",
)


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def sensitive(part):
    name = part.casefold()
    return (
        name in EXCLUDE
        or name.endswith(SUFFIXES)
        or (name.startswith(".env") and name != ".env.example")
        or any(
            k in name
            for k in (
                "credential",
                "secret",
                "password",
                "token",
                "api_key",
                "apikey",
                "private_key",
                ".local.",
            )
        )
    )


def text(data):
    try:
        value = data.decode("utf-8-sig")
    except UnicodeError:
        raise Blocked("Only UTF-8 text is supported.") from None
    normalized = value.replace("\r\n", "\n")
    if clean(normalized) != normalized or SECRET.search(value):
        raise Blocked("Binary or potentially sensitive content.")
    return value


def python_outline(name: str, source: str) -> tuple[str, list[str]]:
    """Bounded static hints, never import a workspace module or follow a search path."""
    if not name.endswith(".py"):
        return "", []
    try:
        body = ast.parse(source).body
    except (SyntaxError, ValueError, RecursionError):
        return "", []
    symbols = []
    dependencies = []
    parent = Path(name).parent
    for node in body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append(f"{node.name}:{node.lineno}")
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            relative = isinstance(node, ast.ImportFrom) and node.level
            if relative and node.level > len(parent.parts) + 1:
                continue
            base = (
                Path(*parent.parts[: len(parent.parts) + 1 - node.level])
                if relative
                else Path()
            )
            modules = (
                [node.module]
                if isinstance(node, ast.ImportFrom) and node.module
                else [alias.name for alias in node.names[:4]]
            )
            for module in modules:
                if module == "*":
                    continue
                path = base.joinpath(*module.split("."))
                dependencies.extend(
                    [
                        path.with_suffix(".py").as_posix(),
                        (path / "__init__.py").as_posix(),
                    ]
                )
        if len(dependencies) >= 16 and len(symbols) >= 16:
            break
    return ", ".join(symbols)[:200], list(dict.fromkeys(dependencies))[:16]


class Workspace:
    def __init__(self, root):
        if str(root).startswith(("\\\\", "//")):
            raise Blocked("Choose an ordinary workspace directory.")
        root = Path(root).absolute()
        if str(root).startswith(("\\\\", "//")):
            raise Blocked("Choose an ordinary workspace directory.")
        if not os.path.lexists(root):
            raise Blocked("Workspace directory not found.")
        if linked(root):
            raise Blocked("Choose an ordinary workspace directory.")
        if not root.is_dir():
            raise Blocked("Choose an ordinary workspace directory.")
        try:
            resolved = root.resolve(strict=True)
        except OSError:
            raise Blocked("Check workspace permissions and path.") from None
        issue = workspace_policy_issue(resolved) or workspace_name_issue(resolved)
        if issue:
            raise Blocked(issue)
        if not os.access(resolved, os.R_OK | os.X_OK):
            raise Blocked("Workspace directory is not readable.")
        try:
            with os.scandir(resolved):
                pass
        except OSError:
            raise Blocked("Workspace directory is not readable.") from None
        self.root = resolved
        self.identity = self.root.stat()
        self.ignores = {}
        self.cache = {}
        self.truncated = False

    def _ignore(self, parent):
        file = parent / ".gitignore"
        if not os.path.lexists(file):
            return None
        stat = file.lstat()
        if (
            linked(file)
            or not file.is_file()
            or stat.st_nlink != 1
            or stat.st_size > CAP
        ):
            raise Blocked("Unsafe ignore file.")
        key = (file, stat.st_ino, stat.st_mtime_ns, stat.st_size)
        if key not in self.ignores:
            try:
                patterns = file.read_text("utf-8-sig")
                if os.name == "nt":
                    patterns = patterns.casefold()
                self.ignores[key] = GitIgnoreSpec.from_lines(patterns.splitlines())
            except (ValueError, UnicodeError, re.error):
                raise Blocked("Invalid ignore rules.") from None
        return self.ignores[key]

    def path(self, name, *, directory=False, missing=False):
        if linked(self.root) or not os.path.samestat(self.identity, self.root.stat()):
            raise Blocked("Workspace root changed.")
        if name == "." and directory:
            return self.root
        if (
            not name
            or len(name) > 512
            or "\\" in name
            or ":" in name
            or name.startswith("/")
            or clean(name) != name
        ):
            raise Blocked("Use ordinary relative paths with / separators.")
        current = self.root
        parts = name.split("/")
        if len(parts) > 32:
            raise Blocked("Path too deep.")
        ignores = []
        for i, part in enumerate(parts):
            if (
                not part
                or part in (".", "..")
                or part[-1] in " ."
                or not part.isprintable()
                or any(c in part for c in '<>"|?*~')
                or PureWindowsPath(part).is_reserved()
                or sensitive(part)
            ):
                raise Blocked("Protected or invalid path.")
            spec = self._ignore(current)
            if spec:
                ignores.append((current, spec))
            current = current / part
            is_dir = directory or i < len(parts) - 1
            for base, rules in ignores:
                rel = current.relative_to(base).as_posix() + ("/" if is_dir else "")
                if rules.match_file(rel.casefold() if os.name == "nt" else rel):
                    raise Blocked("Ignored path.")
            if not os.path.lexists(current):
                if missing and not is_dir:
                    break
                raise Failure("Path not found; parent directories must exist.")
            if linked(current) or not current.resolve().is_relative_to(self.root):
                raise Blocked("Symlink, junction or escape.")
            if is_dir:
                if not current.is_dir():
                    raise Blocked("Not a directory.")
            elif not current.is_file() or current.stat().st_nlink != 1:
                raise Blocked("Special or multiply linked file.")
        return current

    def read(self, name):
        file = self.path(name)
        with file.open("rb") as stream:
            data = stream.read(CAP + 1)
        if len(data) > CAP:
            raise Failure("File exceeds 128 KiB; use line paging.")
        text(data)
        return data

    def page(self, name, start=1, count=80):
        path = self.path(name)
        if path.stat().st_size <= CAP:
            data = self.read(name)
            lines = text(data).splitlines()[start - 1 : start - 1 + count]
            header = f"{name} sha256={digest(data)}"
        else:
            header = f"{name} (large file, read only)"
            lines = []
            with path.open("rb") as stream:
                consumed = 0
                for i in range(1, start + count):
                    line = stream.readline(CAP + 1)
                    if not line:
                        break
                    if len(line) > CAP or stream.tell() > 2**21:
                        raise Failure("Page scan limit exceeded.")
                    decoded = text(line)
                    if i >= start:
                        consumed += len(line)
                        if consumed > CAP:
                            break
                        lines.append(decoded.rstrip())
        return (
            header + "\n" + "\n".join(f"{i}: {s}" for i, s in enumerate(lines, start))
        )

    def files(self, folder=".", limit=1500):
        pending = [self.path(folder, directory=True)]
        seen = 0
        self.truncated = False
        while pending:
            directory = self.path(
                pending.pop().relative_to(self.root).as_posix(), directory=True
            )
            with os.scandir(directory) as entries:
                for entry in entries:
                    seen += 1
                    if seen > 3000 or not limit:
                        self.truncated = True
                        return
                    rel = Path(entry.path).relative_to(self.root).as_posix()
                    try:
                        is_dir = entry.is_dir(follow_symlinks=False)
                        child = self.path(rel, directory=is_dir)
                        if is_dir:
                            pending.append(child)
                        elif child.stat().st_size <= CAP:
                            limit -= 1
                            yield rel
                    except (Failure, OSError):
                        continue

    def search(self, query, glob="*", limit=30, *, scope=".", case_sensitive=True):
        """Bounded literal search; only the path filter interprets wildcards."""
        if not query or query.splitlines() != [query]:
            raise Failure(
                "Use a nonempty single-line literal, not a multi-line pattern."
            )
        self.truncated = False
        if scope != ".":
            try:
                self.path(scope, directory=True)
            except Blocked:
                # File scope still passes all file-specific containment checks.
                self.path(scope)
                names = [scope]
            else:
                names = self.files(scope)
        else:
            names = self.files()
        needle = query if case_sensitive else query.casefold()
        hits = []
        budget = 4 * 1024 * 1024
        candidates = (n for n in names if fnmatch.fnmatchcase(n, glob))
        # Stable order even on filesystems with different directory enumeration.
        for name in sorted(candidates, key=lambda n: (n.count("/"), n.casefold(), n)):
            try:
                data = self.read(name)
            except (Failure, OSError):
                if name == scope:
                    raise
                continue
            budget -= len(data)
            if budget < 0:
                self.truncated = True
                break
            for i, line in enumerate(text(data).splitlines(), 1):
                haystack = line if case_sensitive else line.casefold()
                pos = haystack.find(needle)
                if pos < 0:
                    continue
                if len(hits) == limit:
                    self.truncated = True
                    return hits
                if len(haystack) != len(line):
                    # Case folding can expand a character (e.g. sharp S).
                    offset = 0
                    for pos_in_line, char in enumerate(line):
                        offset += len(char.casefold())
                        if offset > pos:
                            pos = pos_in_line
                            break
                start = max(0, pos - 20) if pos + len(query) > 240 else 0
                excerpt = ("..." if start else "") + line[start : start + 240]
                hits.append(f"{name}:{i}: {excerpt}")
        return hits

    def snippets(self, task, recent=()):
        """Prefer named files and one-hop imports. Bound both reads and output."""
        requested = tuple(dict.fromkeys(FILE.findall(task)))
        words = set(re.findall(r"[\w-]{3,}", task.casefold()))

        def score(name):
            parts = re.findall(r"\w+", name.casefold().replace("_", " "))
            return (-len(words.intersection(parts)), not name.endswith(".py"), name)

        if requested:
            # No repository walk for explicit paths. A missing target is not
            # evidence of a file on disk.
            names = list(dict.fromkeys([*recent, *requested]))[:8]
        else:
            visible = sorted(self.files(), key=score)
            yield "Visible paths: " + ", ".join(visible[:20])[:500]
            names = list(dict.fromkeys([*recent, *visible[:6]]))[:6]

        guidance = ["AGENTS.md"]
        for name in names[:4]:
            guidance.extend((p / "AGENTS.md").as_posix() for p in Path(name).parents)
        queue = list(dict.fromkeys([*names, *guidance[:6]]))
        emitted = 0
        for name in queue:
            if emitted >= 8:
                break
            try:
                data = self.read(name)
                key = (name, digest(data))
                if key not in self.cache:
                    source = text(data)
                    if len(self.cache) >= 16:
                        self.cache.clear()
                    self.cache[key] = (
                        source.splitlines(),
                        *python_outline(name, source),
                    )
                lines, symbols, imports = self.cache[key]
                if not lines:
                    continue
                if name in names:
                    for dependency in imports:
                        if len(queue) >= 24:
                            break
                        if dependency not in queue:
                            queue.append(dependency)
                index = max(
                    range(len(lines)),
                    key=lambda i: len(
                        words.intersection(re.findall(r"[\w-]+", lines[i].casefold()))
                    ),
                )
                start = max(index - 3, 0) if name not in guidance else 0
                end = min(start + 14, len(lines))
                outline = symbols
                if imports:
                    outline += " import candidates: " + ", ".join(imports[::2])[:180]
                yield (
                    f"{name}:{start + 1}-{end} {outline}\n"
                    + "\n".join(lines[start:end])[:700]
                )
                emitted += 1
            except (OSError, Failure):
                continue
