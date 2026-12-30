"""Terminal entry point."""

import json
import os
import signal
import sqlite3
import sys
import threading
from contextlib import closing, contextmanager
from contextvars import ContextVar
from pathlib import Path

import typer

from . import __version__, setup_state
from .agent import Agent
from .changes import undo as restore
from .config import DEFAULT_MODEL, Blocked, Failure, clean, load, update_user_model
from .model import LocalModel, Unavailable, download_default
from .storage import Store
from .terminal import git
from .tools import Registry
from .workspace import Workspace

_no_color = ContextVar("no_color", default=False)
_workspace_option = typer.Option(
    None,
    "--workspace",
    help="Open a validated project workspace without the workspace menu.",
)
app = typer.Typer(
    add_completion=False, pretty_exceptions_enable=False, rich_markup_mode=None
)


@app.callback(invoke_without_command=True)
def root(
    ctx: typer.Context,
    show_version: bool = typer.Option(False, "--version"),
    no_color: bool = typer.Option(False, "--no-color"),
    workspace: Path | None = _workspace_option,
    ui_mode: str | None = typer.Option(
        None,
        "--ui",
        help="Interactive interface: cyberforge (default when supported) or classic.",
    ),
):
    """ForgeAI — local coding assistance with explicit permissions."""
    if ui_mode is not None:
        try:
            _ui_mode(ui_mode)
        except Failure as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from None
    if show_version:
        typer.echo(__version__)
        raise typer.Exit()
    if no_color:
        token = _no_color.set(True)
        ctx.call_on_close(lambda: _no_color.reset(token))
    if ctx.invoked_subcommand is None:
        if terminal():
            interactive(
                True if no_color else None, workspace=workspace, ui_mode=ui_mode
            )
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
        action = update_user_model(settings.model, approve)
        typer.echo(
            f"{action.capitalize()} the user configuration. Project settings can override this model."
        )
    typer.echo(
        f"Ready: {settings.model} | "
        + ("native tools advertised" if "tools" in caps else "chat only")
    )
    typer.echo(f'Next: forgeai run "Explain this project" --model {settings.model}')


@app.command()
def doctor(
    as_json: bool = typer.Option(False, "--json"),
    model: str | None = None,
    reasoning_effort: str | None = None,
):
    """Check the local runtime without generating text."""
    try:
        settings = load(Path.cwd(), model=model, reasoning_effort=reasoning_effort)
        local = LocalModel(settings)
        caps = local.check()
        report = {
            "ok": True,
            "local_only": True,
            "native_tools": "tools" in caps,
            "thinking_values": local.thinking_values,
            "think": local.think,
            "generation_limit": settings.generation_limit,
            "python": f"{sys.version_info.major}.{sys.version_info.minor}",
            "version": __version__,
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


def _is_tty(stream):
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError, OSError):
        return False


def _stdio_is_tty():
    """Check real stdio TTYs, unwrapping Textual's stdout capture if active."""
    out = sys.stdout
    capture = False
    if _is_tty(out):
        try:
            capture = out.fileno() == -1
        except (AttributeError, ValueError, OSError):
            capture = False
    if capture:
        out = sys.__stdout__
    return _is_tty(sys.stdin) and _is_tty(out)


def terminal():
    return _stdio_is_tty()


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
    task: str,
    model: str | None = None,
    workspace: Path = Path("."),
    mode: str = "ask",
    reasoning_effort: str | None = None,
):
    """Work on a task. Modes: ask, plan, build (interactive approvals)."""
    perform(task, model, workspace, mode, reasoning_effort=reasoning_effort)


def perform(
    task,
    model,
    workspace,
    mode,
    prior="",
    *,
    ui=None,
    keep=False,
    cancelled=None,
    reasoning_effort=None,
):
    if mode not in ("ask", "plan", "build"):
        raise Failure("Choose ask, plan or build.", 2)
    repo = Workspace(workspace) if workspace is not None else None
    general = repo is None
    if general and mode != "ask":
        raise Blocked(
            "Plan and Build require a project workspace. Use /workspace to open "
            "or create one."
        )
    if mode == "build" and not terminal():
        raise Blocked("Build requires an interactive terminal.")
    settings = load(
        repo.root if repo is not None else None,
        model=model,
        reasoning_effort=reasoning_effort,
    )
    if ui is None:
        ui = make_ui(None if settings.color else True)
    if cancelled is None:
        cancelled = getattr(ui, "cancelled", lambda: False)
    if general:
        registry = Registry(
            None,
            settings,
            None,
            "ask",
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
            general_chat=True,
        )
        ui.begin_task()
        ui.user(task, "ask")
        try:
            report = agent.run(task, prior)
        finally:
            ui.end_stream()
        ui.evidence(report, general=True)
        if keep:
            return None, report
        if report.code:
            raise typer.Exit(report.code)
        return None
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


def undo_action(checkpoint_id, ui=None, *, workspace=None):
    if not terminal():
        raise Blocked("Undo requires an interactive terminal.")
    repo = Workspace(Path.cwd() if workspace is None else workspace)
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


def run_interactive(ui, *, workspace=None, app_version=None):
    """Shared interactive controller for classic and CyberForge UIs."""
    from . import startup
    from .ui import StatusInfo

    if app_version is None:
        app_version = __version__
    cwd = Path.cwd()

    explicit_repo = None
    general_only = False
    if workspace is not None:
        if str(workspace).strip().lower() in ("none", "no-project", "off"):
            general_only = True
        else:
            try:
                candidate = Path(workspace).expanduser()
                if not candidate.is_absolute():
                    candidate = cwd / candidate
                explicit_repo = Workspace(candidate)
            except Failure as exc:
                ui.error(str(exc))
                raise typer.Exit(exc.code) from None
            except OSError:
                ui.error(
                    "Check workspace permissions and path.",
                    hint="Choose a readable ordinary project folder, or run without --workspace.",
                )
                raise typer.Exit(2) from None

    coordinator = startup.StartupCoordinator(
        ui,
        version=app_version,
        cwd=cwd,
        workspace_cls=Workspace,
    )
    try:
        outcome = coordinator.run(
            explicit_repo=explicit_repo, general_only=general_only
        )
    except KeyboardInterrupt:
        ui.end_stream()
        ui.status_line("Cancelled", "Startup cancelled.")
        ui.reset_cancel()
        raise typer.Exit(0) from None
    except EOFError:
        ui.end_stream()
        ui.reset_cancel()
        raise typer.Exit(0) from None
    except Failure as exc:
        ui.error(str(exc))
        raise typer.Exit(exc.code) from None
    except OSError:
        ui.error(
            "Check workspace permissions and configuration paths.",
            hint="Choose a readable ordinary workspace directory, then retry.",
        )
        raise typer.Exit(2) from None
    if outcome.error:
        ui.error(outcome.error)
        raise typer.Exit(outcome.exit_code or 1)
    if outcome.exit_code:
        raise typer.Exit(outcome.exit_code)
    if outcome.state != startup.READY or outcome.settings is None:
        ui.end_stream()
        ui.reset_cancel()
        raise typer.Exit(0)
    repo = outcome.repo
    cfg = outcome.settings
    mode = "ask"
    prior = ""
    prior_session = None
    session_model = None
    runtime_cache = {
        "state": "ready",
        "caps": tuple(sorted(outcome.caps)),
        "detail": "",
    }

    def publish_workspace():
        hook = getattr(ui, "set_workspace", None)
        if callable(hook):
            try:
                hook(str(repo.root) if repo is not None else None)
            except Exception:  # noqa: BLE001 - presentation metadata only
                return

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
            workspace=startup.workspace_display(repo),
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
        if welcome:
            # Startup already checked local readiness; reuse it for the banner.
            ui.welcome(status_info())
        else:
            refresh_runtime()
            ui.status(status_info())

    def show_doctor():
        refresh_runtime()
        ui.doctor(status_info())

    def select_model(name):
        nonlocal cfg, session_model
        allowed = getattr(ui, "can_select_model", None)
        if callable(allowed) and not allowed(name):
            return False
        root = repo.root if repo is not None else None
        try:
            candidate = load(root, model=name)
            caps = LocalModel(candidate).check()
        except Failure as exc:
            ui.error(str(exc))
            return False
        cfg = candidate
        session_model = name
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

    def switch_workspace(target_repo):
        nonlocal repo, cfg, mode, prior, prior_session
        root = target_repo.root if target_repo is not None else None
        try:
            candidate = load(root, model=session_model)
        except Failure as exc:
            ui.error(str(exc))
            return False
        try:
            caps = LocalModel(candidate).check()
            runtime_cache.update(state="ready", caps=tuple(sorted(caps)), detail="")
        except Failure as exc:
            ui.error(str(exc))
            ui.info("Workspace unchanged. Check the local model and try again.")
            refresh_runtime()
            return False
        repo = target_repo
        coordinator.current_repo = repo
        coordinator.current_root = root
        cfg = candidate
        mode = "ask"
        prior = ""
        prior_session = None
        ui.reset_cancel()
        publish_workspace()
        if repo is not None:
            setup_state.remember_workspace(repo.root)
            ui.success(
                f"Workspace set to {repo.root}. Context, plans and approvals "
                "were cleared; mode reset to ask."
            )
        else:
            ui.success(
                "Continuing without a project (general chat). Files, commands "
                "and Build are disabled; context was cleared and mode reset to ask."
            )
        return True

    def execute(task, task_mode, context, model_name=None):
        nonlocal prior, prior_session
        if repo is None:
            try:
                with _cancel_on_sigint(ui):
                    _, report = perform(
                        task,
                        model_name,
                        None,
                        "ask",
                        context,
                        ui=ui,
                        keep=True,
                        cancelled=ui.cancelled,
                    )
            finally:
                ui.reset_cancel()
            if report.code:
                refresh_runtime()
            prior = (
                f"Question: {clean(task)[:600]}\nAnswer: {clean(report.text)[:1000]}"
                if report.code == 0
                else ""
            )
            prior_session = None
            return
        try:
            with _cancel_on_sigint(ui):
                sid, report = perform(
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
        if report.code:
            refresh_runtime()
        prior_session = sid
        try:
            with closing(Store(repo.root)) as store:
                prior = store.summary(sid)[:1600]
        except (Failure, OSError, sqlite3.Error):
            prior = ""

    ui.set_status_provider(status_info)
    publish_workspace()
    show_status(welcome=True)
    while True:
        try:
            if runtime_cache["state"] == "unavailable":
                recovered = coordinator.ensure_ready(cfg)
                if recovered.state != startup.READY:
                    return
                cfg = recovered.settings
                runtime_cache.update(state="ready", caps=recovered.caps, detail="")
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
                    if repo is None and command in ("plan", "build"):
                        ui.info(
                            f"{command.capitalize()} requires a project workspace. "
                            "Use /workspace to open or create one; general chat "
                            "stays in ask mode."
                        )
                        continue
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
                        usage_hook = getattr(ui, "theme_usage", None)
                        if callable(usage_hook):
                            ui.info(usage_hook())
                        else:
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
                elif command == "workspace":
                    if not arg:
                        selected, target = coordinator.choose_workspace(initial=False)
                        if not selected:
                            ui.info("Workspace unchanged.")
                            continue
                        switch_workspace(target)
                        continue
                    if arg.lower() in ("none", "no-project", "off"):
                        switch_workspace(None)
                        continue
                    try:
                        raw_path = Path(arg).expanduser()
                        if not raw_path.is_absolute():
                            raw_path = Path.cwd() / raw_path
                        target = Workspace(raw_path)
                    except Failure as exc:
                        ui.error(str(exc))
                        continue
                    except OSError:
                        ui.error(
                            "Check the workspace path and permissions.",
                            hint="Choose an existing project folder with /workspace PATH.",
                        )
                        continue
                    switch_workspace(target)
                    continue
                elif command == "diff":
                    if repo is None:
                        ui.info(
                            "No project workspace. Use /workspace to open or create one."
                        )
                        continue
                    result = git(repo, True)
                    ui.diff(result.status, result.output)
                    continue
                elif command == "undo":
                    if repo is None:
                        ui.info(
                            "No project workspace. Use /workspace to open or create one."
                        )
                        continue
                    if mode != "build" or not arg:
                        ui.info(
                            "Undo is available in Build mode with /undo CHECKPOINT_ID."
                        )
                        continue
                    ui.success(
                        "Restored " + clean(undo_action(arg, ui, workspace=repo.root))
                    )
                    continue
                elif command == "sessions":
                    if repo is None:
                        ui.info(
                            "No project workspace. Use /workspace to open or create one."
                        )
                        continue
                    with closing(Store(repo.root)) as store:
                        store.prepare(repo, load(repo.root).retention_days)
                        rows = store.sessions()
                    ui.sessions(rows, workspace=str(repo.root))
                    continue
                elif command == "resume":
                    if repo is None:
                        ui.info(
                            "No project workspace. Use /workspace to open or create one."
                        )
                        continue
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
                    if repo is None:
                        ui.info(
                            "No project workspace. Use /workspace to open or create one."
                        )
                        continue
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


def _real_tty():
    """True only for real terminal streams, independent of test monkeypatches."""
    return _stdio_is_tty()


def _ui_mode(explicit=None):
    """Resolve --ui / FORGEAI_UI to ``cyberforge``, ``classic`` or None."""
    value = explicit if explicit is not None else os.environ.get("FORGEAI_UI", "")
    chosen = str(value or "").strip().lower()
    if chosen in ("cyberforge", "classic"):
        return chosen
    if explicit is not None:
        raise Failure("Choose --ui cyberforge or classic.", 2)
    return None


def _tui_environment_allows():
    from .ui import _env_flag

    theme = os.environ.get("FORGEAI_THEME", "").strip().lower()
    return not (
        "NO_COLOR" in os.environ
        or os.environ.get("TERM", "").strip().lower() == "dumb"
        or _env_flag("FORGEAI_REDUCED_COLOR")
        or theme == "plain"
    )


def _should_use_cyberforge(plain=None, pre_settings=None, explicit=None):
    """Route capable real terminals to CyberForge; fall back to classic."""
    mode = _ui_mode(explicit)
    if mode == "classic":
        return False
    if plain or (pre_settings is not None and not pre_settings.color):
        return False
    if not _tui_environment_allows():
        return False
    if not _real_tty():
        return False
    try:
        import textual  # noqa: F401
    except Exception:  # noqa: BLE001 - fall back to the classic interface
        return False
    return True


def interactive(plain=None, workspace=None, ui_mode=None):
    from .ui import TerminalUI

    try:
        root = None
        if workspace is None:
            root = Workspace(Path.cwd()).root
        elif str(workspace).strip().lower() not in ("none", "no-project", "off"):
            root = Workspace(Path(workspace).expanduser()).root
        pre_settings = load(root)
    except (Failure, OSError):
        try:
            pre_settings = load(None)
        except (Failure, OSError):
            pre_settings = None
    ui_plain = (
        True if plain or (pre_settings is not None and not pre_settings.color) else None
    )
    if _should_use_cyberforge(ui_plain, pre_settings, explicit=ui_mode):
        from .tui import run_cyberforge

        code = run_cyberforge(workspace=workspace, app_version=__version__)
        if code:
            raise typer.Exit(code)
        return
    ui = TerminalUI(plain=ui_plain)
    run_interactive(ui, workspace=workspace, app_version=__version__)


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
