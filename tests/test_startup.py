"""Offline tests for startup states, onboarding, recovery and progress reporting."""

from collections import deque
from pathlib import Path
from types import SimpleNamespace

import pytest

from forgeai import config, runtime, setup_state, startup
from forgeai.config import Blocked, Failure, Settings
from forgeai.model import ModelMissing, Unavailable
from forgeai.workspace import Workspace, prepare_new_workspace


class FakeUI:
    def __init__(self, choices=(), confirms=(), paths=(), cancelled=False, strict=True):
        self.choices = deque(choices)
        self.strict = strict
        self.confirms = deque(confirms)
        self.paths = deque(paths)
        self.statuses = []
        self.onboarding_calls = []
        self.errors = []
        self.infos = []
        self.successes = []
        self.choosers = []
        self.questions = []
        self.diagnostic_calls = []
        self._cancelled = cancelled

    def cancelled(self):
        return self._cancelled

    def approve(self, action):
        self.questions.append(action)
        return bool(self.confirms.popleft()) if self.confirms else False

    def choose(self, title, options, *, intro="", allow_cancel=True):
        self.choosers.append((title, options, intro))
        if not self.choices:
            return None
        choice = self.choices.popleft()
        keys = [option[0] for option in options]
        if callable(choice):
            choice = choice(title, options, intro)
        if self.strict and choice is not None and choice not in keys:
            raise AssertionError(f"choice {choice!r} not in {keys}")
        return choice

    def confirm(self, question):
        self.questions.append(question)
        return bool(self.confirms.popleft()) if self.confirms else False

    def ask_path(self, prompt):
        self.questions.append(prompt)
        return self.paths.popleft() if self.paths else ""

    def onboarding(self, version, title, detail=""):
        self.onboarding_calls.append((version, title, detail))

    def status_line(self, label, detail=""):
        self.statuses.append((label, detail))

    def info(self, text):
        self.infos.append(text)

    def success(self, text):
        self.successes.append(text)

    def error(self, text, **kwargs):
        self.errors.append((text, kwargs))

    def diagnostics(self, lines):
        self.diagnostic_calls.append(list(lines))


class FakeRuntime:
    RuntimeMissing = runtime.RuntimeMissing
    OFFICIAL_PAGE = runtime.OFFICIAL_PAGE

    def __init__(self, probe=None):
        self.ensure_result = runtime.RuntimeStatus(
            "ready", version="1.0.0", cloud_disabled=True
        )
        self.ensure_error = None
        self.ensure_calls = []
        self.download_result = {
            "path": Path("OllamaSetup.exe"),
            "bytes": 2048,
            "sha256": "abc",
            "signer": "CN=Ollama",
        }
        self.download_error = None
        self.download_calls = []
        self.download_steps = ()
        self.launch_error = None
        self.launched = []
        self.opened = 0
        self.exe_found = True
        self.probe = probe or (
            lambda: runtime.RuntimeStatus(
                "ready", version="1.0.0", cloud_disabled=True, managed=True
            )
        )

    def ensure_local_runtime(self, *, cancelled, status, automatic=False):
        self.ensure_calls.append((cancelled, status, automatic))
        if self.ensure_error is not None:
            raise self.ensure_error
        return self.ensure_result

    def download_official_installer(self, dest, *, progress, cancelled, timeout):
        self.download_calls.append((dest, progress, cancelled, timeout))
        for done, total in self.download_steps:
            progress(done, total)
        if self.download_error is not None:
            raise self.download_error
        return self.download_result

    def launch_official_installer(self, path, *, expected_sha256):
        assert expected_sha256 == self.download_result["sha256"]
        self.launched.append(path)
        if self.launch_error is not None:
            raise self.launch_error
        return True

    def open_official_download_page(self):
        self.opened += 1
        return True

    def probe_server(self):
        return self.probe()

    def runtime_summary(self, status):
        return runtime.runtime_summary(status)

    def find_ollama(self):
        return Path("ollama.exe") if self.exe_found else None

    def runtime_log_hint(self):
        return runtime.runtime_log_hint()


def outcome_value(value):
    if isinstance(value, BaseException):
        raise value
    return value


def default_check(_model):
    return {"completion", "tools"}


def make_model(check=None, installed=()):
    selected = check or default_check
    names = installed

    class FakeModel:
        def __init__(self, settings):
            self.settings = settings

        @staticmethod
        def models():
            return outcome_value(names() if callable(names) else list(names))

        def check(self):
            return outcome_value(selected(self))

    return FakeModel


def make_coordinator(
    tmp_path,
    ui=None,
    *,
    cwd=None,
    check=None,
    installed=(),
    runtime_obj=None,
    load_settings=None,
    config_module=config,
    setup_module=setup_state,
    prepare_new=prepare_new_workspace,
    workspace_cls=Workspace,
):
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    ui = ui or FakeUI()
    rt = runtime_obj or FakeRuntime()
    coordinator = startup.StartupCoordinator(
        ui,
        version="0.1.1",
        cwd=cwd or project,
        workspace_cls=workspace_cls,
        load_settings=load_settings
        or (lambda root, model=None: config.load(root, model=model)),
        model_cls=make_model(check, installed),
        runtime_module=rt,
        config_module=config_module,
        setup_module=setup_module,
        prepare_new=prepare_new,
    )
    return coordinator, ui, rt, project


def test_startup_constants_and_states_are_explicit():
    assert startup.STATES == (
        "READY",
        "FIRST_RUN",
        "SETUP_REQUIRED",
        "RUNTIME_UNAVAILABLE",
        "MODEL_MISSING",
        "WORKSPACE_SELECTION_REQUIRED",
        "RECOVERY_REQUIRED",
        "CANCELLED",
    )
    assert startup.STATUS_LABELS == (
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


@pytest.mark.parametrize(
    ("signals", "expected"),
    [
        ({"config_status": "invalid"}, startup.RECOVERY_REQUIRED),
        ({"config_status": "unsafe"}, startup.RECOVERY_REQUIRED),
        ({"workspace_selected": False}, startup.WORKSPACE_SELECTION_REQUIRED),
        ({"runtime_ready": False}, startup.RUNTIME_UNAVAILABLE),
        ({"model_present": False}, startup.MODEL_MISSING),
        ({"setup_done": True}, startup.READY),
        ({"fresh": True}, startup.FIRST_RUN),
        ({"fresh": False}, startup.SETUP_REQUIRED),
    ],
)
def test_classify_startup_prioritizes_prerequisites(signals, expected):
    base = {
        "config_status": "ok",
        "workspace_selected": True,
        "runtime_ready": True,
        "model_present": True,
        "setup_done": False,
        "fresh": True,
    }
    assert startup.classify_startup(**(base | signals)) == expected


def test_fresh_install_requires_no_config_and_no_setup_record():
    assert startup.fresh_install(config_exists=False, setup_done=False) is True
    assert startup.fresh_install(config_exists=True, setup_done=False) is False
    assert startup.fresh_install(config_exists=False, setup_done=True) is False


def test_model_requirement_text_names_model_license_size_and_limits():
    default = startup.model_requirement_text(config.DEFAULT_MODEL)
    assert config.DEFAULT_MODEL in default
    assert "Apache-2.0" in default and "1.36 GB" in default
    assert "127.0.0.1:11434" in default and "cloud" in default
    assert "No other model is downloaded or removed" in default
    custom = startup.model_requirement_text("custom:7b")
    assert "custom:7b" in custom
    assert "never downloads alternatives or removes other models" in custom
    assert "Size" not in custom or "depends" in custom


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (-5, "0 B"),
        (0, "0 B"),
        (999, "999 B"),
        (1000, "1.00 KB"),
        (1_500_000, "1.50 MB"),
        (2_500_000_000, "2.50 GB"),
        (5 * 1000**4, "5.00 TB"),
    ],
)
def test_human_bytes_uses_decimal_units(value, expected):
    assert startup.human_bytes(value) == expected


def test_progress_parts_reports_only_real_values():
    assert startup.progress_parts("not a dict") == (
        "Downloading",
        "Waiting for local Ollama",
        ("waiting",),
    )
    assert startup.progress_parts({})[0] == "Downloading"
    for status in (
        "verifying sha256 digest",
        "writing manifest",
        "removing any unused layers",
        "using existing layer",
    ):
        label, detail, _ = startup.progress_parts({"status": status})
        assert label == "Installing" and detail == status
    label, detail, key = startup.progress_parts({"status": "success"})
    assert (
        label == "Ready" and detail == "success" and key == ("Ready", "success", None)
    )

    update = {
        "status": "pulling manifest\n\x1b[31m",
        "completed": 50,
        "total": 200,
        "digest": "ignored",
    }
    label, detail, key = startup.progress_parts(update)
    assert label == "Downloading"
    assert detail == "pulling manifest - 50 B of 200 B (25%)"
    assert key == ("Downloading", "pulling manifest", 5)

    label, detail, key = startup.progress_parts(
        {"status": "pulling", "completed": 1500, "total": 0}
    )
    assert label == "Downloading" and "1.50 KB received" in detail
    assert key[2] is None

    # Boolean or negative numeric values are not treated as byte counts.
    label, detail, _ = startup.progress_parts(
        {"status": "pulling", "completed": True, "total": -5}
    )
    assert detail == "pulling"
    assert startup.progress_parts({"status": "x" * 300})[1].__len__() <= 100


def test_progress_reporter_throttles_by_phase_and_bucket():
    ui = FakeUI()
    reporter = startup.ProgressReporter(ui)
    updates = [
        {"status": "pulling", "completed": 0, "total": 100},
        {"status": "pulling", "completed": 2, "total": 100},
        {"status": "pulling", "completed": 6, "total": 100},
        {"status": "pulling", "completed": 10, "total": 100},
        {"status": "verifying", "completed": 100, "total": 100},
        {"status": "success"},
        {"status": "success"},
    ]
    for update in updates:
        reporter(update)
    assert ui.statuses == [
        ("Downloading", "pulling - 0 B of 100 B (0%)"),
        ("Downloading", "pulling - 6 B of 100 B (6%)"),
        ("Downloading", "pulling - 10 B of 100 B (10%)"),
        ("Installing", "verifying - 100 B of 100 B (100%)"),
        ("Ready", "success"),
    ]
    assert reporter.last == ("Ready", "success")


def test_installer_progress_known_and_unknown_totals():
    ui = FakeUI()
    reporter = startup.InstallerProgress(ui)
    for done, total in (
        (0, 1000),
        (10, 1000),
        (1000, 1000),
        (1000, 0),
        (1_000_000, 0),
    ):
        reporter(done, total)
    assert ui.statuses == [
        ("Downloading", "Official Ollama installer - 0 B of 1.00 KB (0%)"),
        ("Downloading", "Official Ollama installer - 1.00 KB of 1.00 KB (100%)"),
        (
            "Downloading",
            "Official Ollama installer - 1.00 KB received; total size unknown",
        ),
    ]
    assert reporter.last[0] == "Downloading"


def test_safe_choice_normalizes_and_cleans():
    options = [
        ("key", "Label", "Detail"),
        ("two", "Only two"),
        "plain",
        ("bad",),
        ("also", "bad", "len", "ignored"),
    ]
    assert startup.safe_choice(options) == [
        ("key", "Label", "Detail"),
        ("two", "Only two", ""),
        ("plain", "plain", ""),
    ]


def test_workspace_display_and_model_cache_key(tmp_path):
    assert startup.workspace_display(None) == "No project (general chat)"
    repo = SimpleNamespace(root=tmp_path / "demo")
    assert startup.workspace_display(repo) == str(tmp_path / "demo")
    assert startup.model_cache_key("qwen3:1.7b") == "qwen3:1.7b"
    assert startup.model_cache_key("registry/ns/model:tag") == "model:tag"


def test_run_happy_path_marks_setup_complete_and_remembers_workspace(tmp_path):
    coordinator, ui, rt, project = make_coordinator(tmp_path, installed=["qwen3:1.7b"])
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert outcome.repo.root == project.resolve()
    assert outcome.settings.model == config.DEFAULT_MODEL
    assert outcome.caps == ("completion", "tools")
    assert outcome.exit_code == 0 and outcome.error == ""
    assert ui.onboarding_calls[0][1] == "Welcome to ForgeAI"
    assert [label for label, _ in ui.statuses] == ["Checking", "Ready"]
    assert setup_state.setup_complete() is True
    record = config.read_private_json(config.SETUP_FILE)
    assert record["model"] == config.DEFAULT_MODEL
    assert setup_state.load_recent_workspaces() == [str(project.resolve())]
    assert ui.errors == []
    assert rt.ensure_calls == []


def test_run_second_time_resumes_without_fresh_onboarding(tmp_path):
    coordinator, ui, _, project = make_coordinator(tmp_path)
    assert coordinator.run().state == startup.READY
    ui.onboarding_calls.clear()
    ui.statuses.clear()
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert ui.onboarding_calls == []
    assert setup_state.load_recent_workspaces() == [str(project.resolve())]


def test_run_with_setup_record_but_no_config_is_not_fresh(tmp_path):
    setup_state.mark_setup_complete(Settings())
    coordinator, ui, _, _ = make_coordinator(tmp_path)
    assert coordinator.run().state == startup.READY
    assert ui.onboarding_calls == []


def test_run_with_config_but_no_setup_record_shows_finish_setup(tmp_path):
    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text('model = "qwen3:1.7b"\n', encoding="utf-8")
    coordinator, ui, _, _ = make_coordinator(tmp_path)
    assert coordinator.run().state == startup.READY
    assert ui.onboarding_calls[0][1] == "Finish setup for ForgeAI"
    assert setup_state.setup_complete() is True


def test_run_from_user_home_requires_workspace_choice(tmp_path, monkeypatch):
    home = tmp_path / "fake-home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    config.APP_DIR = tmp_path / "appdata"
    config.DATA = config.APP_DIR / "state"
    config.LOGS = config.APP_DIR / "logs"
    config.RUNTIME = config.APP_DIR / "runtime"
    config.SETUP_FILE = config.APP_DIR / "setup.json"
    config.WORKSPACES_FILE = config.APP_DIR / "workspaces.json"
    config.USER_CONFIG = tmp_path / "roaming" / "config.toml"
    ui = FakeUI(choices=["none"])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=home)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert outcome.repo is None
    assert "No project (general chat)" in startup.workspace_display(outcome.repo)
    title, options, intro = ui.choosers[0]
    assert title == "Choose a workspace"
    keys = [option[0] for option in options]
    assert keys == ["none", "existing", "new", "exit"]
    assert "user home directory" in intro
    assert setup_state.load_recent_workspaces() == []


def test_run_invalid_cwd_without_choice_cancels_without_ask(tmp_path, monkeypatch):
    home = tmp_path / "fake-home-2"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    ui = FakeUI(choices=[None])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=home)
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED and outcome.cancelled
    assert outcome.repo is None
    assert setup_state.setup_complete() is False


def test_explicit_repo_skips_chooser_and_general_only_overrides(tmp_path):
    other = tmp_path / "other workspace"
    other.mkdir()
    repo = Workspace(other)
    coordinator, ui, _, _ = make_coordinator(tmp_path)
    outcome = coordinator.run(explicit_repo=repo)
    assert outcome.state == startup.READY and outcome.repo is repo
    assert ui.choosers == []

    config.SETUP_FILE.unlink(missing_ok=True)
    general = FakeUI(choices=[])
    coordinator, general, _, _ = make_coordinator(tmp_path, general)
    outcome = coordinator.run(explicit_repo=repo, general_only=True)
    assert outcome.state == startup.READY and outcome.repo is None
    assert general.choosers == []


def test_chooser_lists_only_valid_recents_and_opens_them(tmp_path):
    valid = tmp_path / "Recent Project \u00e9"
    valid.mkdir()
    invalid = tmp_path / "missing-recent"
    setup_state.remember_workspace(valid)
    setup_state.remember_workspace(invalid)
    config.write_private_json(
        config.WORKSPACES_FILE,
        {
            "schema_version": 1,
            "workspaces": [str(invalid), str(valid), str(valid)],
        },
    )
    # cwd is invalid (missing) to force the chooser.
    missing_cwd = tmp_path / "gone"
    ui = FakeUI(choices=["recent", str(valid)])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=missing_cwd)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert outcome.repo.root == valid.resolve()
    _main_title, main_options, _ = ui.choosers[0]
    assert "recent" in [option[0] for option in main_options]
    recent_title, recent_options, intro = ui.choosers[1]
    assert recent_title == "Recent workspaces"
    assert [option[0] for option in recent_options] == [str(valid.resolve())]
    assert "Only existing valid workspaces" in intro


def test_chooser_handles_invalid_recent_then_continues(tmp_path, monkeypatch):
    valid = tmp_path / "valid"
    valid.mkdir()
    missing_cwd = tmp_path / "gone"
    state = {"valid": [str(valid)]}
    ui = FakeUI(choices=["recent", str(valid), "exit"])
    coordinator, ui, _, _ = make_coordinator(
        tmp_path,
        ui,
        cwd=missing_cwd,
        setup_module=SimpleNamespace(
            setup_complete=lambda: False,
            load_recent_workspaces=lambda: list(state["valid"]),
            remember_workspace=lambda root: True,
            mark_setup_complete=lambda settings: {},
        ),
    )
    original = coordinator.workspace_cls
    calls = {"valid": 0}

    def flaky(path):
        if Path(path) == valid:
            calls["valid"] += 1
            if calls["valid"] > 1:
                raise Blocked("Workspace directory not found.")
        return original(path)

    coordinator.workspace_cls = flaky
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED
    assert any("Workspace directory not found." in error for error, _ in ui.errors)
    assert len(ui.choosers) >= 3


def test_chooser_handles_recent_workspace_oserror(tmp_path):
    valid = tmp_path / "valid-oserror"
    valid.mkdir()
    missing_cwd = tmp_path / "gone"
    ui = FakeUI(choices=["recent", str(valid), "exit"])
    coordinator, ui, _, _ = make_coordinator(
        tmp_path,
        ui,
        cwd=missing_cwd,
        setup_module=SimpleNamespace(
            setup_complete=lambda: False,
            load_recent_workspaces=lambda: [str(valid)],
            remember_workspace=lambda root: True,
            mark_setup_complete=lambda settings: {},
        ),
    )
    original = coordinator.workspace_cls
    calls = {"valid": 0}

    def flaky(path):
        if Path(path) == valid:
            calls["valid"] += 1
            if calls["valid"] > 1:
                raise OSError("permission")
        return original(path)

    coordinator.workspace_cls = flaky
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED
    assert ("Check workspace permissions and path.", {}) in ui.errors


def test_chooser_open_existing_relative_unicode_path_and_errors(tmp_path):
    existing = tmp_path / "caf\u00e9 project" / "sub"
    existing.mkdir(parents=True)
    ui = FakeUI(
        choices=["existing", "existing", "existing"],
        paths=["", str(existing / "missing"), "caf\u00e9 project/sub"],
    )
    target_cwd = tmp_path / "cwd-here"
    target_cwd.mkdir()
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=target_cwd)
    # cwd-here itself is valid, so force chooser by using an invalid cwd.
    missing_cwd = tmp_path / "no-such"
    coordinator.cwd = missing_cwd
    outcome = coordinator.run()
    # First existing with empty path loops; second missing triggers error; third
    # relative path resolves against the coordinator's cwd, which is missing.
    assert outcome.state == startup.CANCELLED
    assert any("No path entered." in text for text in ui.infos)
    assert any("Workspace directory not found." in error for error, _ in ui.errors)


def test_chooser_open_existing_relative_path(tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    existing = base / "project one"
    existing.mkdir()
    ui = FakeUI(choices=["existing"], paths=["project one"])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=base)
    selected, repo = coordinator.choose_workspace(initial=False)
    assert selected is True
    assert repo.root == existing.resolve()


def test_chooser_new_project_requires_confirmation_and_creates(tmp_path):
    target = tmp_path / "fresh project \u00e9"
    ui = FakeUI(
        choices=["new", "new"],
        paths=[str(target), str(target)],
        confirms=[False, True],
    )
    missing = tmp_path / "missing-cwd-new"
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=missing)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert outcome.repo.root == target.resolve()
    assert target.is_dir()
    assert any("was not created" in text for text in ui.infos)
    assert any("Create new project folder" in q for q in ui.questions)
    assert setup_state.load_recent_workspaces() == [str(target.resolve())]


def test_chooser_new_project_validation_error_loops(tmp_path):
    existing = tmp_path / "exists"
    existing.mkdir()
    ui = FakeUI(choices=["new", "exit"], paths=[str(existing)])
    missing = tmp_path / "missing-cwd-validate"
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=missing)
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED
    assert any("already exists" in error for error, _ in ui.errors)


def test_chooser_new_project_prepare_failure_shows_error(tmp_path):
    def refuse(path):
        raise Blocked("Reserved folder name.")

    ui = FakeUI(choices=["new", "exit"], paths=["bad"])
    missing = tmp_path / "missing-cwd-policy"
    coordinator, ui, _, _ = make_coordinator(
        tmp_path, ui, cwd=missing, prepare_new=refuse
    )
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED
    assert ("Reserved folder name.", {}) in ui.errors


def test_chooser_new_project_oserror_on_mkdir(tmp_path, monkeypatch):
    target = tmp_path / "cannot-create"
    ui = FakeUI(choices=["new", "exit"], paths=[str(target)], confirms=[True])
    missing = tmp_path / "missing-cwd-oserror"
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=missing)

    def broken_mkdir(self, *args, **kwargs):
        raise OSError("denied")

    monkeypatch.setattr(Path, "mkdir", broken_mkdir)
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED
    assert any("nothing was changed" in error for error, _ in ui.errors)


def test_chooser_exit_returns_false(tmp_path):
    ui = FakeUI(choices=["exit"])
    missing = tmp_path / "missing-cwd-exit"
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=missing)
    assert coordinator.choose_workspace(initial=True) == (False, None)


def test_chooser_current_invalid_after_initial_check(tmp_path):
    project = tmp_path / "valid-project"
    project.mkdir()
    ui = FakeUI(choices=["current", "exit"], strict=False)
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=project)
    calls = []

    def current():
        calls.append(1)

    coordinator._current_workspace = current
    assert coordinator.choose_workspace(initial=True) == (False, None)
    assert any("not a valid project workspace" in error for error, _ in ui.errors)
    assert len(calls) >= 2


def test_chooser_current_nonexistent_cwd_branch(tmp_path):
    project = tmp_path / "valid-project-2"
    project.mkdir()
    ui = FakeUI(choices=["current", "none"], strict=False)
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=project)
    coordinator._current_workspace = lambda: None
    selected, repo = coordinator.choose_workspace(initial=True)
    assert selected is True and repo is None
    assert any("not a valid project workspace" in error for error, _ in ui.errors)


def test_choose_workspace_initial_none_and_noninitial_messages(tmp_path):
    project = tmp_path / "proj-messages"
    project.mkdir()
    ui = FakeUI(choices=["none"])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, cwd=project)
    selected, repo = coordinator.choose_workspace(initial=False)
    assert selected and repo is None
    assert ui.choosers[-1][2].startswith("Switch project workspace")
    # Open current directory is available for a valid cwd.
    ui2 = FakeUI(choices=["current"])
    coordinator2, ui2, _, _ = make_coordinator(tmp_path, ui2, cwd=project)
    selected, repo = coordinator2.choose_workspace(initial=False)
    assert selected and repo.root == project.resolve()
    assert "current" in [option[0] for option in ui2.choosers[-1][1]]


def test_recent_workspace_oserror_and_failure_from_load(tmp_path):
    ui = FakeUI()
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui)
    coordinator.setup_module = SimpleNamespace(
        load_recent_workspaces=lambda: (_ for _ in ()).throw(OSError("bad"))
    )
    assert coordinator._valid_recent_workspaces() == []

    valid = tmp_path / "valid-3"
    valid.mkdir()
    coordinator.setup_module = SimpleNamespace(
        load_recent_workspaces=lambda: [str(tmp_path / "missing"), str(valid)]
    )
    assert [repo.root for repo in coordinator._valid_recent_workspaces()] == [
        valid.resolve()
    ]

    calls = []

    def duplicate_sequence():
        calls.append(1)
        return [str(valid), str(valid / "."), str(valid)]

    coordinator.setup_module = SimpleNamespace(
        load_recent_workspaces=duplicate_sequence
    )
    assert [repo.root for repo in coordinator._valid_recent_workspaces()] == [
        valid.resolve()
    ]


def test_current_workspace_oserror_and_policy(tmp_path, monkeypatch):
    ui = FakeUI()
    coordinator, ui, _, _project = make_coordinator(tmp_path, ui)

    def broken(path):
        raise OSError("denied")

    coordinator.workspace_cls = broken
    assert coordinator._current_workspace() is None
    assert coordinator.workspace_issue == "Check workspace permissions and path."

    coordinator.workspace_cls = lambda path: (_ for _ in ()).throw(Blocked("nope"))
    assert coordinator._current_workspace() is None
    assert coordinator.workspace_issue == "nope"


def test_invalid_user_config_backed_up_then_continues(tmp_path):
    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text("bogus = 1\n", encoding="utf-8")
    ui = FakeUI(choices=["recover"], confirms=[True])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert not config.USER_CONFIG.exists()
    backups = list(config.USER_CONFIG.parent.glob("user.toml.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "bogus = 1\n"
    assert ui.onboarding_calls[0][1] == "Configuration needs attention"
    assert any("backup" in text for text in ui.successes)


def test_invalid_user_config_recovery_declined_or_failed(tmp_path):
    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text("bogus = 1\n", encoding="utf-8")
    ui = FakeUI(choices=["recover"], confirms=[False])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui)
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED
    assert outcome.exit_code == 0 and outcome.error == ""
    assert config.USER_CONFIG.exists()
    assert any("declined" in text for text in ui.infos)

    ui = FakeUI(choices=["exit"])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui)
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED and outcome.exit_code == 0
    assert config.USER_CONFIG.exists()


def test_invalid_user_config_backup_failure_returns_recovery(tmp_path, monkeypatch):
    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text("bogus = 1\n", encoding="utf-8")
    monkeypatch.setattr(
        config,
        "backup_corrupt_user_config",
        lambda approve: (_ for _ in ()).throw(Blocked("Configuration changed.")),
    )
    ui = FakeUI(choices=["recover"])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui)
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED
    assert "Configuration changed." in ui.infos

    monkeypatch.setattr(
        config,
        "backup_corrupt_user_config",
        lambda approve: (_ for _ in ()).throw(OSError("disk")),
    )
    ui = FakeUI(choices=["recover"])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui)
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED
    assert any("nothing changed" in error for error, _ in ui.errors)


def test_invalid_user_config_still_invalid_after_backup(tmp_path, monkeypatch):
    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text("bogus = 1\n", encoding="utf-8")
    monkeypatch.setattr(
        config, "backup_corrupt_user_config", lambda approve: config.USER_CONFIG
    )
    ui = FakeUI(choices=["recover"], confirms=[True])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui)
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED
    assert outcome.exit_code == 4
    assert "still invalid" in outcome.error


def test_unsafe_user_config_exits_four_without_overwrite(tmp_path, monkeypatch):
    config.USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config.USER_CONFIG.write_text('model = "ok:1"\n', encoding="utf-8")
    monkeypatch.setattr(config, "linked", lambda path: path == config.USER_CONFIG)
    ui = FakeUI()
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui)
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED
    assert outcome.exit_code == 4
    assert ui.choosers == []
    assert config.USER_CONFIG.exists()


def test_invalid_project_config_returns_exit_two(tmp_path):
    coordinator, ui, _rt, project = make_coordinator(tmp_path)
    (project / ".forgeai.toml").write_text("bogus = 1\n", encoding="utf-8")
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED
    assert outcome.exit_code == 2
    assert "Unknown or invalid option" in outcome.error
    assert ui.statuses == []


def test_load_settings_failure_and_oserror(tmp_path):
    project = tmp_path / "load-fail"
    project.mkdir()
    ui = FakeUI()
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path,
        ui,
        cwd=project,
        load_settings=lambda root, model=None: (_ for _ in ()).throw(
            Failure("Project cannot increase steps", 4)
        ),
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED
    assert outcome.exit_code == 4 and outcome.error == "Project cannot increase steps"

    coordinator, ui, _, _ = make_coordinator(
        tmp_path,
        ui,
        cwd=project,
        load_settings=lambda root, model=None: (_ for _ in ()).throw(OSError("disk")),
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RECOVERY_REQUIRED and outcome.exit_code == 2


def test_status_line_via_fake_and_finish_ready_record_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(
        setup_state,
        "mark_setup_complete",
        lambda settings: (_ for _ in ()).throw(OSError("read-only")),
    )
    coordinator, ui, _, _ = make_coordinator(tmp_path)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert any("could not be recorded" in text for text in ui.infos)


def test_finish_ready_failure_exception_reports_locally(tmp_path, monkeypatch):
    monkeypatch.setattr(
        setup_state,
        "mark_setup_complete",
        lambda settings: (_ for _ in ()).throw(Blocked("Unsafe local state file.")),
    )
    coordinator, ui, _, _ = make_coordinator(tmp_path)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert any("Unsafe local state file." in text for text in ui.infos)


def test_runtime_unavailable_offers_recovery_not_prompt(tmp_path):
    def unavailable(_model):
        raise Unavailable("Start Ollama")

    ui = FakeUI(choices=["diagnostics", "exit"])
    coordinator, ui, _rt, _ = make_coordinator(tmp_path, ui, check=unavailable)
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    assert outcome.exit_code == 0 and outcome.error == ""
    assert ui.statuses[0][0] == "Checking"
    assert "Failed" in [label for label, _ in ui.statuses]
    title, options, intro = ui.choosers[0]
    assert title == "Local Ollama is not ready"
    assert [option[0] for option in options] == [
        "start",
        "retry",
        "diagnostics",
        "exit",
    ]
    assert "Start Ollama" in intro
    assert len(ui.choosers) == 2
    lines = ui.diagnostic_calls[0]
    assert lines[0].startswith("Configuration: schema/status checked locally")
    assert any("Configured model: qwen3:1.7b" in line for line in lines)
    assert any("Endpoint: http://127.0.0.1:11434" in line for line in lines)
    assert any("Ollama executable: found" in line for line in lines)
    assert any("Last check: Start Ollama" in line for line in lines)
    assert setup_state.setup_complete() is False


def test_diagnostics_without_executable_or_detail(tmp_path):
    rt = FakeRuntime(probe=lambda: runtime.RuntimeStatus("unreachable"))
    rt.exe_found = False
    ui = FakeUI()
    coordinator, ui, _rt, _ = make_coordinator(tmp_path, ui, runtime_obj=rt)
    coordinator._diagnostic_model = "qwen3:1.7b"
    coordinator._show_diagnostics("")
    lines = ui.diagnostic_calls[0]
    assert any("Ollama executable: not found" in line for line in lines)
    assert not any(line.startswith("Last check:") for line in lines)
    assert any("Server: unreachable" in line for line in lines)


def test_completed_windows_setup_restarts_once_and_rechecks(tmp_path, monkeypatch):
    monkeypatch.setattr(startup, "_is_windows", lambda: True)
    setup_state.mark_setup_complete(Settings())
    rt = FakeRuntime(probe=lambda: runtime.RuntimeStatus("unreachable"))
    checks = iter((False, True))

    def check(_model):
        if not next(checks):
            raise Unavailable("Server offline")
        return {"completion"}

    flow, ui, _, _ = make_coordinator(tmp_path, check=check, runtime_obj=rt)
    assert flow.run().state == startup.READY
    assert rt.ensure_calls == [(ui.cancelled, ui.status_line, True)]
    assert ui.choosers == []

    def still_down(_model):
        raise Unavailable("Server offline")

    rt.ensure_calls.clear()
    flow, _, _, _ = make_coordinator(
        tmp_path, FakeUI(choices=["exit"]), check=still_down, runtime_obj=rt
    )
    assert flow.run().state == startup.RUNTIME_UNAVAILABLE
    assert len(rt.ensure_calls) == 1


def test_runtime_retry_then_ready(tmp_path):
    checks = iter(
        [
            Unavailable("Start Ollama"),
            {"completion", "tools"},
        ]
    )

    def check(_model):
        value = next(checks)
        if isinstance(value, BaseException):
            raise value
        return value

    ui = FakeUI(choices=["retry"])
    coordinator, ui, _rt, _ = make_coordinator(tmp_path, ui, check=check)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert outcome.caps == ("completion", "tools")
    assert setup_state.setup_complete() is True


def test_runtime_cancel_and_start_success(tmp_path):
    def unavailable(_model):
        raise Unavailable("Start Ollama")

    ui = FakeUI(choices=[None])
    coordinator, ui, _rt, _ = make_coordinator(tmp_path, ui, check=unavailable)
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED and outcome.cancelled

    checks = iter(
        [
            Unavailable("Start Ollama"),
            {"completion", "tools"},
        ]
    )

    def check_then_ok(_model):
        value = next(checks)
        if isinstance(value, BaseException):
            raise value
        return value

    ui = FakeUI(choices=["start"])
    coordinator, ui, rt, _ = make_coordinator(tmp_path, ui, check=check_then_ok)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert len(rt.ensure_calls) == 1
    assert rt.ensure_calls[0][0] == ui.cancelled
    assert rt.ensure_calls[0][1] == ui.status_line


def test_runtime_start_failure_and_cancellation(tmp_path):
    def unavailable(_model):
        raise Unavailable("Start Ollama")

    ui = FakeUI(choices=["start", "exit"])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeConflict("Port 11434 is busy.")
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    assert ("Failed", "Port 11434 is busy.") in ui.statuses
    assert ("Port 11434 is busy.", {}) in ui.errors

    ui = FakeUI(choices=["start"])
    rt = FakeRuntime()
    rt.ensure_error = KeyboardInterrupt()
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED and outcome.cancelled
    assert any(label == "Cancelled" for label, _ in ui.statuses)


def test_runtime_missing_ollama_exit_and_page(tmp_path, monkeypatch):
    monkeypatch.setattr(startup, "_is_windows", lambda: True)

    def unavailable(_model):
        raise Unavailable("Start Ollama")

    ui = FakeUI(choices=["start", "exit"])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    onboarding = ui.onboarding_calls[-1]
    assert onboarding[1] == "Ollama is not installed"
    assert "https://ollama.com/download" in onboarding[2]
    assert "existing models are kept" in onboarding[2]
    install_options = ui.choosers[1][1]
    assert [option[0] for option in install_options] == ["download", "page", "exit"]

    ui = FakeUI(choices=["start", "page", "exit"])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    assert rt.opened == 1
    assert any("Open https://ollama.com/download" in text for text in ui.infos)


def test_missing_ollama_non_windows_has_no_download_option(tmp_path, monkeypatch):
    def unavailable(_model):
        raise Unavailable("Start Ollama")

    ui = FakeUI(choices=["start", "exit"])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    import forgeai.startup as startup_module

    monkeypatch.setattr(startup_module, "_is_windows", lambda: False)
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    install_options = ui.choosers[1][1]
    assert [option[0] for option in install_options] == ["page", "exit"]


def test_missing_ollama_download_declined_then_exit(tmp_path, monkeypatch):
    monkeypatch.setattr(startup, "_is_windows", lambda: True)

    def unavailable(_model):
        raise Unavailable("Start Ollama")

    ui = FakeUI(choices=["start", "download", "exit"], confirms=[False])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    assert rt.download_calls == []
    assert ("Cancelled", "Ollama installer download declined.") in ui.statuses
    assert any("Download the official Ollama installer" in q for q in ui.questions)


def test_missing_ollama_download_cancelled_failed_and_not_run(tmp_path, monkeypatch):
    monkeypatch.setattr(startup, "_is_windows", lambda: True)

    def unavailable(_model):
        raise Unavailable("Start Ollama")

    # Cancellation during download.
    ui = FakeUI(choices=["start", "download", "exit"], confirms=[True])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    rt.download_error = KeyboardInterrupt()
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    assert len(rt.download_calls) == 1
    assert any(
        label == "Cancelled" and "installer download cancelled" in detail
        for label, detail in ui.statuses
    )

    # Failure during download.
    ui = FakeUI(choices=["start", "download", "exit"], confirms=[True])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    rt.download_error = Blocked("Official Ollama download failed.")
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    assert ("Failed", "Official Ollama download failed.") in ui.statuses
    assert ("Official Ollama download failed.", {}) in ui.errors

    # Verified installer saved but not run (second consent declined).
    ui = FakeUI(choices=["start", "download", "exit"], confirms=[True, False])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    rt.download_steps = [(1000, 2000), (2000, 2000)]
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    assert rt.launched == []
    assert any("saved but not run" in text for text in ui.infos)
    assert any(
        label == "Downloading" and "1.00 KB of 2.00 KB" in detail
        for label, detail in ui.statuses
    ), ui.statuses
    assert any(
        label == "Ready" and "Verified official Ollama installer" in detail
        for label, detail in ui.statuses
    ), ui.statuses
    install_dir, _progress, cancelled, timeout = rt.download_calls[0]
    assert install_dir == Path(config.RUNTIME) / "installers"
    assert callable(cancelled) and timeout == 600


def test_missing_ollama_download_installer_launch_and_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(startup, "_is_windows", lambda: True)

    checks = iter(
        [
            Unavailable("Start Ollama"),
            {"completion", "tools"},
        ]
    )

    def check(_model):
        value = next(checks)
        if isinstance(value, BaseException):
            raise value
        return value

    ui = FakeUI(
        choices=["start", "download"],
        confirms=[True, True],
    )
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    rt.download_steps = [(1000, None), (2_000_000, None)]
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=check, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert rt.launched == [Path("OllamaSetup.exe")]
    assert any(
        label == "Waiting for approval" and "Run the verified official" in detail
        for label, detail in ui.statuses
    )
    assert any(label == "Installing" for label, _ in ui.statuses)
    assert "total size unknown" in " ".join(d for _, d in ui.statuses)


def test_missing_ollama_installer_launch_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(startup, "_is_windows", lambda: True)

    def unavailable(_model):
        raise Unavailable("Start Ollama")

    for error, expected in (
        (Blocked("The Ollama installer signature is no longer valid."), "signature"),
        (OSError("cannot start"), "could not be started"),
    ):
        ui = FakeUI(choices=["start", "download", "exit"], confirms=[True, True])
        rt = FakeRuntime()
        rt.ensure_error = runtime.RuntimeMissing("not installed")
        rt.launch_error = error
        coordinator, ui, _rt, _ = make_coordinator(
            tmp_path, ui, check=unavailable, runtime_obj=rt
        )
        outcome = coordinator.run()
        assert outcome.state == startup.RUNTIME_UNAVAILABLE
        assert any(expected in text for text, _ in ui.errors)


def test_model_missing_offers_only_installed_and_configured_download(tmp_path):
    def missing(_model):
        raise ModelMissing("missing")

    ui = FakeUI(choices=["exit"])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, check=missing, installed=[])
    outcome = coordinator.run()
    assert outcome.state == startup.MODEL_MISSING
    assert outcome.exit_code == 0
    title, options, intro = ui.choosers[0]
    assert title == "Model not installed: qwen3:1.7b"
    assert [option[0] for option in options] == ["download", "retry", "exit"]
    assert "Apache-2.0" in intro and "No other model is downloaded" in intro
    assert setup_state.setup_complete() is False
    assert any(label == "Failed" for label, _ in ui.statuses)


def test_model_missing_custom_model_and_installed_choice(tmp_path):
    def check(_model):
        raise ModelMissing("missing")

    ui = FakeUI(choices=["exit"])
    coordinator, ui, _, _ = make_coordinator(
        tmp_path,
        ui,
        check=check,
        installed=["other:1", "qwen3:1.7b"],
        load_settings=lambda root, model=None: Settings(model=model or "custom:7b"),
    )
    coordinator.run()
    title, options, intro = ui.choosers[0]
    assert "custom:7b" in title
    assert "depends on the model variant" in intro
    assert [option[0] for option in options] == [
        "download",
        "choose",
        "retry",
        "exit",
    ]


def test_model_missing_cancel_and_retry_models_failure(tmp_path):
    def missing(_model):
        raise ModelMissing("missing")

    ui = FakeUI(choices=[None])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, check=missing)
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED and outcome.cancelled

    state = {"calls": 0}

    def models_fail_then_ok():
        state["calls"] += 1
        if state["calls"] == 1:
            raise Unavailable("server down")
        return ["other:1"]

    checks = iter(
        [
            ModelMissing("missing"),
            ModelMissing("missing"),
            {"completion", "tools"},
        ]
    )

    def check(_model):
        value = next(checks)
        if isinstance(value, BaseException):
            raise value
        return value

    ui = FakeUI(choices=["choose", "other:1"])
    coordinator, ui, _, _ = make_coordinator(
        tmp_path,
        ui,
        check=check,
        installed=models_fail_then_ok,
        load_settings=lambda root, model=None: Settings(model=model or "x:1"),
    )
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert outcome.settings.model == "other:1"
    assert any("Using installed model other:1" in d for _, d in ui.statuses)
    # First failed models() check returned to readiness checking; the second
    # listed installed models without any error.
    assert state["calls"] == 2
    # The chooser for installed models lists only models other than configured.
    choose_call = [
        c for c in ui.choosers if c[0] == "Choose an installed model for this session"
    ]
    assert choose_call and [o[0] for o in choose_call[0][1]] == ["other:1"]


def test_model_missing_choose_cancel_and_invalid_selection(tmp_path):
    checks = iter(
        [
            ModelMissing("missing"),
            ModelMissing("second"),
            Unavailable("other failed"),
            {"completion", "tools"},
        ]
    )

    def check(_model):
        value = next(checks)
        if isinstance(value, BaseException):
            raise value
        return value

    ui = FakeUI(
        choices=[
            "choose",
            None,
            "choose",
            "other:1",
            "choose",
            "other:1",
            "choose",
            "other:1",
        ]
    )
    coordinator, ui, _, _ = make_coordinator(
        tmp_path,
        ui,
        check=check,
        installed=["other:1"],
        load_settings=lambda root, model=None: Settings(model=model or "x:1"),
    )
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert outcome.settings.model == "other:1"
    assert ("That model is not installed in local Ollama.", {}) in ui.errors
    assert ("other failed", {}) in ui.errors


def test_model_missing_download_consent_declined_and_errors(tmp_path, monkeypatch):
    checks = []
    calls = []

    def check(_model):
        checks.append(1)
        raise ModelMissing("missing")

    ui = FakeUI(choices=["download", "download", "download", "download", "exit"])
    coordinator, ui, _, _ = make_coordinator(
        tmp_path, ui, check=check, installed=["other:1"]
    )

    outcomes = iter(
        [
            Blocked("Download declined."),
            KeyboardInterrupt(),
            Blocked("Model download requires at least 2 GiB free."),
            Unavailable("Download incomplete."),
        ]
    )

    def fake_download(name, approve, *, progress, cancelled):
        calls.append((name, approve, progress, cancelled))
        outcome = next(outcomes)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(startup, "download_model", fake_download)
    outcome = coordinator.run()
    assert outcome.state == startup.MODEL_MISSING
    assert [call[0] for call in calls] == ["qwen3:1.7b"] * 4
    assert all(call[1] == ui.approve for call in calls)
    assert all(isinstance(call[2], startup.ProgressReporter) for call in calls)
    assert all(call[3] == ui.cancelled for call in calls)
    assert any(
        label == "Cancelled" and "Download declined." in detail
        for label, detail in ui.statuses
    )
    assert any(
        label == "Cancelled" and "no model was removed" in detail
        for label, detail in ui.statuses
    )
    assert any(label == "Failed" and "2 GiB" in detail for label, detail in ui.statuses)
    assert ("Download incomplete.", {}) in ui.errors
    assert any("Model download was declined" in text for text in ui.infos)


def test_model_missing_download_still_missing_then_success(tmp_path, monkeypatch):
    checks = iter(
        [
            ModelMissing("missing"),
            ModelMissing("still missing"),
            {"completion", "tools"},
        ]
    )

    def check(_model):
        value = next(checks)
        if isinstance(value, BaseException):
            raise value
        return value

    updates = []

    def fake_download(name, approve, *, progress, cancelled):
        progress({"status": "pulling", "completed": 50, "total": 100})
        updates.append(name)

    monkeypatch.setattr(startup, "download_model", fake_download)
    ui = FakeUI(choices=["download", "download"])
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, check=check)
    outcome = coordinator.run()
    assert outcome.state == startup.READY
    assert outcome.caps == ("completion", "tools")
    assert updates == ["qwen3:1.7b", "qwen3:1.7b"]
    assert any(label == "Downloading" for label, _ in ui.statuses)
    assert any(
        label == "Failed" and "still not installed" in d for label, d in ui.statuses
    )
    assert any(label == "Installing" for label, _ in ui.statuses)
    assert any(
        label == "Ready" and "installed and verified" in d for label, d in ui.statuses
    )
    assert setup_state.setup_complete() is True


def test_model_missing_check_failure_and_unexpected_failure(tmp_path):
    def blocked_check(_model):
        raise Blocked("Unexpected local failure")

    ui = FakeUI()
    coordinator, ui, _, _ = make_coordinator(tmp_path, ui, check=blocked_check)
    outcome = coordinator.run()
    assert outcome.state == startup.CANCELLED
    assert outcome.error == "Unexpected local failure"
    assert outcome.exit_code == 4
    assert any(label == "Failed" for label, _ in ui.statuses)


def test_missing_ollama_unsupported_platform_non_windows_choice_none(tmp_path):
    def unavailable(_model):
        raise Unavailable("Start Ollama")

    ui = FakeUI(choices=["start", None, "exit"])
    rt = FakeRuntime()
    rt.ensure_error = runtime.RuntimeMissing("not installed")
    coordinator, ui, _rt, _ = make_coordinator(
        tmp_path, ui, check=unavailable, runtime_obj=rt
    )
    outcome = coordinator.run()
    assert outcome.state == startup.RUNTIME_UNAVAILABLE
    assert ui.statuses[0] == (
        "Checking",
        "Checking local Ollama and configured model qwen3:1.7b",
    )
    assert ("Failed", "Start Ollama") in ui.statuses
