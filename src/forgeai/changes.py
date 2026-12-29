"""Diff before approval, compare again before replacement."""

import ast
import difflib
import json
import os
import stat
import tempfile
import tomllib
import warnings
from pathlib import Path

from .config import Blocked, Failure, linked
from .workspace import CAP, digest, text


def current(repo, name):
    file = repo.path(name, missing=True)
    return repo.read(name) if file.exists() else None


def encoded(before, content):
    if before:
        if b"\r\n" in before:
            content = content.replace("\r\n", "\n").replace("\n", "\r\n")
        if before.startswith(b"\xef\xbb\xbf"):
            return content.encode("utf-8-sig")
    return content.encode()


def preview(name, before, after):
    lines = [
        text(d).splitlines(keepends=True) if d is not None else []
        for d in (before, after)
    ]
    diff = difflib.unified_diff(
        *lines,
        fromfile=name if before is not None else "/dev/null",
        tofile=name if after is not None else "/dev/null",
    )
    return (
        json.dumps({"file": name, "before": digest(before), "after": digest(after)})
        + "\n"
        + "".join(
            line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
            for line in diff
        )
    )


def replace(repo, name, before, after):
    target = repo.path(name, missing=True)
    if after is None:
        if current(repo, name) != before:
            raise Blocked("Undo conflict.")
        target.unlink()
        return
    with tempfile.NamedTemporaryFile(
        "wb", dir=target.parent, prefix=".forge-", suffix=".tmp", delete=False
    ) as stream:
        temp = Path(stream.name)
        try:
            stream.write(after)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if (
            current(repo, name) != before
            or linked(temp)
            or temp.stat().st_nlink != 1
            or temp.read_bytes() != after
        ):
            raise Blocked("File changed during write.")
        if before is None:
            os.link(temp, target)  # never replace an unexpected creation
        else:
            temp.chmod(stat.S_IMODE(target.stat().st_mode) & 0o777)
            os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


class InvalidProposal(Failure):
    """A draft can be corrected before approval; a denial cannot."""

    category = "syntax"


class WrongDirectory(InvalidProposal):
    category = "directory"


class MismatchedDraft(InvalidProposal):
    category = "match"


class UnchangedDraft(InvalidProposal):
    category = "unchanged"


class InconsistentDraft(InvalidProposal):
    category = "interface"


def _invalid_number(_):
    raise ValueError


def check_syntax(name, data):
    if data is None:
        return
    suffix = Path(name).suffix.casefold()
    if suffix in {".json", ".toml"}:
        source = text(data)
        try:
            if suffix == ".json":
                json.loads(source, parse_constant=_invalid_number)
            else:
                tomllib.loads(source)
        except (ValueError, RecursionError, OverflowError):
            raise InvalidProposal(
                f"Syntax check failed for {suffix[1:].upper()}. Tests did not run."
            ) from None
    if suffix != ".py":
        return
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(text(data), name)
            compile(tree, name, "exec", dont_inherit=True)
            return tree
    except SyntaxError as exc:
        raise InvalidProposal(
            f"Syntax check failed at line {exc.lineno}. Tests did not run."
        ) from None
    except (ValueError, RecursionError, OverflowError):
        raise InvalidProposal("Cannot compile Python. Tests did not run.") from None


def _previous_tree(data):
    if data is not None:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                return ast.parse(text(data))
        except (SyntaxError, ValueError, RecursionError, OverflowError):
            # An existing syntax error must not prevent a repair.
            return None


_DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def _exports(tree):
    """Only reason about plain modules; dynamic bindings are unknown."""
    names = set()
    for node in tree.body:
        if isinstance(node, _DEFINITIONS):
            if node.name == "__getattr__":
                return None
            names.add(node.name)
        elif isinstance(node, ast.Assign) and all(
            isinstance(t, ast.Name) for t in node.targets
        ):
            names.update(t.id for t in node.targets)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            if any(alias.name == "*" for alias in node.names):
                return None
            names.update(
                alias.asname or alias.name.split(".")[0] for alias in node.names
            )
        elif not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            return None
    return names


def preserve_definitions(before, after):
    previous, proposed = _previous_tree(before), _previous_tree(after)
    if previous is None or proposed is None:
        raise InconsistentDraft("Cannot check complete replacement against the source.")
    original = {n.name for n in previous.body if isinstance(n, _DEFINITIONS)}
    retained = {n.name for n in proposed.body if isinstance(n, _DEFINITIONS)}
    if not original <= retained:
        raise InconsistentDraft("Replacement removed an existing definition.")


def dependencies(repo, files):
    """Order only user-named providers, never discover paths from source."""
    edges = []
    for name in files:
        if not name.endswith(".py"):
            continue
        tree = _previous_tree(current(repo, name))
        if tree is None:
            continue
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.module and node.level <= 1:
                module = node.module.replace(".", "/") + ".py"
                if node.level:
                    module = (Path(name).parent / module).as_posix()
                if module in files and name != module:
                    edges.append((module, name))
    return tuple(dict.fromkeys(edges))


def check_interfaces(repo, observed, changed, draft=None):
    """Check direct imports between bounded, hash-bound project files only."""
    trees = {}
    for name, expected in observed.items():
        if not name.endswith(".py") or len(trees) >= 8:
            continue
        data = current(repo, name)
        if digest(data) != expected:
            raise Blocked("Observed dependency changed. Read the file again.")
        trees[name] = _previous_tree(data)
    if draft:
        trees.update({path: _previous_tree(data) for path, data in draft.items()})
    for name, tree in trees.items():
        # Pending callers may be updated next (e.g. a rename).
        if tree is None or name not in changed:
            continue
        for node in tree.body:
            if (
                not isinstance(node, ast.ImportFrom)
                or not node.module
                or node.level > 1
            ):
                continue
            module = node.module.replace(".", "/") + ".py"
            if node.level:
                module = (Path(name).parent / module).as_posix()
            provider = trees.get(module)
            if provider is None:
                continue
            exports = _exports(provider)
            if exports is not None and any(
                alias.name != "*" and alias.name not in exports for alias in node.names
            ):
                raise InconsistentDraft(
                    "Local import does not match the observed module. Check exported names and callers."
                )


def prepare(
    repo,
    name,
    expected,
    content,
    old=None,
    *,
    require_code_change=False,
    correcting=False,
):
    if Path(name).name.casefold() == ".gitignore":
        raise Blocked("Workspace ignore rules must be edited outside the agent.")
    before = current(repo, name)
    if digest(before) != expected:
        raise Blocked("Stale or missing file hash. Read the file again.")
    if old is not None:
        original = text(before).replace("\r\n", "\n") if before is not None else ""
        old = old.replace("\r\n", "\n")
        if (
            not old
            or original.find(old) < 0
            or original.find(old) != original.rfind(old)
        ):
            if correcting:
                raise MismatchedDraft(
                    "Copy one unique old fragment exactly from the read, without line numbers."
                )
            raise Blocked("Edit must match exactly once.")
        content = original.replace(old, content, 1)
    after = encoded(before, content)
    if len(after) > CAP or (before and not after):
        raise Blocked("Oversize or empty replacement.")
    if before == after:
        raise UnchangedDraft("The draft changes no bytes. Make the requested change.")
    tree = check_syntax(name, after)
    if require_code_change and tree is not None and before is not None:
        previous = _previous_tree(before)
        try:
            if previous is not None and ast.dump(previous) == ast.dump(tree):
                raise UnchangedDraft(
                    "Only formatting or comments changed. Revise the implementation."
                )
        except RecursionError:
            raise InvalidProposal("Cannot compare Python drafts safely.") from None
    return before, after


def change(repo, store, name, expected, content, approve, old=None):
    before, after = prepare(repo, name, expected, content, old)
    proposal = preview(name, before, after)
    if not approve(proposal):
        raise Blocked("Write declined.")
    if current(repo, name) != before:
        raise Blocked("File changed after preview.")
    key = store.snapshot(name, digest(before), digest(after), before)
    replace(repo, name, before, after)
    store.mark(key, "applied")
    return key


def undo(repo, store, key, approve):
    row = store.checkpoint(key)
    name = row["relative_path"]
    before = row["snapshot"]
    after = current(repo, name)
    if (
        after is None
        or digest(after) != row["after_hash"]
        or digest(before) != row["before_hash"]
    ):
        raise Blocked("Checkpoint conflict; user changes preserved.")
    if not approve("Undo " + key + "\n" + preview(name, after, before)):
        raise Blocked("Undo declined.")
    store.mark(key, "restoring")
    replace(repo, name, after, before)
    store.mark(key, "restored")
    return name
