"""Startup classification, onboarding and honest setup-progress reporting.

The coordinator never grants tool authority. It classifies which local
readiness requirement needs attention, presents only valid recovery options,
and reports real progress without inventing percentages, speeds or estimates.
"""

import os
import re
from dataclasses import dataclass
from pathlib import Path

from . import __version__, config, runtime, setup_state
from .config import DEFAULT_MODEL, Blocked, Failure, clean
from .model import LocalModel, ModelMissing, Unavailable, download_model
from .workspace import Workspace, prepare_new_workspace

READY = "READY"
FIRST_RUN = "FIRST_RUN"
SETUP_REQUIRED = "SETUP_REQUIRED"
RUNTIME_UNAVAILABLE = "RUNTIME_UNAVAILABLE"
MODEL_MISSING = "MODEL_MISSING"
WORKSPACE_SELECTION_REQUIRED = "WORKSPACE_SELECTION_REQUIRED"
RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
CANCELLED = "CANCELLED"

STATES = (
    READY,
    FIRST_RUN,
    SETUP_REQUIRED,
    RUNTIME_UNAVAILABLE,
    MODEL_MISSING,
    WORKSPACE_SELECTION_REQUIRED,
    RECOVERY_REQUIRED,
    CANCELLED,
)

STATUS_LABELS = (
    "Checking",
    "Ready",
    "Not installed",
    "Downloading",
    "Installing",
    "Starting",
    "Waiting for approval",
    "Failed",
    "Cancelled",
)

ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\))")


def _is_windows():
    return os.name == "nt"


MODEL_SIZE_NOTE = (
    "about 1.36 GB for the tested qwen3:1.7b Q4 variant (Apache-2.0; "
    "https://ollama.com/library/qwen3:1.7b)"
)


def classify_startup(
    *,
    config_status="ok",
    workspace_selected=True,
    runtime_ready=False,
    model_present=False,
    setup_done=False,
    fresh=True,
):
    """Return the explicit startup state for the current local signals.

    Configuration recovery and workspace selection come first because they
    must be resolved before private state or a workspace session is created.
    """
    if config_status in ("invalid", "unsafe"):
        return RECOVERY_REQUIRED
    if not workspace_selected:
        return WORKSPACE_SELECTION_REQUIRED
    if not runtime_ready:
        return RUNTIME_UNAVAILABLE
    if not model_present:
        return MODEL_MISSING
    if not setup_done:
        return FIRST_RUN if fresh else SETUP_REQUIRED
    return READY


def fresh_install(*, config_exists, setup_done):
    """Fresh means no user configuration and no completed setup record."""
    return not config_exists and not setup_done


def model_requirement_text(model):
    model = clean(str(model or DEFAULT_MODEL))
    if model == DEFAULT_MODEL:
        return (
            f"ForgeAI is configured for {model}, the tested default local model "
            f"({MODEL_SIZE_NOTE}). It runs through local Ollama on "
            "127.0.0.1:11434 with cloud access disabled. The download uses "
            "internet access to Ollama's model registry and at least 2 GiB free "
            "disk. No other model is downloaded or removed."
        )
    return (
        f"ForgeAI is configured for {model}. That model is not installed in local "
        "Ollama. Its download size depends on the model variant; local Ollama "
        "reports real progress and at least 2 GiB free disk is required. You can "
        "download this configured model with consent, install it with the "
        "official Ollama client, or choose an installed model for this session. "
        "ForgeAI never downloads alternatives or removes other models."
    )


def human_bytes(value):
    amount = float(max(0, int(value)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1000 or unit == "TB":
            return f"{amount:.0f} {unit}" if unit == "B" else f"{amount:.2f} {unit}"
        amount /= 1000
    return f"{int(value)} B"


_human_bytes = human_bytes


def progress_parts(update):
    """Return ``(label, detail, key)`` for one trusted Ollama pull update.

    Only numeric fields and a bounded status string are read. Percentages are
    computed only from real ``completed`` and ``total`` byte counts.
    """
    if not isinstance(update, dict):
        return "Downloading", "Waiting for local Ollama", ("waiting",)
    raw_status = ANSI.sub("", str(update.get("status") or ""))
    status = clean(raw_status).replace("\n", " ").strip()[:100]
    lowered = status.lower()
    if lowered == "success":
        label = "Ready"
    elif any(
        marker in lowered
        for marker in (
            "verifying",
            "writing manifest",
            "removing any unused",
            "using existing",
        )
    ):
        label = "Installing"
    else:
        label = "Downloading"
    completed = update.get("completed")
    total = update.get("total")
    has_completed = type(completed) is int and completed >= 0
    has_total = type(total) is int and total > 0
    detail = status or "Contacting local Ollama"
    bucket = None
    if has_completed and has_total:
        percent = min(100, completed * 100 // total)
        bucket = percent // 5
        detail = (
            f"{detail} - {human_bytes(completed)} of {human_bytes(total)} ({percent}%)"
        )
    elif has_completed:
        detail = f"{detail} - {human_bytes(completed)} received"
    key = (label, lowered, bucket)
    return label, detail, key


class ProgressReporter:
    """Throttle pull updates to phase changes and 5% completion buckets."""

    def __init__(self, ui, status_method=None):
        self.ui = ui
        self._status = status_method or ui.status_line
        self._last = None
        self.last = None

    def __call__(self, update):
        label, detail, key = progress_parts(update)
        if key == self._last:
            return
        self._last = key
        self.last = (label, detail)
        self._status(label, detail)


class InstallerProgress:
    """Report real installer download bytes with throttled, honest status."""

    def __init__(self, ui, status_method=None):
        self.ui = ui
        self._status = status_method or ui.status_line
        self._bucket = None
        self.last = None

    def __call__(self, done, total):
        done = max(0, int(done))
        total = max(0, int(total or 0))
        if total:
            percent = min(100, done * 100 // total)
            key = ("percent", percent // 5)
            if key == self._bucket:
                return
            self._bucket = key
            detail = (
                f"Official Ollama installer - {human_bytes(done)} of "
                f"{human_bytes(total)} ({percent}%)"
            )
        else:
            key = ("bytes", done // (5 * 1024 * 1024))
            if key == self._bucket:
                return
            self._bucket = key
            detail = (
                f"Official Ollama installer - {human_bytes(done)} received; "
                "total size unknown"
            )
        self.last = ("Downloading", detail)
        self._status("Downloading", detail)


def safe_choice(options):
    """Normalize menu options to ``(key, label, detail)`` tuples."""
    result = []
    for option in options:
        if isinstance(option, (tuple, list)):
            if len(option) == 2:
                key, label = option
                detail = ""
            elif len(option) == 3:
                key, label, detail = option
            else:
                continue
        else:
            key, label, detail = option, str(option), ""
        result.append((str(key), clean(str(label)), clean(str(detail))))
    return result


def workspace_display(repo):
    return str(repo.root) if repo is not None else "No project (general chat)"


def model_cache_key(model):
    return Path(str(model)).name


@dataclass
class StartupOutcome:
    state: str
    repo: object = None
    settings: object = None
    caps: tuple[str, ...] = ()
    error: str = ""
    exit_code: int = 0
    cancelled: bool = False


class StartupCoordinator:
    """Interactive first-run, recovery and workspace selection flow."""

    def __init__(
        self,
        ui,
        *,
        version=None,
        cwd=None,
        workspace_cls=Workspace,
        load_settings=None,
        model_cls=LocalModel,
        runtime_module=runtime,
        config_module=config,
        setup_module=setup_state,
        prepare_new=prepare_new_workspace,
    ):
        self.ui = ui
        self.version = clean(str(version or __version__))
        self.cwd = Path(cwd) if cwd is not None else Path.cwd()
        self.workspace_cls = workspace_cls
        self.load_settings = load_settings or (
            lambda root, model=None: config_module.load(root, model=model)
        )
        self.model_cls = model_cls
        self.runtime = runtime_module
        self.config = config_module
        self.setup_module = setup_module
        self.prepare_new = prepare_new
        self.workspace_issue = ""
        self.current_root = None
        self.current_repo = None
        self._diagnostic_model = ""

    # -- workspace selection -------------------------------------------------

    def _current_workspace(self):
        try:
            return self.workspace_cls(self.cwd)
        except Failure as exc:
            self.workspace_issue = str(exc)
            return None
        except OSError:
            self.workspace_issue = "Check workspace permissions and path."
            return None

    def _valid_recent_workspaces(self):
        result = []
        seen = set()
        try:
            entries = self.setup_module.load_recent_workspaces()
        except (Failure, OSError, ValueError):
            entries = []
        for entry in entries:
            try:
                repo = self.workspace_cls(entry)
            except (Failure, OSError):
                continue
            key = os.path.normcase(str(repo.root))
            if key in seen:
                continue
            seen.add(key)
            result.append(repo)
        return result

    def choose_workspace(self, *, initial):
        """Return ``(selected, repo)``; ``repo`` is None for no-project chat."""
        ui = self.ui
        while True:
            options = [
                (
                    "none",
                    "Continue without a project",
                    "General chat only; files, commands and Build stay off",
                )
            ]
            current = self._current_workspace()
            if current is not None:
                options.append(("current", "Open current directory", str(current.root)))
            options.append(
                (
                    "existing",
                    "Open an existing project",
                    "Enter a project folder path",
                )
            )
            options.append(
                (
                    "new",
                    "Create a new project",
                    "Enter a new folder path; created only after confirmation",
                )
            )
            recents = self._valid_recent_workspaces()
            if recents:
                options.append(
                    (
                        "recent",
                        "Open a recent workspace",
                        f"{len(recents)} available",
                    )
                )
            options.append(
                (
                    "exit",
                    "Exit",
                    "Close ForgeAI" if initial else "Close this menu",
                )
            )
            intro = (
                self.workspace_issue
                if initial
                else "Switch project workspace; active context, plans and "
                "approvals are cleared."
            )
            choice = ui.choose(
                "Choose a workspace",
                safe_choice(options),
                intro=intro,
            )
            if choice is None:
                return False, None
            if choice == "none":
                return True, None
            if choice == "exit":
                return (False, None) if initial else (False, current)
            if choice == "current":
                if current is not None:
                    return True, current
                ui.error("The current directory is not a valid project workspace.")
                continue
            if choice == "recent":
                recent_options = [
                    (
                        str(repo.root),
                        clean(repo.root.name) or str(repo.root),
                        str(repo.root.parent),
                    )
                    for repo in recents
                ]
                picked = ui.choose(
                    "Recent workspaces",
                    safe_choice(recent_options),
                    intro="Only existing valid workspaces are listed.",
                )
                if not picked:
                    continue
                try:
                    return True, self.workspace_cls(picked)
                except Failure as exc:
                    ui.error(str(exc))
                except OSError:
                    ui.error("Check workspace permissions and path.")
                continue
            if choice in ("existing", "new"):
                prompt = (
                    "Project folder path: "
                    if choice == "existing"
                    else "New project folder path: "
                )
                raw = ui.ask_path(prompt)
                if not raw:
                    ui.info("No path entered.")
                    continue
                try:
                    raw_path = Path(raw).expanduser()
                    if not raw_path.is_absolute():
                        raw_path = self.cwd / raw_path
                    if choice == "new":
                        target = self.prepare_new(raw_path)
                        if not ui.confirm(f"Create new project folder {target}?"):
                            ui.info("Project folder was not created.")
                            continue
                        target.mkdir(mode=0o700)
                        repo = self.workspace_cls(target)
                    else:
                        repo = self.workspace_cls(raw_path)
                except Failure as exc:
                    ui.error(str(exc))
                    continue
                except OSError:
                    ui.error(
                        "Check the project folder path and permissions; nothing "
                        "was changed."
                    )
                    continue
                return True, repo

    # -- recovery helpers ----------------------------------------------------

    def _recover_config(self, status, detail):
        ui = self.ui
        if status == "unsafe":
            ui.error(
                detail or "The user configuration file is unsafe to read.",
                hint="Fix the file location or permissions outside ForgeAI.",
            )
            return False
        choice = ui.choose(
            "Configuration needs recovery",
            safe_choice(
                [
                    (
                        "recover",
                        "Back up the invalid file and continue with defaults",
                        "The original contents are kept under a new name",
                    ),
                    ("exit", "Exit", "Close ForgeAI"),
                ]
            ),
            intro=(
                (clean(detail) + " " if detail else "")
                + "ForgeAI will not overwrite or delete the invalid file."
            ),
        )
        if choice != "recover":
            return False
        try:
            self.config.backup_corrupt_user_config(lambda action: ui.confirm(action))
        except Failure as exc:
            ui.info(str(exc))
            return False
        except OSError:
            ui.error("The configuration file could not be moved; nothing changed.")
            return False
        ui.success(
            "The invalid configuration was kept as a backup; continuing with "
            "validated defaults."
        )
        return True

    def _show_diagnostics(self, detail=""):
        probe = self.runtime.probe_server()
        lines = [
            "Configuration: schema/status checked locally; secrets are never shown",
            f"Configured model: {clean(self.current_model())}",
            self.runtime.runtime_summary(probe),
            "Ollama executable: "
            + ("found" if self.runtime.find_ollama() else "not found"),
            self.runtime.runtime_log_hint(),
        ]
        if detail:
            lines.append("Last check: " + clean(detail)[:300])
        self.ui.diagnostics(lines)

    def current_model(self):
        return self._diagnostic_model

    def _missing_ollama_flow(self):
        ui = self.ui
        ui.onboarding(
            self.version,
            "Ollama is not installed",
            "ForgeAI uses only local Ollama on http://127.0.0.1:11434 with "
            "cloud disabled. Official source: https://ollama.com/download. "
            "ForgeAI can download the official Windows installer from "
            "ollama.com, verify its Authenticode signature, and ask before "
            "running it. Nothing is installed silently; existing models are kept.",
        )
        options = []
        if _is_windows():
            options.append(
                (
                    "download",
                    "Download official Ollama installer",
                    "From ollama.com; Authenticode signature verified before use",
                )
            )
        options.append(
            (
                "page",
                "Open official download page",
                self.runtime.OFFICIAL_PAGE,
            )
        )
        options.append(("exit", "Exit", "Close ForgeAI"))
        choice = ui.choose("Install Ollama", safe_choice(options))
        if choice is None:
            return "continue"
        if choice == "exit":
            return "exit"
        if choice == "page":
            self.runtime.open_official_download_page()
            ui.info(
                f"Open {self.runtime.OFFICIAL_PAGE} to install Ollama, then "
                "choose Retry check."
            )
            return "continue"
        if choice == "download":
            if not ui.confirm(
                "Download the official Ollama installer from https://ollama.com/download? "
                "Allow several GB for download and installation. ForgeAI saves "
                "OllamaSetup.exe privately, verifies the GitHub release SHA-256 "
                "and checks its publisher before offering to run it."
            ):
                ui.status_line("Cancelled", "Ollama installer download declined.")
                return "continue"
            installer_dir = Path(self.config.RUNTIME) / "installers"
            reporter = InstallerProgress(ui)
            try:
                result = self.runtime.download_official_installer(
                    installer_dir,
                    progress=reporter,
                    cancelled=ui.cancelled,
                    timeout=600,
                )
            except KeyboardInterrupt:
                ui.status_line(
                    "Cancelled", "Ollama installer download cancelled; nothing was run."
                )
                return "continue"
            except (Failure, OSError) as exc:
                message = (
                    str(exc)
                    if isinstance(exc, Failure)
                    else "Check installer storage permissions and disk space, then retry."
                )
                ui.status_line("Failed", message)
                ui.error(message)
                return "continue"
            ui.status_line(
                "Ready",
                f"Verified official Ollama installer ({human_bytes(result['bytes'])})",
            )
            if not ui.confirm(
                "Run the verified Ollama installer now? This also creates "
                "~/.ollama/server.json with cloud disabled if missing. Existing "
                "settings are kept. The new setting remains if you cancel setup. "
                "Finish installation, then choose Start local Ollama."
            ):
                ui.info("The verified installer was saved but not run.")
                return "continue"
            ui.status_line(
                "Waiting for approval", "Run the verified official Ollama installer"
            )
            try:
                self.runtime.launch_official_installer(
                    result["path"], expected_sha256=result["sha256"]
                )
            except Failure as exc:
                ui.error(str(exc))
                return "continue"
            except OSError:
                ui.error("The Ollama installer could not be started.")
                return "continue"
            ui.status_line(
                "Installing",
                "Finish the official installer, then choose Start local Ollama",
            )
            return "retry"
        return "continue"

    def _runtime_recovery_flow(self, detail):
        ui = self.ui
        while True:
            choice = ui.choose(
                "Local Ollama is not ready",
                safe_choice(
                    [
                        (
                            "start",
                            "Start local Ollama",
                            "App-managed server on 127.0.0.1:11434 with cloud disabled",
                        ),
                        (
                            "retry",
                            "Retry check",
                            "Check local Ollama and the configured model again",
                        ),
                        (
                            "diagnostics",
                            "Diagnostics",
                            "Show readiness details without secrets",
                        ),
                        ("exit", "Exit", "Close ForgeAI"),
                    ]
                ),
                intro=(
                    "ForgeAI needs local Ollama on http://127.0.0.1:11434 with "
                    "cloud disabled. Existing external servers are never stopped. "
                    + clean(detail or "Local Ollama runtime unavailable.")
                ),
            )
            if choice is None:
                return "cancelled"
            if choice == "exit":
                return "exit"
            if choice == "retry":
                return "retry"
            if choice == "diagnostics":
                self._show_diagnostics(detail)
                continue
            if choice == "start":
                try:
                    self.runtime.ensure_local_runtime(
                        cancelled=ui.cancelled,
                        status=ui.status_line,
                    )
                except self.runtime.RuntimeMissing:
                    action = self._missing_ollama_flow()
                    if action == "retry":
                        return "retry"
                    if action == "exit":
                        return "exit"
                    continue
                except KeyboardInterrupt:
                    ui.status_line(
                        "Cancelled",
                        "Ollama startup cancelled; no managed server was left running.",
                    )
                    return "cancelled"
                except Failure as exc:
                    ui.status_line("Failed", str(exc))
                    ui.error(str(exc))
                    continue
                else:
                    return "retry"

    def _finish_ready(self, holder, caps):
        settings = holder["settings"]
        label = "tools" if "tools" in caps else "chat only"
        self.ui.status_line("Ready", f"Local Ollama + {settings.model} ready ({label})")
        try:
            self.setup_module.mark_setup_complete(settings)
        except (Failure, OSError, ValueError) as exc:
            self.ui.info(
                "Setup could not be recorded locally: "
                + clean(str(exc))
                + ". You can continue; check local state permissions."
            )
        return StartupOutcome(
            READY,
            repo=self.current_repo,
            settings=settings,
            caps=tuple(sorted(caps)),
        )

    def _choose_installed_model(self, installed, current):
        ui = self.ui
        options = [
            (
                name,
                name,
                "installed local model" + (" (current)" if name == current else ""),
            )
            for name in installed
        ]
        return ui.choose(
            "Choose an installed model for this session",
            safe_choice(options),
            intro="Only models already present in local Ollama are listed.",
        )

    def _model_missing_flow(self, holder):
        ui = self.ui
        settings = holder["settings"]
        name = settings.model
        self._diagnostic_model = name
        while True:
            try:
                installed = self.model_cls.models()
            except Failure:
                return "retry", None
            explanation = model_requirement_text(name)
            others = [item for item in installed if item != name]
            options = [
                (
                    "download",
                    f"Download {name} with local Ollama",
                    "Streams real progress; requires explicit approval",
                )
            ]
            if others:
                options.append(
                    (
                        "choose",
                        "Use an installed model for this session",
                        ", ".join(others[:4]),
                    )
                )
            options.append(("retry", "Retry check", "Check installed models again"))
            options.append(("exit", "Exit", "Close ForgeAI"))
            choice = ui.choose(
                f"Model not installed: {name}",
                safe_choice(options),
                intro=explanation,
            )
            if choice is None:
                return "cancelled", None
            if choice == "exit":
                return "exit", None
            if choice == "retry":
                return "retry", None
            if choice == "choose":
                picked = self._choose_installed_model(others, name)
                if not picked:
                    continue
                try:
                    candidate = self.load_settings(self.current_root, model=picked)
                    caps = self.model_cls(candidate).check()
                except ModelMissing:
                    ui.error("That model is not installed in local Ollama.")
                    continue
                except Failure as exc:
                    ui.error(str(exc))
                    continue
                holder["settings"] = candidate
                ui.status_line("Ready", f"Using installed model {candidate.model}")
                return "ready", caps
            if choice == "download":
                ui.status_line(
                    "Waiting for approval", f"Download {name} with local Ollama"
                )
                try:
                    download_model(
                        name,
                        ui.approve,
                        progress=ProgressReporter(ui),
                        cancelled=ui.cancelled,
                    )
                    ui.status_line("Installing", f"Verifying {name} in local Ollama")
                    caps = self.model_cls(settings).check()
                except KeyboardInterrupt:
                    ui.status_line(
                        "Cancelled",
                        "Model download cancelled; no model was removed.",
                    )
                    continue
                except ModelMissing:
                    ui.status_line(
                        "Failed", f"{name} is still not installed; retry download."
                    )
                    continue
                except Blocked as exc:
                    if "declined" in str(exc).lower():
                        ui.status_line("Cancelled", str(exc))
                        ui.info("Model download was declined; nothing changed.")
                    else:
                        ui.status_line("Failed", str(exc))
                        ui.error(str(exc))
                    continue
                except Failure as exc:
                    ui.status_line("Failed", str(exc))
                    ui.error(str(exc))
                    continue
                ui.status_line(
                    "Ready", f"{name} installed and verified in local Ollama"
                )
                return "ready", caps

    def ensure_ready(self, settings):
        """Gate initial and subsequent prompts on verified local readiness."""
        return self._ensure_ready({"settings": settings})

    def _ensure_ready(self, holder):
        ui = self.ui
        auto_start = _is_windows() and self.setup_module.setup_complete()
        while True:
            self._diagnostic_model = holder["settings"].model
            ui.status_line(
                "Checking",
                f"Checking local Ollama and configured model {holder['settings'].model}",
            )
            try:
                caps = self.model_cls(holder["settings"]).check()
            except ModelMissing:
                ui.status_line(
                    "Failed",
                    f"{holder['settings'].model} is not installed in local Ollama.",
                )
                action, caps = self._model_missing_flow(holder)
                if action == "ready":
                    return self._finish_ready(holder, caps)
                if action == "cancelled":
                    return StartupOutcome(
                        CANCELLED, settings=holder["settings"], cancelled=True
                    )
                if action == "exit":
                    return StartupOutcome(MODEL_MISSING, settings=holder["settings"])
                continue
            except Unavailable as exc:
                detail = str(exc) or "Local Ollama runtime unavailable."
                if auto_start:
                    auto_start = False
                    status = self.runtime.probe_server()
                    if status.kind == "unreachable" and self.runtime.find_ollama():
                        try:
                            self.runtime.ensure_local_runtime(
                                cancelled=ui.cancelled,
                                status=ui.status_line,
                                automatic=True,
                            )
                        except Failure as error:
                            detail = str(error)
                        except KeyboardInterrupt:
                            ui.status_line("Cancelled", "Ollama startup cancelled.")
                            return StartupOutcome(
                                CANCELLED, settings=holder["settings"], cancelled=True
                            )
                        else:
                            continue
                ui.status_line("Failed", detail)
                action = self._runtime_recovery_flow(detail)
                if action == "cancelled":
                    return StartupOutcome(
                        CANCELLED, settings=holder["settings"], cancelled=True
                    )
                if action == "exit":
                    return StartupOutcome(
                        RUNTIME_UNAVAILABLE, settings=holder["settings"]
                    )
                continue
            except Failure as exc:
                ui.status_line("Failed", str(exc))
                return StartupOutcome(
                    CANCELLED,
                    settings=holder["settings"],
                    error=str(exc),
                    exit_code=exc.code,
                )
            else:
                return self._finish_ready(holder, caps)

    # -- main entry ----------------------------------------------------------

    def run(self, *, explicit_repo=None, general_only=False):
        ui = self.ui
        self.current_repo = explicit_repo
        # 1. Configuration recovery for the user configuration only.
        cfg_status, cfg_detail = self.config.inspect_user_config()
        if cfg_status in ("invalid", "unsafe"):
            ui.onboarding(
                self.version,
                "Configuration needs attention",
                cfg_detail or "The user configuration file could not be validated.",
            )
            if not self._recover_config(cfg_status, cfg_detail):
                return StartupOutcome(
                    RECOVERY_REQUIRED,
                    exit_code=4 if cfg_status == "unsafe" else 0,
                )
            cfg_status, cfg_detail = self.config.inspect_user_config()
            if cfg_status in ("invalid", "unsafe"):
                return StartupOutcome(
                    RECOVERY_REQUIRED,
                    error="User configuration is still invalid; fix it outside ForgeAI.",
                    exit_code=4,
                )
        # 2. Concise, branded, resumable onboarding heading.
        setup_done = self.setup_module.setup_complete()
        config_exists = os.path.lexists(self.config.USER_CONFIG)
        fresh = fresh_install(config_exists=config_exists, setup_done=setup_done)
        if not setup_done:
            if fresh:
                ui.onboarding(
                    self.version,
                    "Welcome to ForgeAI",
                    "One-time local setup: local Ollama on 127.0.0.1:11434, "
                    "cloud disabled, configured local model. Existing settings "
                    "and models are reused; nothing is installed silently.",
                )
            else:
                ui.onboarding(
                    self.version,
                    "Finish setup for ForgeAI",
                    "Checking local runtime, model and workspace. Existing "
                    "configuration, projects, models and history are kept.",
                )
        # 3. Workspace resolution or explicit selection.
        repo = explicit_repo
        if general_only:
            repo = None
        else:
            if repo is None:
                repo = self._current_workspace()
            if repo is None:
                selected, repo = self.choose_workspace(initial=True)
                if not selected:
                    return StartupOutcome(CANCELLED, cancelled=True)
        self.current_repo = repo
        self.current_root = repo.root if repo is not None else None
        if repo is not None:
            self.setup_module.remember_workspace(repo.root)
        # 4. Load validated settings for the chosen workspace/no-project mode.
        try:
            settings = self.load_settings(repo.root if repo is not None else None)
        except Failure as exc:
            return StartupOutcome(
                RECOVERY_REQUIRED,  # project config cannot be migrated safely
                error=str(exc),
                exit_code=exc.code,
            )
        except OSError:
            return StartupOutcome(
                RECOVERY_REQUIRED,
                error="Check configuration paths and permissions.",
                exit_code=2,
            )
        # 5. Readiness with safe runtime/model recovery; mark complete last.
        return self._ensure_ready({"settings": settings})
