"""Terminal entry point."""

import json
import sys
from importlib.metadata import version
from pathlib import Path

import typer

from .config import Failure, clean, load
from .context import build
from .model import LocalModel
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


@app.command()
def run(task: str, model: str | None = None, workspace: Path = Path(".")):
    """Ask the local model."""
    repo = Workspace(workspace)
    settings = load(repo.root, model=model)
    LocalModel(settings).chat(
        build(task, settings, repo.snippets(task)),
        emit=lambda s: typer.echo(clean(s), nl=False),
    )
    typer.echo()


def main():
    try:
        code = app(standalone_mode=False)
        if isinstance(code, int):
            sys.exit(code)
    except Failure as exc:
        typer.echo(clean(str(exc)), err=True)
        sys.exit(exc.code)
    except (KeyboardInterrupt, typer.Abort):
        sys.exit(130)
    except (OSError, typer.exceptions.TyperException) as exc:
        typer.echo(f"Check arguments and workspace ({type(exc).__name__}).", err=True)
        sys.exit(2)
