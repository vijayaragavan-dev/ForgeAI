"""Terminal entry point."""

import json
import signal
import sqlite3
import sys
import threading
from contextlib import closing, contextmanager
from contextvars import ContextVar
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

_no_color = ContextVar("no_color", default=False)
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
    if no_color:
        token = _no_color.set(True)
        ctx.call_on_close(lambda: _no_color.reset(token))
    if ctx.invoked_subcommand is None:
        if terminal():
            interactive(True if no_color else None)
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
def models(
    details: bool = typer.Option(
        False, "--details", help="Show local size, quantization and capabilities."
    ),
):
    """List installed local models."""
    if not details:
        for name in LocalModel.models():
            typer.echo(clean(name))
        return
    from .ui import format_size

    catalog = LocalModel.catalog()
    if not catalog:
        typer.echo("No local models found.")
        return
    for item in catalog:
        family = " ".join(p for p in (item.family, item.parameters) if p) or "-"
        caps = ", ".join(item.capabilities) or "-"
        typer.echo(
            clean(
                f"{item.name} | {format_size(item.size)} | "
                f"{item.quantization or '-'} | {family} | {caps}"
            )
        )


@app.command()
def config():
    """Print validated settings."""
    typer.echo(load(Path.cwd()).model_dump_json(indent=2))


def terminal():
    return sys.stdin.isatty() and sys.stdout.isatty()


def make_ui(plain=None):
    from .ui import TerminalUI

    return TerminalUI(plain=True if _no_color.get() else plain)


def approve(action):
    if not terminal():
        return False
    return make_ui().approve(action)


def edit_plan(steps):
    return make_ui().edit_plan(steps)


@app.command()
def run(
    task: str, model: str | None = None, workspace: Path = Path("."), mode: str = "ask"
):
    """Work on a task. Modes: ask, plan, build (interactive approvals)."""
    perform(task, model, workspace, mode)


def perform(
    task, model, workspace, mode, prior="", *, ui=None, keep=False, cancelled=None
):
    if mode not in ("ask", "plan", "build"):
        raise Failure("Choose ask, plan or build.", 2)
    if mode == "build" and not terminal():
        raise Blocked("Build requires an interactive terminal.")
    repo = Workspace(workspace)
    settings = load(repo.root, model=model)
    if ui is None:
        ui = make_ui(None if settings.color else True)
    if cancelled is None:
        cancelled = getattr(ui, "cancelled", lambda: False)
    with closing(Store(repo.root)) as store:
        store.prepare(repo, settings.retention_days)
        sid = store.start(settings.model, mode)
        ui.session_header(sid, mode, settings.model)
        ui.begin_task()
        ui.user(task, mode)
        registry = Registry(
            repo,
            settings,
            store,
            mode,
            ui.approve,
            cancelled=cancelled,
            notify=ui.notify,
        )
        agent = Agent(
            LocalModel(settings),
            registry,
            ui.stream,
            ui.notify,
            ui.edit_plan,
            end_stream=ui.end_stream,
            on_state=ui.state,
            on_result=lambda result: ui.tool_event("done", result.name, result),
        )
        try:
            report = agent.run(task, prior)
        finally:
            ui.end_stream()
        ui.evidence(report)
        if keep:
            return sid, report
        if report.code:
            raise typer.Exit(report.code)
        return sid


def undo_action(checkpoint_id, ui=None):
    if not terminal():
        raise Blocked("Undo requires an interactive terminal.")
    repo = Workspace(Path.cwd())
    with closing(Store(repo.root)) as store:
        store.prepare(repo, load(repo.root).retention_days)
        return restore(repo, store, checkpoint_id, ui.approve if ui else approve)


@app.command()
def undo(checkpoint_id: str):
    """Preview and reverse an unchanged agent edit in this workspace."""
    name = undo_action(checkpoint_id)
    typer.echo("Restored " + clean(name))


@contextmanager
def _cancel_on_sigint(ui):
    """Set the UI cancellation event before interrupting a running task."""
    installed = False
    previous = None
    if threading.current_thread() is threading.main_thread():
        try:
            previous = signal.getsignal(signal.SIGINT)

            def handler(signum, frame):
                ui.cancel()
                raise KeyboardInterrupt

            signal.signal(signal.SIGINT, handler)
            installed = True
        except (AttributeError, OSError, ValueError):
            installed = False
    try:
        yield
    finally:
        if installed:
            try:
                signal.signal(signal.SIGINT, previous)
            except (OSError, ValueError):
                pass


def interactive(plain=None):
    from .ui import StatusInfo, TerminalUI

    try:
        repo = Workspace(Path.cwd())
        cfg = load(repo.root)
    except Failure as exc:
        TerminalUI(plain=plain, history=False).error(str(exc))
        raise typer.Exit(exc.code) from None
    except OSError:
        TerminalUI(plain=plain, history=False).error(
            "Check workspace permissions and configuration paths.",
            hint="Choose a readable ordinary workspace directory, then retry.",
        )
        raise typer.Exit(2) from None
    ui = TerminalUI(plain=True if (plain or not cfg.color) else None)
    mode = "ask"
    prior = ""
    prior_session = None
    app_version = version("forgeai")
    runtime_cache = {"state": None, "caps": (), "detail": ""}

    def refresh_runtime():
        try:
            caps = LocalModel(cfg).check()
            runtime_cache.update(state="ready", caps=tuple(sorted(caps)), detail="")
        except Failure as exc:
            runtime_cache.update(state="unavailable", caps=(), detail=str(exc))
        return runtime_cache

    def status_info():
        if runtime_cache["state"] is None:
            refresh_runtime()
        return StatusInfo(
            version=app_version,
            workspace=str(repo.root),
            mode=mode,
            model=cfg.model,
            runtime=runtime_cache["state"],
            capabilities=runtime_cache["caps"],
            detail=runtime_cache["detail"],
            prior=bool(prior),
            session=prior_session or "",
            context=cfg.context,
            theme="plain" if ui.plain else ui.theme,
            verbose=ui.verbose,
            last_task=ui.last_metrics,
        )

    def show_status(welcome=False):
        refresh_runtime()
        info = status_info()
        if welcome:
            ui.welcome(info)
        else:
            ui.status(info)

    def show_doctor():
        refresh_runtime()
        ui.doctor(status_info())

    def select_model(name):
        nonlocal cfg
        try:
            candidate = load(repo.root, model=name)
            caps = LocalModel(candidate).check()
        except Failure as exc:
            ui.error(str(exc))
            return False
        cfg = candidate
        runtime_cache.update(state="ready", caps=tuple(sorted(caps)), detail="")
        note = (
            ""
            if "tools" in caps
            else " Chat-only: Build needs tools. Ask and Plan still work."
        )
        ui.success(
            f"Session model: {cfg.model} "
            f"({', '.join(sorted(caps)) or 'no capabilities'}).{note}"
        )
        return True

    def execute(task, task_mode, context, model_name=None):
        nonlocal prior, prior_session
        try:
            with _cancel_on_sigint(ui):
                sid, _ = perform(
                    task,
                    model_name,
                    repo.root,
                    task_mode,
                    context,
                    ui=ui,
                    keep=True,
                    cancelled=ui.cancelled,
                )
        finally:
            ui.reset_cancel()
        prior_session = sid
        try:
            with closing(Store(repo.root)) as store:
                prior = store.summary(sid)[:1600]
        except (Failure, OSError, sqlite3.Error):
            prior = ""

    ui.set_status_provider(status_info)
    show_status(welcome=True)
    while True:
        try:
            raw = ui.read(f"{mode}> ", multiline=True, use_history=True)
            line = raw.strip()
            if not line:
                continue
            if line.startswith("/"):
                command, _, arg = line[1:].partition(" ")
                command = command.lower()
                arg = arg.strip()
                if command in ("exit", "quit"):
                    ui.end_stream()
                    ui.reset_cancel()
                    return
                if command in ("ask", "plan", "build"):
                    mode = command
                    ui.mode_banner(mode)
                    if not arg:
                        continue
                    line = arg
                elif command == "help":
                    ui.help()
                    continue
                elif command == "commands":
                    ui.commands()
                    continue
                elif command == "clear":
                    prior = ""
                    prior_session = None
                    ui.info(
                        "Active context cleared. Terminal scrollback and local "
                        "session history were kept; use /sessions, /resume ID or "
                        "/forget ID."
                    )
                    continue
                elif command == "status":
                    show_status()
                    continue
                elif command == "doctor":
                    show_doctor()
                    continue
                elif command == "about":
                    ui.about(status_info())
                    continue
                elif command == "theme":
                    if not arg:
                        active = "plain" if ui.plain else ui.theme
                        ui.info(
                            f"Theme: {active}. Usage: /theme dark|light|plain. "
                            "NO_COLOR, reduced color, TERM=dumb and non-TTY stay plain."
                        )
                        continue
                    ok, message = ui.set_theme(arg)
                    if ok:
                        ui.success(message)
                    else:
                        ui.error(message)
                    continue
                elif command == "verbose":
                    if not arg:
                        ui.set_verbose(not ui.verbose)
                    elif arg.lower() in ("on", "off"):
                        ui.set_verbose(arg.lower() == "on")
                    else:
                        ui.info("Usage: /verbose [on|off]")
                        continue
                    ui.info(
                        "Verbose diagnostics " + ("on" if ui.verbose else "off") + "."
                    )
                    continue
                elif command == "model":
                    if not arg:
                        try:
                            infos = LocalModel.catalog()
                        except Failure as exc:
                            ui.error(str(exc))
                            continue
                        choice = ui.pick_model(infos, cfg.model)
                        if choice:
                            select_model(choice)
                        continue
                    select_model(arg)
                    continue
                elif command == "diff":
                    result = git(repo, True)
                    ui.diff(result.status, result.output)
                    continue
                elif command == "undo":
                    if mode != "build" or not arg:
                        ui.info(
                            "Undo is available in Build mode with /undo CHECKPOINT_ID."
                        )
                        continue
                    ui.success("Restored " + clean(undo_action(arg, ui)))
                    continue
                elif command == "sessions":
                    with closing(Store(repo.root)) as store:
                        store.prepare(repo, load(repo.root).retention_days)
                        rows = store.sessions()
                    ui.sessions(rows, workspace=str(repo.root))
                    continue
                elif command == "resume":
                    sid_arg, _, task = arg.partition(" ")
                    sid_arg, task = sid_arg.strip(), task.strip()
                    if not sid_arg:
                        ui.info("Usage: /resume SESSION_ID [task]")
                        continue
                    with closing(Store(repo.root)) as store:
                        store.prepare(repo, load(repo.root).retention_days)
                        details = store.details(sid_arg)
                        summary = store.summary(sid_arg)
                    ui.session_summary(
                        sid_arg,
                        summary,
                        mode=details["mode"] or "",
                        model=details["model"] or "",
                        status=details["status"] or "",
                        workspace=str(repo.root),
                    )
                    mode = "ask"
                    if task:
                        execute(task, mode, summary[:1800], cfg.model)
                    else:
                        prior = summary[:1800]
                        prior_session = sid_arg
                        ui.info(
                            f"Loaded read-only context from session {sid_arg}; "
                            "next task runs in ask mode."
                        )
                    continue
                elif command == "forget":
                    if not arg:
                        ui.info("Usage: /forget SESSION_ID")
                        continue
                    with closing(Store(repo.root)) as store:
                        store.delete(arg, ui.approve)
                    if prior_session == arg:
                        prior = ""
                        prior_session = None
                    ui.success(f"Forgot session {clean(arg)}.")
                    continue
                else:
                    ui.info("Unknown or unavailable command; use /help.")
                    continue
            execute(line, mode, prior, cfg.model)
        except EOFError:
            ui.end_stream()
            ui.reset_cancel()
            return
        except KeyboardInterrupt:
            ui.end_stream(cancelled=True)
            ui.reset_cancel()
            ui.info("Cancelled.")
        except typer.Exit:
            ui.end_stream()
        except Failure as exc:
            ui.end_stream()
            ui.error(str(exc))
        except sqlite3.Error:
            ui.end_stream()
            ui.error("Local history is locked or invalid. Check local state.")
        except OSError:
            ui.end_stream()
            ui.error("Check workspace permissions, paths and local runtime.")


@app.command()
def sessions():
    """List up to 100 local sessions in this workspace."""
    from .ui import TerminalUI

    repo = Workspace(Path.cwd())
    with closing(Store(repo.root)) as store:
        store.prepare(repo, load(repo.root).retention_days)
        rows = store.sessions()
    TerminalUI(plain=True, history=False).sessions(rows, workspace=str(repo.root))


@app.command()
def resume(session_id: str, task: str | None = None):
    """Review a session and optionally continue as a new read-only Ask task."""
    from .ui import TerminalUI

    repo = Workspace(Path.cwd())
    with closing(Store(repo.root)) as store:
        store.prepare(repo, load(repo.root).retention_days)
        details = store.details(session_id)
        prior = store.summary(session_id)
    TerminalUI(plain=True, history=False).session_summary(
        session_id,
        prior,
        mode=details["mode"] or "",
        model=details["model"] or "",
        status=details["status"] or "",
        workspace=str(repo.root),
    )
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
