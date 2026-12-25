"""Terminal entry point."""

import json
import os
import sqlite3
import sys
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

import typer

from .agent import Agent
from .changes import undo as restore
from .config import DEFAULT_MODEL, Blocked, Failure, clean, load, save_model
from .model import LocalModel, Unavailable, download_default
from .storage import Store
from .terminal import git
from .tools import Registry
from .workspace import Workspace

app = typer.Typer(
    add_completion=False, pretty_exceptions_enable=False, rich_markup_mode=None
)


@app.callback(invoke_without_command=True)
def root(
    ctx: typer.Context,
    show_version: bool = typer.Option(False, "--version"),
    no_color: bool = typer.Option(False, "--no-color"),
):
    """ForgeAI — local coding assistance with explicit permissions."""
    if show_version:
        typer.echo(version("forgeai"))
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        if terminal():
            interactive(no_color or "NO_COLOR" in os.environ)
        else:
            typer.echo(ctx.get_help())


@app.command()
def setup(model: str | None = None, save: bool = False, download: bool = False):
    """Check an installed model. --save and --download require confirmation."""
    if (save or download) and not terminal():
        raise Blocked(
            "Saving settings or downloading requires an interactive terminal."
        )
    if download and model not in (None, DEFAULT_MODEL):
        raise Blocked(f"Only {DEFAULT_MODEL} is available for guided download.")
    settings = load(Path.cwd(), model=DEFAULT_MODEL if download else model)
    typer.echo("ForgeAI setup | Ollama on 127.0.0.1:11434 | cloud must be disabled")
    try:
        if download:
            download_default(approve)
        installed = LocalModel.models()
        if installed:
            typer.echo("Installed: " + clean(", ".join(installed)))
        if not model and not download and terminal() and installed:
            choice = input(f"Installed name:tag (Enter for {settings.model}): ").strip()
            if choice:
                settings = load(Path.cwd(), model=choice)
        if settings.model not in installed:
            raise Unavailable(
                f"Select an installed model with --model, or use forgeai setup --download for {DEFAULT_MODEL} (about 1.36 GB, tested variant Apache-2.0)."
            )
        caps = LocalModel(settings).check()
    except Unavailable:
        typer.echo(
            "Install or start Ollama: https://ollama.com/download. Set OLLAMA_NO_CLOUD=1 before starting it.",
            err=True,
        )
        raise
    if save:
        save_model(settings, approve)
        typer.echo(
            "Created the user configuration. Project settings can override this model."
        )
    typer.echo(
        f"Ready: {settings.model} | "
        + ("native tools advertised" if "tools" in caps else "chat only")
    )
    typer.echo(f'Next: forgeai run "Explain this project" --model {settings.model}')


@app.command()
def doctor(as_json: bool = typer.Option(False, "--json")):
    """Check the local runtime without generating text."""
    try:
        settings = load(Path.cwd())
        caps = LocalModel(settings).check()
        report = {
            "ok": True,
            "local_only": True,
            "native_tools": "tools" in caps,
            "python": f"{sys.version_info.major}.{sys.version_info.minor}",
            "version": version("forgeai"),
        }
    except Failure as exc:
        report = {"ok": False, "error": str(exc), "code": exc.code}
    if as_json:
        typer.echo(json.dumps(report))
    elif report["ok"]:
        typer.echo(
            f"Local model ready: {settings.model}. "
            + ("Native tools advertised." if report["native_tools"] else "Chat only.")
        )
    else:
        typer.echo(report["error"])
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
    typer.echo("\n--- ForgeAI approval request ---")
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
        typer.echo(
            f"Session {sid} | {mode} / {settings.model}\nAssistant (unverified):"
        )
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
def undo(checkpoint_id: str):
    """Preview and reverse an unchanged agent edit in this workspace."""
    if not terminal():
        raise Blocked("Undo requires an interactive terminal.")
    repo = Workspace(Path.cwd())
    with closing(Store(repo.root)) as store:
        store.prepare(repo, load(repo.root).retention_days)
        name = restore(repo, store, checkpoint_id, approve)
    typer.echo("Restored " + clean(name))


HELP = """/ask, /plan, /build [task]    Switch mode; optionally start a task
/model [name:tag]             List or select an installed local model
/status   /diff               Check runtime or review visible Git changes
/undo ID                      Preview undo (Build only)
/clear    /help    /exit      Clear active context, help, or leave"""


def interactive(plain=False):
    from prompt_toolkit import PromptSession
    from rich.console import Console

    repo = Workspace(Path.cwd())
    cfg = load(repo.root)
    plain = plain or not cfg.color
    prompt = input if plain else PromptSession().prompt
    mode = "ask"
    prior = ""

    def status():
        try:
            caps = LocalModel(cfg).check()
            state = "local, tools" if "tools" in caps else "local, chat only"
        except Failure as exc:
            state = str(exc)
        typer.echo(clean(f"{repo.root} | {mode} | {cfg.model} | {state}"))

    Console(color_system=None if plain else "auto").print(
        "ForgeAI  /help for commands · Ctrl+C cancels", style="bold"
    )
    status()
    while True:
        try:
            line = prompt(f"{mode}> ").strip()
            if not line:
                continue
            if line.startswith("/"):
                command, _, arg = line[1:].partition(" ")
                if command == "exit":
                    return
                if command in ("ask", "build", "plan"):
                    mode = command
                    if not arg:
                        continue
                    line = arg
                else:
                    if command == "help":
                        typer.echo(HELP)
                    elif command == "clear":
                        prior = ""
                    elif command == "status":
                        status()
                    elif command == "model":
                        if not arg:
                            models()
                        else:
                            candidate = load(repo.root, model=arg)
                            LocalModel(candidate).check()
                            cfg = candidate
                            status()
                    elif command == "diff":
                        result = git(repo, True)
                        typer.echo(f"Git ({result.status}):\n{result.output}")
                    elif command == "undo" and mode == "build" and arg:
                        undo(arg)
                    else:
                        typer.echo("Unknown or unavailable command; use /help.")
                    continue
            sid = perform(line, cfg.model, repo.root, mode, prior)
            with closing(Store(repo.root)) as store:
                prior = store.summary(sid)[:1600]
        except EOFError:
            return
        except (KeyboardInterrupt, typer.Exit):
            typer.echo("Task stopped.")
        except Failure as exc:
            typer.echo(clean(str(exc)))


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
