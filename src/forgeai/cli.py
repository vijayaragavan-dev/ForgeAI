"""Terminal entry point."""

import json
import sqlite3
import sys
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

import typer

from .agent import Agent
from .config import Blocked, Failure, clean, load
from .model import LocalModel
from .storage import Store
from .tools import Registry
from .workspace import Workspace

app = typer.Typer(
    add_completion=False, pretty_exceptions_enable=False, rich_markup_mode=None
)


@app.callback(invoke_without_command=True)
def root(ctx: typer.Context, show_version: bool = typer.Option(False, "--version")):
    """ForgeAI — local coding assistance with explicit permissions."""
    if show_version:
        typer.echo(version("forgeai"))
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


@app.command()
def doctor(as_json: bool = typer.Option(False, "--json")):
    """Check the local runtime without generating text."""
    try:
        caps = LocalModel(load(Path.cwd())).check()
        report = {"ok": True, "local_only": True, "native_tools": "tools" in caps}
    except Failure as exc:
        report = {"ok": False, "error": str(exc), "code": exc.code}
    typer.echo(
        json.dumps(report) if as_json else report.get("error", "Local model ready.")
    )
    if not report["ok"]:
        raise typer.Exit(report["code"])


@app.command()
def models():
    """List installed local models."""
    for name in LocalModel.models():
        typer.echo(clean(name))


@app.command()
def config():
    """Print validated settings."""
    typer.echo(load(Path.cwd()).model_dump_json(indent=2))


def terminal():
    return sys.stdin.isatty() and sys.stdout.isatty()


def approve(action):
    if not terminal():
        return False
    typer.echo(clean(action))
    return input("Approve this exact action? Type yes: ") == "yes"


def edit_plan(steps):
    for i, step in enumerate(steps, 1):
        typer.echo(f"{i}. {step}")
    answer = input("Replacement plan (separate steps with |), or Enter to keep: ")
    return [s.strip() for s in answer.split("|")] if answer else steps


@app.command()
def run(
    task: str, model: str | None = None, workspace: Path = Path("."), mode: str = "ask"
):
    """Work on a task. Modes: ask, plan, build (interactive approvals)."""
    perform(task, model, workspace, mode)


def perform(task, model, workspace, mode, prior=""):
    if mode not in ("ask", "plan", "build"):
        raise Failure("Choose ask, plan or build.", 2)
    if mode == "build" and not terminal():
        raise Blocked("Build requires an interactive terminal.")
    repo = Workspace(workspace)
    settings = load(repo.root, model=model)
    with closing(Store(repo.root)) as store:
        store.prepare(repo, settings.retention_days)
        sid = store.start(settings.model, mode)
        typer.echo(f"Session {sid} — {mode} / {settings.model}")
        registry = Registry(repo, settings, store, mode, approve)
        agent = Agent(
            LocalModel(settings),
            registry,
            lambda s: typer.echo(clean(s), nl=False),
            lambda s: typer.echo("\n" + clean(s)),
            edit_plan,
        )
        report = agent.run(task, prior)
        typer.echo("\n" + report.evidence())
        if report.code:
            raise typer.Exit(report.code)
        return sid


@app.command()
def sessions():
    """List up to 100 local sessions in this workspace."""
    repo = Workspace(Path.cwd())
    with closing(Store(repo.root)) as store:
        store.prepare(repo, load(repo.root).retention_days)
        for row in store.sessions():
            typer.echo(clean(" ".join(map(str, row))))


@app.command()
def resume(session_id: str, task: str | None = None):
    """Review a session and optionally continue as a new read-only Ask task."""
    repo = Workspace(Path.cwd())
    with closing(Store(repo.root)) as store:
        store.prepare(repo, load(repo.root).retention_days)
        prior = store.summary(session_id)
    typer.echo(prior)
    if task is None and terminal():
        task = input("Continue in Ask (Enter to finish): ")
    if task:
        perform(task, None, repo.root, "ask", prior[:1800])


@app.command()
def forget(session_id: str):
    """Remove one session and its undo data after confirmation."""
    with closing(Store(Workspace(Path.cwd()).root)) as store:
        store.delete(session_id, approve)


def main():
    try:
        code = app(standalone_mode=False)
        if isinstance(code, int):
            sys.exit(code)
    except Failure as exc:
        typer.echo(clean(str(exc)), err=True)
        sys.exit(exc.code)
    except (KeyboardInterrupt, EOFError, typer.Abort):
        sys.exit(130)
    except sqlite3.Error:
        typer.echo(
            "History is locked or invalid. Preserve it and check local state.", err=True
        )
        sys.exit(1)
    except (OSError, typer.exceptions.TyperException) as exc:
        typer.echo(f"Check arguments and workspace ({type(exc).__name__}).", err=True)
        sys.exit(2)
