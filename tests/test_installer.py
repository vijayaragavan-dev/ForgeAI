"""Offline tests for the per-user Windows installer and uninstaller core."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import zipfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from forgeai import __version__, installer
from forgeai.installer import (
    InstallerCancelled,
    InstallerError,
    InstallOptions,
    UninstallOptions,
)

MANIFEST = installer.MANIFEST_NAME


class FakeBackend(installer.Backend):
    def __init__(self, *, free_bytes: int = 512 * 1024 * 1024):
        self.registry: dict[str, dict[str, tuple[object, int]]] = {}
        self.path_value: str | None = None
        self.path_kind: int | None = None
        self.shortcuts: dict[str, dict[str, str]] = {}
        self.free_bytes = free_bytes
        self.launched: list[tuple[Path, Path, dict[str, str]]] = []
        self.broadcasts = 0
        self.removed_shortcuts: list[Path] = []
        self.disk_paths: list[Path] = []
        self.fail: dict[str, object] = {}
        self.calls: list[str] = []

    def _maybe_fail(self, name: str) -> None:
        self.calls.append(name)
        failure = self.fail.get(name)
        if isinstance(failure, list):
            if not failure:
                return
            failure = failure.pop(0)
        if isinstance(failure, BaseException):
            raise failure

    def read_registry(self, key: str) -> dict[str, tuple[object, int]] | None:
        self._maybe_fail("read_registry")
        value = self.registry.get(key)
        return None if value is None else dict(value)

    def write_registry(self, key: str, values: dict[str, tuple[object, int]]) -> None:
        self._maybe_fail("write_registry")
        self.registry[key] = dict(values)

    def delete_registry(self, key: str) -> None:
        self._maybe_fail("delete_registry")
        self.registry.pop(key, None)

    def read_path(self, key: str) -> tuple[str | None, int | None]:
        self._maybe_fail("read_path")
        return self.path_value, self.path_kind

    def write_path(self, key: str, value: str, kind: int | None) -> None:
        self._maybe_fail("write_path")
        self.path_value = value
        self.path_kind = kind

    def delete_path(self, key: str) -> None:
        self._maybe_fail("delete_path")
        self.path_value = None
        self.path_kind = None

    def broadcast_environment_change(self) -> None:
        self.broadcasts += 1

    def create_shortcut(
        self,
        path: Path,
        target: Path,
        working_dir: Path,
        description: str,
        icon: Path,
    ) -> None:
        self._maybe_fail("create_shortcut")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"shortcut-placeholder")
        self.shortcuts[str(path)] = {
            "target": str(target),
            "working_dir": str(working_dir),
            "description": description,
            "icon": str(icon),
        }

    def remove_shortcut(self, path: Path) -> None:
        self._maybe_fail("remove_shortcut")
        if path.is_dir():
            raise InstallerError("shortcut path is a directory")
        if path.exists():
            path.unlink()
        self.removed_shortcuts.append(path)

    def disk_free(self, path: Path) -> int:
        self._maybe_fail("disk_free")
        self.disk_paths.append(path)
        return self.free_bytes

    def launch(self, executable: Path, working_dir: Path, env: dict[str, str]) -> None:
        self._maybe_fail("launch")
        self.launched.append((executable, working_dir, dict(env)))


def make_env(tmp_path: Path) -> dict[str, str]:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    protected = tmp_path / "protected"
    return {
        "USERPROFILE": str(home),
        "HOME": str(home),
        "LOCALAPPDATA": str(home / "AppData" / "Local"),
        "APPDATA": str(home / "AppData" / "Roaming"),
        "SystemRoot": str(protected / "Windows"),
        "ProgramFiles": str(protected / "Program Files"),
        "ProgramFiles(x86)": str(protected / "Program Files (x86)"),
        "ProgramData": str(protected / "ProgramData"),
        "PATH": "",
        "PATHEXT": ".EXE;.CMD;.BAT;.COM",
    }


def make_payload(base: Path, entries=None, name: str = "payload.zip") -> Path:
    if entries is None:
        entries = {
            "forgeai.exe": b"MZ-forgeai-app",
            "ForgeAI-Uninstall.exe": b"MZ-forgeai-uninstall",
            "LICENSE": b"MIT License\n",
            "_internal/python312.dll": b"private-runtime",
        }
    path = base / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        if isinstance(entries, dict):
            items = list(entries.items())
        else:
            items = list(entries)
        for entry_name, data in items:
            archive.writestr(entry_name, data)
    return path


@pytest.fixture
def setup(tmp_path):
    env = make_env(tmp_path)
    paths = installer.paths_from_env(env)
    backend = FakeBackend()
    payload = make_payload(tmp_path)
    return SimpleNamespace(
        tmp_path=tmp_path,
        env=env,
        paths=paths,
        backend=backend,
        payload=payload,
    )


def install_ok(state, options=None, **kwargs):
    return installer.install_forgeai(
        state.paths,
        state.payload,
        state.backend,
        options,
        env=state.env,
        **kwargs,
    )


def norm(path) -> str:
    return os.path.normcase(os.path.normpath(str(Path(path).resolve(strict=False))))


def entries(value: str | None) -> list[str]:
    return [] if value is None else value.split(";")


def manifest_of(target: Path) -> dict:
    return json.loads((target / MANIFEST).read_text("utf8"))


def test_format_bytes_and_console_progress(capsys):
    assert installer.format_bytes(0) == "0 B"
    assert installer.format_bytes(1023) == "1023 B"
    assert installer.format_bytes(1024) == "1.0 KiB"
    assert installer.format_bytes(5 * 1024 * 1024) == "5.0 MiB"
    assert installer.format_bytes(3 * 1024**3) == "3.0 GiB"
    assert installer.format_bytes(-1) == "0 B"
    installer._console_progress("Installing", "Copying", 5, 10)
    installer._console_progress("Ready", "Done", None, None)
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "[Installing] Copying [5 B / 10 B, 50%]"
    assert lines[1] == "[Ready] Done"


def test_paths_from_env_layout_and_overrides(tmp_path):
    env = make_env(tmp_path)
    paths = installer.paths_from_env(env)
    home = (tmp_path / "home").resolve()
    assert paths.home == home
    assert (
        paths.install_dir
        == (home / "AppData" / "Local" / "Programs" / "ForgeAI").resolve()
    )
    assert paths.data_dir == (home / "AppData" / "Local" / "ForgeAI").resolve()
    assert (
        paths.shortcut_path
        == (
            home
            / "AppData"
            / "Roaming"
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
            / "ForgeAI.lnk"
        ).resolve()
    )
    custom = installer.paths_from_env(
        env,
        install_dir=str(tmp_path / "custom"),
        start_menu_root=tmp_path / "menu",
    )
    assert custom.install_dir == (tmp_path / "custom").resolve()
    assert custom.shortcut_path == (tmp_path / "menu" / "ForgeAI.lnk").resolve()
    relative = installer.paths_from_env(env, install_dir="relative")
    assert relative.install_dir == (Path.cwd() / "relative").resolve()
    fallback = installer.paths_from_env({"USERPROFILE": str(tmp_path / "h")})
    assert fallback.home == (tmp_path / "h").resolve()
    assert fallback.install_dir.name == "ForgeAI"
    with pytest.raises(InstallerError):
        installer.paths_from_env(env, install_dir="")
    assert (
        installer.paths_from_env(
            env, install_dir="relative", start_menu_root=tmp_path / "menu"
        ).install_dir
        == (Path.cwd() / "relative").resolve()
    )
    # A fallback base is only allowed with a base when install_dir is relative.
    assert (
        installer._absolute_path("child", base=tmp_path)
        == (tmp_path / "child").resolve()
    )


def test_validate_install_dir_rejects_unsafe_targets(setup):
    paths = setup.paths
    env = setup.env
    with pytest.raises(InstallerError, match="absolute"):
        installer.validate_install_dir("relative/path", paths, env)
    with pytest.raises(InstallerError, match="network or device"):
        installer.validate_install_dir(r"\\server\share\ForgeAI", paths, env)
    with pytest.raises(InstallerError, match="network or device"):
        installer.validate_install_dir("//server/share/ForgeAI", paths, env)
    with pytest.raises(InstallerError, match="network or device"):
        installer.validate_install_dir(r"\\?\C:\ForgeAI", paths, env)
    with pytest.raises(InstallerError, match="Enter an installation"):
        installer.validate_install_dir("", paths, env)
    with pytest.raises(InstallerError, match="Enter an installation"):
        installer.validate_install_dir("bad\x01path", paths, env)
    root = str(Path(setup.tmp_path).anchor)
    with pytest.raises(InstallerError, match="root"):
        installer.validate_install_dir(root, paths, env)
    with pytest.raises(InstallerError, match="home directory"):
        installer.validate_install_dir(paths.home, paths, env)
    with pytest.raises(InstallerError, match="home directory"):
        installer.validate_install_dir(setup.tmp_path, paths, env)
    protected = Path(env["SystemRoot"]) / "ForgeAI"
    with pytest.raises(InstallerError, match="protected Windows system"):
        installer.validate_install_dir(protected, paths, env)
    with pytest.raises(InstallerError, match="separate from ForgeAI"):
        installer.validate_install_dir(paths.data_dir, paths, env)
    with pytest.raises(InstallerError, match="separate from ForgeAI"):
        installer.validate_install_dir(paths.data_dir.parent, paths, env)
    with pytest.raises(InstallerError, match="separate from ForgeAI"):
        installer.validate_install_dir(paths.data_dir / "nested", paths, env)
    file_target = setup.tmp_path / "a-file"
    file_target.write_text("x", encoding="utf8")
    with pytest.raises(InstallerError, match="not a folder"):
        installer.validate_install_dir(file_target, paths, env)
    valid = setup.tmp_path / "custom" / "ForgeAI"
    assert installer.validate_install_dir(valid, paths, env) == valid.resolve()
    # The default location under the user's profile is safe and expected.
    assert installer.validate_install_dir(paths.install_dir, paths, env) == (
        paths.install_dir
    )


def test_validate_install_dir_rejects_links(setup):
    paths = setup.paths
    env = setup.env
    real = setup.tmp_path / "real_dir"
    real.mkdir()
    link = setup.tmp_path / "linked_target"
    try:
        os.symlink(real, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlinks are unavailable on this host")
    with pytest.raises(InstallerError, match="link or reparse"):
        installer.validate_install_dir(link, paths, env)


def test_inspect_payload_reports_contents_and_hash(setup):
    info = installer.inspect_payload(setup.payload)
    assert info.path == setup.payload
    assert info.sha256 == hashlib.sha256(setup.payload.read_bytes()).hexdigest()
    assert info.uncompressed_bytes == sum(size for _, size in info.files)
    assert dict(info.files)["forgeai.exe"] == len(b"MZ-forgeai-app")
    assert dict(info.files)["_internal/python312.dll"] == len(b"private-runtime")


def test_inspect_payload_ignores_directories(tmp_path):
    payload = make_payload(
        tmp_path,
        {
            "forgeai.exe": b"a",
            "ForgeAI-Uninstall.exe": b"b",
            "docs/": b"",
            "docs/LICENSE": b"MIT",
        },
    )
    info = installer.inspect_payload(payload)
    names = {name for name, _ in info.files}
    assert "docs/" not in names
    assert names == {"forgeai.exe", "ForgeAI-Uninstall.exe", "docs/LICENSE"}


@pytest.mark.parametrize(
    "bad_name",
    ["../evil.txt", "sub/../evil.txt", "/absolute.txt", "sub\\evil.txt", "C:/evil.txt"],
)
def test_inspect_payload_rejects_unsafe_paths(tmp_path, bad_name):
    if bad_name == "sub\\evil.txt" and os.sep == "\\":
        pytest.skip("Windows zipfile normalizes backslash entry names to slashes")
    payload = make_payload(
        tmp_path,
        {
            "forgeai.exe": b"a",
            "ForgeAI-Uninstall.exe": b"b",
            bad_name: b"bad",
        },
    )
    with pytest.raises(InstallerError, match="unsafe path"):
        installer.inspect_payload(payload)


def test_inspect_payload_rejects_duplicates_symlinks_and_incomplete(tmp_path):
    duplicate = make_payload(
        tmp_path,
        [
            ("forgeai.exe", b"a"),
            ("ForgeAI-Uninstall.exe", b"b"),
            ("dup", b"1"),
            ("dup", b"2"),
        ],
        "duplicate.zip",
    )
    with pytest.raises(InstallerError, match="duplicate"):
        installer.inspect_payload(duplicate)
    with zipfile.ZipFile(tmp_path / "link.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("forgeai.exe", b"a")
        archive.writestr("ForgeAI-Uninstall.exe", b"b")
        dot = zipfile.ZipInfo("link")
        dot.external_attr = 0o120777 << 16
        archive.writestr(dot, "forgeai.exe")
    with pytest.raises(InstallerError, match="contains a link"):
        installer.inspect_payload(tmp_path / "link.zip")
    incomplete = make_payload(tmp_path, {"LICENSE": b"MIT"}, "incomplete.zip")
    with pytest.raises(InstallerError, match="incomplete"):
        installer.inspect_payload(incomplete)
    missing = tmp_path / "missing.zip"
    with pytest.raises(InstallerError, match="missing or unsafe"):
        installer.inspect_payload(missing)
    corrupt = tmp_path / "corrupt.zip"
    corrupt.write_bytes(b"not a zip")
    with pytest.raises(InstallerError, match="unreadable or corrupt"):
        installer.inspect_payload(corrupt)
    with pytest.raises(InstallerError, match="missing or unsafe"):
        installer.inspect_payload(tmp_path)


def test_inspect_payload_limits(tmp_path, monkeypatch):
    payload = make_payload(
        tmp_path,
        {
            "forgeai.exe": b"a",
            "ForgeAI-Uninstall.exe": b"b",
            "extra": b"c",
        },
    )
    monkeypatch.setattr(installer, "MAX_PAYLOAD_FILES", 2)
    with pytest.raises(InstallerError, match="too many files"):
        installer.inspect_payload(payload)
    monkeypatch.setattr(installer, "MAX_PAYLOAD_FILES", 100)
    monkeypatch.setattr(installer, "MAX_PAYLOAD_BYTES", 5)
    with pytest.raises(InstallerError, match="larger than expected"):
        installer.inspect_payload(payload)


def test_inspect_payload_rejects_linked_payload(setup):
    link = setup.tmp_path / "linked-payload.zip"
    try:
        os.symlink(setup.payload, link)
    except (OSError, NotImplementedError):
        pytest.skip("file symlinks are unavailable on this host")
    with pytest.raises(InstallerError, match="missing or unsafe"):
        installer.inspect_payload(link)


def test_prepare_install_fresh_reports_plan(setup):
    plan = installer.prepare_install(
        setup.paths, setup.payload, setup.backend, env=setup.env
    )
    assert plan.action == "install"
    assert plan.existing_version == ""
    assert plan.conflicts == ()
    assert plan.existing_data is False
    assert (
        plan.required_bytes
        == plan.payload.uncompressed_bytes + installer.WORKING_SPACE_BYTES
    )
    assert plan.free_bytes == setup.backend.free_bytes
    assert setup.backend.calls == ["read_registry", "read_path", "disk_free"]
    setup.paths.data_dir.mkdir(parents=True)
    plan = installer.prepare_install(
        setup.paths, setup.payload, setup.backend, env=setup.env
    )
    assert plan.existing_data is True


def test_prepare_install_uses_preinspected_payload(setup):
    info = installer.inspect_payload(setup.payload)
    setup.payload.unlink()
    plan = installer.prepare_install(
        setup.paths,
        setup.payload,
        setup.backend,
        env=setup.env,
        payload_info=info,
    )
    assert plan.payload is info
    other = setup.tmp_path / "other.zip"
    with pytest.raises(InstallerError, match="missing or unsafe"):
        installer.prepare_install(
            setup.paths,
            other,
            setup.backend,
            env=setup.env,
            payload_info=info,
        )


def test_prepare_install_existing_empty_folder_is_allowed(setup):
    setup.paths.install_dir.mkdir(parents=True)
    plan = installer.prepare_install(
        setup.paths, setup.payload, setup.backend, env=setup.env
    )
    assert plan.action == "install"


def test_prepare_install_rejects_unmanaged_nonempty_folder(setup):
    setup.paths.install_dir.mkdir(parents=True)
    (setup.paths.install_dir / "notes.txt").write_text("mine", encoding="utf8")
    with pytest.raises(InstallerError, match="not managed by ForgeAI"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )
    assert (setup.paths.install_dir / "notes.txt").read_text("utf8") == "mine"


def test_prepare_install_upgrade_repair_downgrade_and_invalid_manifest(setup):
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    target = setup.paths.install_dir
    path = target / MANIFEST
    document = json.loads(path.read_text("utf8"))
    original = json.dumps(document)
    document["version"] = "0.1.0"
    path.write_text(json.dumps(document), encoding="utf8")
    plan = installer.prepare_install(
        setup.paths, setup.payload, setup.backend, env=setup.env
    )
    assert (plan.action, plan.existing_version) == ("upgrade", "0.1.0")
    document["version"] = "0.0.9"
    path.write_text(json.dumps(document), encoding="utf8")
    assert (
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        ).action
        == "upgrade"
    )
    document["version"] = __version__
    path.write_text(json.dumps(document), encoding="utf8")
    assert (
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        ).action
        == "repair"
    )
    document["version"] = "99.0.0"
    path.write_text(json.dumps(document), encoding="utf8")
    with pytest.raises(InstallerError, match="downgrades are not supported"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )
    for broken in (
        "not-json",
        "[]",
        json.dumps({"schema_version": 2}),
        json.dumps({"schema_version": 1, "app": "ForgeAI"}),
        json.dumps(
            {
                "schema_version": 1,
                "app": "ForgeAI",
                "version": "0.1.1",
                "install_dir": str(setup.tmp_path / "elsewhere"),
                "files": [],
            }
        ),
    ):
        path.write_text(broken, encoding="utf8")
        with pytest.raises(InstallerError, match="record is invalid"):
            installer.prepare_install(
                setup.paths, setup.payload, setup.backend, env=setup.env
            )
    path.unlink()
    path.mkdir()
    with pytest.raises(InstallerError, match="record is invalid"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )
    path.rmdir()
    path.write_text(original, encoding="utf8")


def test_prepare_install_insufficient_space(setup):
    setup.backend.free_bytes = 10
    with pytest.raises(InstallerError, match="Not enough free disk space"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )
    setup.backend.free_bytes = 512 * 1024 * 1024
    setup.backend.fail["disk_free"] = OSError("denied")
    with pytest.raises(InstallerError, match="Could not check free disk space"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )


def test_prepare_install_registry_conflict_and_read_errors(setup, tmp_path):
    setup.backend.registry[setup.paths.uninstall_key] = {
        "InstallLocation": (str(tmp_path / "elsewhere"), installer.REG_SZ)
    }
    with pytest.raises(InstallerError, match="Another ForgeAI installation"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )
    setup.backend.registry[setup.paths.uninstall_key] = {
        "InstallLocation": (str(setup.paths.install_dir), installer.REG_SZ),
        "DisplayName": ("ForgeAI", installer.REG_SZ),
    }
    plan = installer.prepare_install(
        setup.paths, setup.payload, setup.backend, env=setup.env
    )
    assert plan.action == "install"
    setup.backend.fail["read_registry"] = OSError("denied")
    with pytest.raises(InstallerError, match="Could not inspect ForgeAI registration"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )
    setup.backend.fail["read_registry"] = InstallerError("explicit registry failure")
    with pytest.raises(InstallerError, match="explicit registry failure"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )
    setup.backend.fail.pop("read_registry")
    setup.backend.fail["read_path"] = OSError("denied")
    with pytest.raises(InstallerError, match="Could not read the per-user PATH"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )
    setup.backend.fail["read_path"] = InstallerError("path failure")
    with pytest.raises(InstallerError, match="path failure"):
        installer.prepare_install(
            setup.paths, setup.payload, setup.backend, env=setup.env
        )


def test_conflicts_detection_lists_existing_launchers(setup):
    root = setup.tmp_path
    target = setup.paths.install_dir
    dir1 = root / "bin one"
    dir2 = root / "bin2"
    dir3 = root / "not-on-path"
    for directory in (dir1, dir2, dir3, target):
        directory.mkdir(parents=True, exist_ok=True)
    created = [
        dir1 / "forgeai.exe",
        dir1 / "forgeai.cmd",
        dir2 / "forgeai.exe",
        dir2 / "forgeai.bat",
        dir2 / "forgeai.com",
        dir2 / "forgeai",
        dir2 / "unrelated.exe",
        dir3 / "forgeai.exe",
        target / "forgeai.exe",
    ]
    for path in created:
        path.write_bytes(b"x")
    user_path = f"{dir1};{dir2};{target}"
    conflicts = installer._find_conflicts(target, user_path, setup.env)
    names = {"forgeai.exe", "forgeai.cmd", "forgeai.bat", "forgeai.com", "forgeai"}
    expected = sorted(
        str(path.resolve())
        for path in created
        if path.parent in (dir1, dir2) and path.name in names
    )
    assert list(conflicts) == expected
    assert all("unrelated" not in item for item in conflicts)
    env_with_path = dict(setup.env, PATH=str(dir3))
    conflicts = installer._find_conflicts(target, None, env_with_path)
    assert conflicts == (str((dir3 / "forgeai.exe").resolve()),)
    assert installer._find_conflicts(target, None, setup.env) == ()


def test_path_helpers_remove_duplicates_and_preserve_other_entries(setup, tmp_path):
    target = setup.paths.install_dir
    env = setup.env
    local_target_entry = f"%LOCALAPPDATA%{os.sep}Programs{os.sep}ForgeAI"
    previous = f"C:\\Tools;{target};{local_target_entry};{tmp_path / 'Other'};{target}"
    built = installer._build_user_path(previous, target, env)
    items = entries(built)
    assert norm(items[0]) == norm(target)
    assert items[1:] == ["C:\\Tools", str(tmp_path / "Other")]
    assert installer._build_user_path(None, target, env) == str(target)
    assert installer._build_user_path("", target, env) == str(target)
    assert installer._remove_target_from_path(None, target, env) == (None, False)
    assert installer._remove_target_from_path(f"Older;{target};Newer", target, env) == (
        "Older;Newer",
        True,
    )
    assert installer._remove_target_from_path(str(target), target, env) == (
        None,
        True,
    )
    assert installer._remove_target_from_path("Older", target, env) == (
        "Older",
        False,
    )
    assert installer._remove_target_from_path(str(target) + ";", target, env) == (
        None,
        True,
    )
    assert installer._entry_is_target(f'"{target}"', target, env)
    assert installer._entry_is_target(local_target_entry, target, env)
    assert not installer._entry_is_target("", target, env)
    assert not installer._entry_is_target("relative", target, env)
    assert installer._expand_entry("%MISSING%\\bin", env) == "%MISSING%\\bin"
    assert installer._expand_entry('"%LOCALAPPDATA%"', env) == env["LOCALAPPDATA"]


def test_install_fresh_full_path_and_manifest(setup):
    paths = setup.paths
    backend = setup.backend
    data_dir = paths.data_dir
    data_dir.mkdir(parents=True)
    local_target_entry = f"%LOCALAPPDATA%{os.sep}Programs{os.sep}ForgeAI"
    backend.path_value = f"C:\\Tools;{paths.install_dir};{local_target_entry};C:\\Other"
    backend.path_kind = installer.REG_EXPAND_SZ
    progress: list[tuple[str, str, int | None, int | None]] = []
    result = install_ok(setup, progress=lambda *args: progress.append(args))
    target = paths.install_dir
    assert result.action == "install"
    assert result.version == __version__
    assert result.install_dir == target
    assert result.executable == target / "forgeai.exe"
    assert result.uninstaller == target / "ForgeAI-Uninstall.exe"
    assert result.files_count == 4
    assert result.installed_bytes == sum(
        len(data)
        for data in (
            b"MZ-forgeai-app",
            b"MZ-forgeai-uninstall",
            b"MIT License\n",
            b"private-runtime",
        )
    )
    assert result.path_registered is True
    assert result.shortcut_registered == str(paths.shortcut_path)
    assert result.existing_data_preserved is True
    assert result.conflicts == ()
    assert result.warnings == ()
    assert result.launch_error == ""
    assert (target / "forgeai.exe").read_bytes() == b"MZ-forgeai-app"
    assert (target / "_internal" / "python312.dll").read_bytes() == b"private-runtime"
    assert (target / "LICENSE").read_text("utf8") == "MIT License\n"
    manifest = manifest_of(target)
    info = installer.inspect_payload(setup.payload)
    assert manifest["schema_version"] == 1
    assert manifest["app"] == "ForgeAI"
    assert manifest["version"] == __version__
    assert manifest["install_dir"] == str(target)
    assert manifest["executable"] == "forgeai.exe"
    assert manifest["uninstaller"] == "ForgeAI-Uninstall.exe"
    assert manifest["payload_sha256"] == info.sha256
    assert manifest["path_registered"] is True
    assert manifest["shortcut"] == str(paths.shortcut_path)
    assert manifest["unsigned"] is True
    assert manifest["installed_at"].endswith("Z")
    assert {item["path"] for item in manifest["files"]} == {
        "forgeai.exe",
        "ForgeAI-Uninstall.exe",
        "LICENSE",
        "_internal/python312.dll",
    }
    items = entries(backend.path_value)
    assert norm(items[0]) == norm(target)
    assert items[1:] == ["C:\\Tools", "C:\\Other"]
    assert backend.path_kind == installer.REG_EXPAND_SZ
    assert backend.broadcasts == 1
    registry = backend.registry[paths.uninstall_key]
    assert registry["DisplayName"] == ("ForgeAI", installer.REG_SZ)
    assert registry["DisplayVersion"] == (__version__, installer.REG_SZ)
    assert registry["Publisher"] == ("Vijayaragavan", installer.REG_SZ)
    assert registry["DisplayIcon"] == (f"{target / 'forgeai.exe'},0", installer.REG_SZ)
    assert registry["InstallLocation"] == (str(target), installer.REG_SZ)
    assert registry["UninstallString"] == (
        f'"{target / "ForgeAI-Uninstall.exe"}"',
        installer.REG_SZ,
    )
    assert registry["QuietUninstallString"] == (
        f'"{target / "ForgeAI-Uninstall.exe"}" --quiet',
        installer.REG_SZ,
    )
    assert registry["EstimatedSize"][1] == installer.REG_DWORD
    assert registry["EstimatedSize"][0] >= 1
    assert registry["NoModify"] == (1, installer.REG_DWORD)
    assert registry["NoRepair"] == (1, installer.REG_DWORD)
    assert registry["URLInfoAbout"] == (installer.PROJECT_URL, installer.REG_SZ)
    assert "unsigned build" in registry["Comments"][0]
    shortcut = backend.shortcuts[str(paths.shortcut_path)]
    assert shortcut == {
        "target": str(target / "forgeai.exe"),
        "working_dir": str(paths.home),
        "description": f"ForgeAI {__version__} - local coding agent",
        "icon": str(target / "forgeai.exe"),
    }
    assert (paths.shortcut_path).is_file()
    assert len(backend.launched) == 1
    executable, working_dir, launch_env = backend.launched[0]
    assert executable == target / "forgeai.exe"
    assert working_dir == paths.home
    assert launch_env["PATH"].startswith(str(target))
    assert str(target) in launch_env["PATH"]
    log = (data_dir / "logs" / "installer.log").read_text("utf8")
    assert f"Installed ForgeAI {__version__} (install) at {target}" in log
    statuses = [item[0] for item in progress]
    assert statuses[0] == "Checking"
    assert "Installing" in statuses
    assert statuses[-1] == "Ready"
    assert progress[-1][1] == f"ForgeAI {__version__} installed in {target}"
    byte_reports = [item for item in progress if item[2] is not None]
    assert byte_reports
    assert all(item[3] == result.installed_bytes for item in byte_reports)
    assert any(item[2] == result.installed_bytes for item in byte_reports)


def test_install_without_path_shortcut_or_launch(setup):
    result = install_ok(
        setup,
        InstallOptions(create_shortcut=False, launch=False, register_path=False),
    )
    assert result.path_registered is False
    assert result.shortcut_registered == ""
    assert setup.backend.path_value is None
    assert setup.backend.shortcuts == {}
    assert setup.backend.launched == []
    assert setup.backend.broadcasts == 0
    manifest = manifest_of(setup.paths.install_dir)
    assert manifest["path_registered"] is False
    assert manifest["shortcut"] == ""
    assert setup.backend.registry[setup.paths.uninstall_key]["InstallLocation"][0] == (
        str(setup.paths.install_dir)
    )


def _record_obsolete_file(target, name):
    path = target / name
    path.write_bytes(b"old")
    document = manifest_of(target)
    document["files"].append({"path": name, "bytes": 3})
    (target / MANIFEST).write_text(json.dumps(document), encoding="utf8")


def test_install_and_uninstall_refuse_unrelated_project_files(setup):
    install_ok(setup, InstallOptions(launch=False))
    project = setup.paths.install_dir / "project"
    project.mkdir()
    note = project / "notes.txt"
    note.write_bytes(b"preserve")
    with pytest.raises(InstallerError, match="unrecognized files"):
        install_ok(setup)
    with pytest.raises(InstallerError, match="unrecognized files"):
        installer.uninstall_forgeai(setup.paths, setup.backend, env=setup.env)
    assert note.read_bytes() == b"preserve"
    assert setup.paths.uninstall_key in setup.backend.registry


def test_consent_removes_only_known_data_and_owned_registration(setup):
    setup.backend.path_value = str(setup.paths.install_dir)
    install_ok(setup, InstallOptions(launch=False))
    shortcut = setup.paths.shortcut_path
    shortcut.write_bytes(b"user replacement")
    root = setup.paths.data_dir
    (root / "venv").mkdir()
    (root / "venv" / "pyvenv.cfg").write_bytes(b"developer")
    (root / "prompt_history").write_bytes(b"private")
    downloads = root / "runtime" / "installers"
    downloads.mkdir(parents=True, exist_ok=True)
    (downloads / "OllamaSetup.part.exe").write_bytes(b"partial download")
    (downloads / "other.exe").write_bytes(b"not managed")
    result = installer.uninstall_forgeai(
        setup.paths,
        setup.backend,
        env=setup.env,
        options=UninstallOptions(delete_user_data=True),
        approve_data_delete=lambda _: True,
    )
    assert result.data_removed and not (root / "prompt_history").exists()
    assert not (downloads / "OllamaSetup.part.exe").exists()
    assert (downloads / "other.exe").read_bytes() == b"not managed"
    assert (root / "venv" / "pyvenv.cfg").read_bytes() == b"developer"
    assert setup.backend.path_value == str(setup.paths.install_dir)
    assert shortcut.read_bytes() == b"user replacement"


def test_install_repair_and_upgrade_replace_files_but_preserve_data(setup):
    install_no_shortcut = InstallOptions(create_shortcut=False, launch=False)
    install_ok(setup, install_no_shortcut)
    target = setup.paths.install_dir
    data_file = setup.paths.data_dir / "workspaces.json"
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text('{"recent": []}', encoding="utf8")
    (target / "forgeai.exe").write_bytes(b"tampered")
    _record_obsolete_file(target, "obsolete.txt")
    result = install_ok(setup, install_no_shortcut)
    assert result.action == "repair"
    assert result.existing_data_preserved is True
    assert (target / "forgeai.exe").read_bytes() == b"MZ-forgeai-app"
    assert not (target / "obsolete.txt").exists()
    assert data_file.read_text("utf8") == '{"recent": []}'
    manifest_path = target / MANIFEST
    manifest = json.loads(manifest_path.read_text("utf8"))
    manifest["version"] = "0.1.0"
    manifest_path.write_text(json.dumps(manifest), encoding="utf8")
    _record_obsolete_file(target, "stale-from-010.txt")
    result = install_ok(setup, install_no_shortcut)
    assert result.action == "upgrade"
    assert result.existing_data_preserved is True
    assert not (target / "stale-from-010.txt").exists()
    assert manifest_of(target)["version"] == __version__
    assert data_file.read_text("utf8") == '{"recent": []}'
    leftovers = [
        item.name
        for item in setup.paths.install_dir.parent.iterdir()
        if item.name.startswith(".ForgeAI-")
    ]
    assert leftovers == []


def test_install_existing_shortcut_replaced_and_backup_removed(setup):
    paths = setup.paths
    paths.shortcut_path.parent.mkdir(parents=True)
    paths.shortcut_path.write_bytes(b"old shortcut")
    with pytest.raises(InstallerError, match="occupied by another item"):
        install_ok(setup, InstallOptions(launch=False))
    assert paths.shortcut_path.read_bytes() == b"old shortcut"
    paths.shortcut_path.unlink()
    install_ok(setup, InstallOptions(launch=False))
    install_ok(setup, InstallOptions(launch=False))
    assert paths.shortcut_path.read_bytes() == b"shortcut-placeholder"
    backup_files = [
        item.name
        for item in paths.shortcut_path.parent.iterdir()
        if "forgeai-backup" in item.name
    ]
    assert backup_files == []


def test_install_duplicate_free_path_across_repairs(setup):
    backend = setup.backend
    backend.path_value = "C:\\Keep"
    backend.path_kind = installer.REG_SZ
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    first = entries(backend.path_value)
    assert norm(first[0]) == norm(setup.paths.install_dir)
    assert first[1:] == ["C:\\Keep"]
    assert backend.path_kind == installer.REG_SZ
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    second = entries(backend.path_value)
    assert second == first
    assert sum(1 for item in second if norm(item) == norm(setup.paths.install_dir)) == 1


def test_install_conflict_requires_approval(setup):
    paths = setup.paths
    conflict_dir = setup.tmp_path / "old-bin"
    conflict_dir.mkdir()
    old_launcher = conflict_dir / "forgeai.exe"
    old_launcher.write_bytes(b"existing launcher")
    setup.env["PATH"] = str(conflict_dir)
    setup.backend.path_value = str(conflict_dir)
    with pytest.raises(
        InstallerError, match="Another forgeai command was found on PATH"
    ):
        install_ok(
            setup,
            InstallOptions(create_shortcut=False, launch=False),
        )
    assert not paths.install_dir.exists()
    assert setup.backend.registry == {}
    assert setup.backend.path_value == str(conflict_dir)
    with pytest.raises(InstallerCancelled) as cancelled:
        install_ok(
            setup,
            InstallOptions(create_shortcut=False, launch=False),
            approve_conflict=lambda detail: False,
        )
    assert cancelled.value.code == 130
    assert not paths.install_dir.exists()
    assert old_launcher.read_bytes() == b"existing launcher"
    assert setup.backend.path_value == str(conflict_dir)
    progress = []
    result = install_ok(
        setup,
        InstallOptions(create_shortcut=False, launch=False),
        approve_conflict=lambda detail: True,
        progress=lambda *args: progress.append(args),
    )
    assert result.conflicts == (str(old_launcher.resolve()),)
    assert old_launcher.read_bytes() == b"existing launcher"
    assert entries(setup.backend.path_value)[0] == str(paths.install_dir)
    assert entries(setup.backend.path_value)[1] == str(conflict_dir)
    assert "Waiting for approval" in [item[0] for item in progress]
    # Explicit pre-approval skips the callback and still preserves the launcher.
    other = replace(
        paths,
        install_dir=setup.tmp_path / "second",
        start_menu_root=setup.tmp_path / "menu2",
    )
    other_backend = FakeBackend()
    result = installer.install_forgeai(
        other,
        setup.payload,
        other_backend,
        InstallOptions(
            create_shortcut=False,
            launch=False,
            register_path=False,
            accept_conflicts=True,
        ),
        env=setup.env,
    )
    assert result.action == "install"
    assert result.conflicts == (str(old_launcher.resolve()),)
    assert old_launcher.read_bytes() == b"existing launcher"
    assert other_backend.registry[other.uninstall_key]["InstallLocation"][0] == str(
        other.install_dir
    )


def test_install_cancel_before_start_and_during_copy(setup):
    options = InstallOptions(create_shortcut=False, launch=False)
    progress = []
    with pytest.raises(InstallerCancelled) as excinfo:
        import_ok = installer.install_forgeai(
            setup.paths,
            setup.payload,
            setup.backend,
            options,
            env=setup.env,
            cancelled=lambda: True,
            progress=lambda *args: progress.append(args),
        )
        assert import_ok is None
    assert excinfo.value.code == 130
    assert not setup.paths.install_dir.exists()
    assert "write_registry" not in setup.backend.calls
    assert "write_path" not in setup.backend.calls
    assert "create_shortcut" not in setup.backend.calls
    assert "launch" not in setup.backend.calls
    assert progress[-1][0] == "Cancelled"
    payload = make_payload(
        setup.tmp_path,
        {
            "forgeai.exe": b"x" * (installer.CHUNK * 2 + 17),
            "ForgeAI-Uninstall.exe": b"u",
        },
        "large.zip",
    )
    flag = {"cancelled": False}
    progress = []

    def on_progress(status, detail, done, total):
        progress.append((status, detail, done, total))
        if status == "Installing":
            flag["cancelled"] = True

    with pytest.raises(InstallerCancelled):
        installer.install_forgeai(
            setup.paths,
            payload,
            setup.backend,
            options,
            env=setup.env,
            cancelled=lambda: flag["cancelled"],
            progress=on_progress,
        )
    assert not setup.paths.install_dir.exists()
    assert setup.backend.registry == {}
    assert setup.backend.path_value is None
    assert setup.backend.shortcuts == {}
    assert progress[-1][0] == "Cancelled"
    leftovers = [
        item
        for item in setup.tmp_path.rglob("*")
        if item.name.startswith(".ForgeAI-install-")
    ]
    assert leftovers == []


def test_install_rollback_when_path_write_fails(setup):
    backend = setup.backend
    backend.path_value = "C:\\Keep"
    backend.path_kind = installer.REG_EXPAND_SZ
    backend.fail["write_path"] = OSError("access denied")
    progress = []
    with pytest.raises(InstallerError, match="Could not update the per-user PATH"):
        install_ok(
            setup,
            InstallOptions(launch=False),
            progress=lambda *args: progress.append(args),
        )
    assert backend.path_value == "C:\\Keep"
    assert backend.path_kind == installer.REG_EXPAND_SZ
    assert backend.registry == {}
    assert backend.shortcuts == {}
    assert not setup.paths.install_dir.exists()
    assert not setup.paths.shortcut_path.exists()
    assert backend.broadcasts == 0
    assert backend.launched == []
    assert progress[-1][0] == "Failed"


def test_install_rollback_restores_previous_files_path_and_registry(setup):
    options = InstallOptions(create_shortcut=False, launch=False)
    install_ok(setup, options)
    target = setup.paths.install_dir
    _record_obsolete_file(target, "user-marker.txt")
    (target / "user-marker.txt").write_text("keep me", encoding="utf8")
    backend = setup.backend
    backend.path_value = "C:\\Keep"
    backend.fail["write_registry"] = OSError("registry denied")
    existed = target.exists()
    assert existed
    with pytest.raises(InstallerError, match="changes were rolled back"):
        install_ok(setup, options)
    assert target.is_dir()
    assert (target / "user-marker.txt").read_text("utf8") == "keep me"
    assert backend.path_value == "C:\\Keep"
    assert backend.registry[setup.paths.uninstall_key]["InstallLocation"][0] == str(
        target
    )
    assert backend.launched == []
    # A subsequent install still works after the rollback.
    backend.fail.pop("write_registry")
    result = install_ok(setup, options)
    assert result.action == "repair"
    assert not (target / "user-marker.txt").exists()


def test_install_rollback_on_registry_read_and_path_read_failures(setup):
    backend = setup.backend
    backend.fail["read_path"] = OSError("denied")
    with pytest.raises(InstallerError, match="Could not read the per-user PATH"):
        install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    assert not setup.paths.install_dir.exists()
    backend.fail.pop("read_path")
    backend.fail["read_registry"] = OSError("denied")
    with pytest.raises(InstallerError, match="Could not inspect ForgeAI registration"):
        install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    assert not setup.paths.install_dir.exists()
    assert backend.path_value is None


def test_install_shortcut_failure_restores_existing_shortcut_and_state(setup):
    paths = setup.paths
    backend = setup.backend
    install_ok(setup, InstallOptions(launch=False))
    original_registry = dict(backend.registry)
    backend.path_value = "C:\\Keep"
    backend.path_kind = installer.REG_SZ
    backend.fail["create_shortcut"] = OSError("denied")
    with pytest.raises(
        InstallerError, match="Could not create the Start Menu shortcut"
    ):
        install_ok(setup, InstallOptions(create_shortcut=True, launch=False))
    assert paths.shortcut_path.read_bytes() == b"shortcut-placeholder"
    assert backend.path_value == "C:\\Keep"
    assert backend.path_kind == installer.REG_SZ
    assert backend.registry == original_registry
    assert (paths.install_dir / "forgeai.exe").exists()
    backup_files = [
        item.name
        for item in paths.shortcut_path.parent.iterdir()
        if "forgeai-backup" in item.name
    ]
    assert backup_files == []
    # InstallerError from the backend is preserved and still rolls back.
    backend.fail["create_shortcut"] = InstallerError("explicit shortcut failure")
    backend.fail.pop("write_registry", None)
    with pytest.raises(InstallerError, match="explicit shortcut failure"):
        install_ok(setup, InstallOptions(create_shortcut=True, launch=False))
    assert paths.shortcut_path.read_bytes() == b"shortcut-placeholder"
    assert (paths.install_dir / "forgeai.exe").exists()


def test_install_shortcut_not_created_rolls_back(setup):
    class NoShortcutBackend(FakeBackend):
        def create_shortcut(self, path, target, working_dir, description, icon):
            return None

    setup.backend = NoShortcutBackend()
    with pytest.raises(
        InstallerError, match="Could not create the Start Menu shortcut"
    ):
        install_ok(setup, InstallOptions(launch=False))
    assert not setup.paths.shortcut_path.exists()
    assert not setup.paths.install_dir.exists()
    assert setup.backend.registry == {}


def test_install_shortcut_occupied_by_directory_fails_cleanly(setup):
    paths = setup.paths
    paths.shortcut_path.mkdir(parents=True, exist_ok=True)
    with pytest.raises(InstallerError, match="occupied by another item"):
        install_ok(setup, InstallOptions(launch=False))
    assert not paths.install_dir.exists()
    assert setup.backend.registry == {}
    assert setup.backend.path_value is None
    assert paths.shortcut_path.is_dir()


def test_install_launch_failure_is_a_warning_not_a_failure(setup):
    setup.backend.fail["launch"] = OSError("no desktop")
    result = install_ok(setup, InstallOptions(create_shortcut=False))
    assert result.launch_error
    assert "could not be launched" in result.launch_error
    assert result.warnings == (result.launch_error,)
    assert result.executable.is_file()
    log = (setup.paths.data_dir / "logs" / "installer.log").read_text("utf8")
    assert "Launch after install failed" in log


def test_install_backup_cleanup_failure_warns_but_keeps_new_install(setup, monkeypatch):
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    target = setup.paths.install_dir
    _record_obsolete_file(target, "old-app.txt")
    real_rmtree = shutil.rmtree

    def guarded_rmtree(path, *args, **kwargs):
        if Path(path).name.startswith(".ForgeAI-backup-"):
            raise OSError("locked backup")
        return real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(installer.shutil, "rmtree", guarded_rmtree)
    result = install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    assert result.action == "repair"
    assert any("could not be fully removed" in warning for warning in result.warnings)
    assert (target / "forgeai.exe").is_file()
    backups = list(target.parent.glob(".ForgeAI-backup-*"))
    assert len(backups) == 1


def test_install_generic_failure_rolls_back_without_raw_details(setup):
    class ExplodingBackend(FakeBackend):
        def write_registry(self, key, values):
            raise RuntimeError("secret internal detail")

    setup.backend = ExplodingBackend()
    with pytest.raises(InstallerError) as excinfo:
        install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    message = str(excinfo.value)
    assert "Installation failed" in message
    assert "secret internal detail" not in message
    assert not setup.paths.install_dir.exists()
    assert setup.backend.path_value is None


def test_install_rejects_running_frozen_setup_from_target(setup, monkeypatch, tmp_path):
    target = setup.paths.install_dir
    target.mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(target / "Setup.exe"))
    with pytest.raises(
        InstallerError, match="running from inside the installation folder"
    ):
        install_ok(setup, InstallOptions(launch=False))
    assert not (target / MANIFEST).exists()
    assert setup.backend.registry == {}


def test_install_rejects_empty_or_bad_payload_before_changes(setup):
    empty = setup.tmp_path / "empty.zip"
    with pytest.raises(InstallerError, match="missing or unsafe"):
        installer.install_forgeai(setup.paths, empty, setup.backend, env=setup.env)
    assert not setup.paths.install_dir.exists()
    assert setup.backend.registry == {}


def test_install_write_path_none_creates_new_path_value(setup):
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    assert setup.backend.path_value == str(setup.paths.install_dir)
    assert setup.backend.path_kind is None


def test_install_errors_from_backend_preserved(setup):
    backend = setup.backend
    options = InstallOptions(create_shortcut=False, launch=False)
    backend.fail["write_registry"] = InstallerError("explicit registry write error")
    with pytest.raises(InstallerError, match="explicit registry write error"):
        install_ok(setup, options)
    assert not setup.paths.install_dir.exists()
    assert backend.path_value is None
    backend.fail.pop("write_registry")
    backend.fail["read_registry"] = InstallerError("explicit read error")
    with pytest.raises(InstallerError, match="explicit read error"):
        install_ok(setup, options)
    assert not setup.paths.install_dir.exists()
    backend.fail.pop("read_registry")
    backend.fail["write_path"] = InstallerError("explicit path error")
    with pytest.raises(InstallerError, match="explicit path error"):
        install_ok(setup, options)
    assert not setup.paths.install_dir.exists()


def test_uninstall_preserves_data_and_removes_only_owned_items(setup):
    install_ok(setup, InstallOptions(launch=False))
    paths = setup.paths
    backend = setup.backend
    target = paths.install_dir
    data_marker = paths.data_dir / "private.txt"
    data_marker.write_text("settings", encoding="utf8")
    project = setup.tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("print('hi')", encoding="utf8")
    other = setup.tmp_path / "other-bin"
    backend.path_value = f"C:\\Tools;{target};{other};{target}"
    progress = []
    result = installer.uninstall_forgeai(
        paths,
        backend,
        env=setup.env,
        progress=lambda *args: progress.append(args),
    )
    assert result.version == __version__
    assert result.install_dir == target
    assert result.app_removed is True
    assert result.data_removed is False
    assert result.data_preserved is True
    assert result.warnings == ()
    assert not target.exists()
    assert data_marker.read_text("utf8") == "settings"
    assert (project / "main.py").read_text("utf8") == "print('hi')"
    assert backend.path_value == f"C:\\Tools;{other}"
    assert paths.uninstall_key not in backend.registry
    assert not paths.shortcut_path.exists()
    assert paths.shortcut_path in backend.removed_shortcuts
    assert backend.broadcasts == 2
    log = (paths.data_dir / "logs" / "installer.log").read_text("utf8")
    assert f"Uninstalled ForgeAI from {target}; user data preserved" in log
    assert progress[0][0] == "Checking"
    assert progress[-1] == ("Ready", "ForgeAI was uninstalled", None, None)
    backups = [
        item
        for item in paths.shortcut_path.parent.iterdir()
        if "forgeai-backup" in item.name
    ]
    assert backups == []


def test_uninstall_only_path_entry_deletes_path_value(setup):
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    backend = setup.backend
    assert backend.path_value == str(setup.paths.install_dir)
    result = installer.uninstall_forgeai(setup.paths, backend, env=setup.env)
    assert result.app_removed is True
    assert backend.path_value is None
    assert backend.path_kind is None
    assert backend.broadcasts == 2


def test_uninstall_leaves_other_folder_registration_unchanged(setup):
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    backend = setup.backend
    other = setup.tmp_path / "OtherForgeAI"
    registry = dict(backend.registry[setup.paths.uninstall_key])
    registry["InstallLocation"] = (str(other), installer.REG_SZ)
    backend.registry[setup.paths.uninstall_key] = registry
    result = installer.uninstall_forgeai(setup.paths, backend, env=setup.env)
    assert any(
        "different folder was left unchanged" in item for item in result.warnings
    )
    assert backend.registry[setup.paths.uninstall_key] == registry
    assert not setup.paths.install_dir.exists()
    # A foreign registration cannot establish ownership of a PATH entry.
    assert backend.path_value == str(setup.paths.install_dir)


def test_uninstall_with_missing_folder_cleans_registration_path_and_shortcut(setup):
    install_ok(setup, InstallOptions(launch=False))
    paths = setup.paths
    backend = setup.backend
    shutil.rmtree(paths.install_dir)
    data_marker = paths.data_dir / "keep.txt"
    data_marker.write_text("keep", encoding="utf8")
    result = installer.uninstall_forgeai(paths, backend, env=setup.env)
    assert result.app_removed is True
    assert result.version == ""
    assert any(
        "application folder was already missing" in item for item in result.warnings
    )
    assert paths.uninstall_key not in backend.registry
    assert backend.path_value is None
    assert not paths.shortcut_path.exists()
    assert data_marker.read_text("utf8") == "keep"


def test_uninstall_without_installation_does_nothing(setup):
    paths = setup.paths
    backend = setup.backend
    with pytest.raises(InstallerError, match="not installed in that folder"):
        installer.uninstall_forgeai(paths, backend, env=setup.env)
    paths.install_dir.mkdir(parents=True)
    with pytest.raises(InstallerError, match="installation record is missing"):
        installer.uninstall_forgeai(paths, backend, env=setup.env)
    assert paths.install_dir.is_dir()
    shutil.rmtree(paths.install_dir)
    # Registry owned by a different folder is not enough to remove it.
    backend.registry[paths.uninstall_key] = {
        "InstallLocation": (str(setup.tmp_path / "elsewhere"), installer.REG_SZ)
    }
    with pytest.raises(InstallerError, match="not installed in that folder"):
        installer.uninstall_forgeai(paths, backend, env=setup.env)
    assert paths.uninstall_key in backend.registry
    assert not paths.install_dir.exists()


def test_uninstall_corrupt_manifest_or_link_target_refused(setup):
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    manifest = setup.paths.install_dir / MANIFEST
    manifest.write_text("{broken", encoding="utf8")
    with pytest.raises(InstallerError, match="record is invalid"):
        installer.uninstall_forgeai(setup.paths, setup.backend, env=setup.env)
    assert setup.paths.install_dir.is_dir()
    manifest.unlink()
    manifest.write_bytes(b"{}")
    manifest.unlink()
    # Missing manifest now reports the missing-record error.
    with pytest.raises(InstallerError, match="installation record is missing"):
        installer.uninstall_forgeai(setup.paths, setup.backend, env=setup.env)
    assert setup.paths.install_dir.is_dir()


def test_uninstall_delete_user_data_requires_separate_consent(setup):
    install_ok(setup, InstallOptions(launch=False))
    paths = setup.paths
    backend = setup.backend
    target = paths.install_dir
    marker = paths.data_dir / "prompt_history"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("line", encoding="utf8")
    models = setup.tmp_path / "ollama-models"
    models.mkdir()
    (models / "model.bin").write_bytes(b"weights")
    project = setup.tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("code", encoding="utf8")
    with pytest.raises(InstallerCancelled) as excinfo:
        installer.uninstall_forgeai(
            paths,
            backend,
            options=UninstallOptions(delete_user_data=True),
            env=setup.env,
        )
    assert excinfo.value.code == 130
    assert target.is_dir()
    assert marker.read_text("utf8") == "line"
    assert paths.uninstall_key in backend.registry
    assert backend.path_value is not None
    assert paths.shortcut_path.is_file()
    seen = []

    def decline(detail):
        seen.append(detail)
        return False

    with pytest.raises(InstallerCancelled):
        installer.uninstall_forgeai(
            paths,
            backend,
            options=UninstallOptions(delete_user_data=True),
            env=setup.env,
            approve_data_delete=decline,
        )
    assert seen and str(paths.data_dir) in seen[0]
    assert "Ollama models are never deleted" in seen[0]
    assert target.is_dir()
    approved = []

    def accept(detail):
        approved.append(detail)
        return True

    result = installer.uninstall_forgeai(
        paths,
        backend,
        options=UninstallOptions(delete_user_data=True),
        env=setup.env,
        approve_data_delete=accept,
    )
    assert approved
    assert result.app_removed is True
    assert result.data_removed is True
    assert result.data_preserved is False
    assert result.warnings == ()
    assert not target.exists()
    assert not paths.data_dir.exists()
    assert paths.uninstall_key not in backend.registry
    assert backend.path_value is None
    assert not paths.shortcut_path.exists()
    assert (models / "model.bin").read_bytes() == b"weights"
    assert (project / "main.py").read_text("utf8") == "code"


def test_uninstall_unsafe_user_data_locations_refused(setup):
    install_ok(setup, InstallOptions(launch=False))
    paths = setup.paths
    other_name = replace(paths, data_dir=setup.tmp_path / "Other")
    other_name.data_dir.mkdir()
    (other_name.data_dir / "keep").write_text("x", encoding="utf8")
    with pytest.raises(InstallerError, match="unexpected user-data folder"):
        installer.uninstall_forgeai(
            other_name,
            setup.backend,
            options=UninstallOptions(delete_user_data=True),
            env=setup.env,
            approve_data_delete=lambda detail: True,
        )
    assert paths.install_dir.is_dir()
    assert (other_name.data_dir / "keep").read_text("utf8") == "x"
    with pytest.raises(InstallerError, match="separate from ForgeAI"):
        installer.uninstall_forgeai(
            replace(paths, data_dir=paths.home),
            setup.backend,
            options=UninstallOptions(delete_user_data=True),
            env=setup.env,
            approve_data_delete=lambda detail: True,
        )
    assert paths.install_dir.is_dir()
    file_data = replace(paths, data_dir=setup.tmp_path / "ForgeAI")
    file_data.data_dir.write_text("not a folder", encoding="utf8")
    with pytest.raises(InstallerError, match="not an ordinary directory"):
        installer._validate_data_delete(file_data, setup.env)
    assert paths.install_dir.is_dir()
    link_data = setup.tmp_path / "linked-data" / "ForgeAI"
    link_data.parent.mkdir()
    real_data = setup.tmp_path / "real-data"
    real_data.mkdir()
    try:
        os.symlink(real_data, link_data, target_is_directory=True)
    except (OSError, NotImplementedError):
        return
    with pytest.raises(InstallerError, match="not an ordinary directory"):
        installer._validate_data_delete(replace(paths, data_dir=link_data), setup.env)


def test_validate_data_delete_rejects_home_ancestor_and_root(setup):
    paths = setup.paths
    ancestor_home = setup.tmp_path / "ForgeAI" / "home"
    with pytest.raises(InstallerError, match="unsafe user-data location"):
        installer._validate_data_delete(
            replace(
                paths,
                home=ancestor_home,
                data_dir=setup.tmp_path / "ForgeAI",
            ),
            setup.env,
        )
    root = Path(setup.tmp_path.anchor)
    with pytest.raises(InstallerError, match="unsafe user-data location"):
        installer._validate_data_delete(replace(paths, data_dir=root), setup.env)
    protected = Path(setup.env["SystemRoot"]) / "ForgeAI"
    with pytest.raises(InstallerError, match="protected system folder"):
        installer._validate_data_delete(replace(paths, data_dir=protected), setup.env)


def test_uninstall_rolls_back_on_registry_and_path_failures(setup):
    install_ok(setup, InstallOptions(launch=False))
    paths = setup.paths
    backend = setup.backend
    original_path = backend.path_value
    original_registry = dict(backend.registry[paths.uninstall_key])
    backend.fail["delete_registry"] = OSError("denied")
    with pytest.raises(InstallerError, match="installation was restored"):
        installer.uninstall_forgeai(paths, backend, env=setup.env)
    assert paths.install_dir.is_dir()
    assert manifest_of(paths.install_dir)["version"] == __version__
    assert backend.registry[paths.uninstall_key] == original_registry
    assert backend.path_value == original_path
    assert paths.shortcut_path.is_file()
    backend.fail.pop("delete_registry")
    backend.path_value = f"{original_path};C:\\Other"
    previous_path = backend.path_value
    backend.fail["write_path"] = OSError("denied")
    with pytest.raises(InstallerError, match="installation was restored"):
        installer.uninstall_forgeai(paths, backend, env=setup.env)
    assert paths.install_dir.is_dir()
    assert backend.registry[paths.uninstall_key] == original_registry
    assert backend.path_value == previous_path
    assert paths.shortcut_path.is_file()


def test_uninstall_rolls_back_on_shortcut_failure_and_restores_backup(setup):
    install_ok(setup, InstallOptions(launch=False))
    paths = setup.paths
    backend = setup.backend
    original_path = backend.path_value
    original_registry = dict(backend.registry[paths.uninstall_key])
    shortcut_bytes = paths.shortcut_path.read_bytes()
    backend.fail["remove_shortcut"] = OSError("denied")
    with pytest.raises(InstallerError, match="installation was restored"):
        installer.uninstall_forgeai(paths, backend, env=setup.env)
    assert paths.install_dir.is_dir()
    assert backend.registry[paths.uninstall_key] == original_registry
    assert backend.path_value == original_path
    assert paths.shortcut_path.read_bytes() == shortcut_bytes
    backups = [
        item
        for item in paths.shortcut_path.parent.iterdir()
        if "forgeai-backup" in item.name
    ]
    assert backups == []
    # Retrying after the failure succeeds cleanly.
    backend.fail.pop("remove_shortcut")
    result = installer.uninstall_forgeai(paths, backend, env=setup.env)
    assert result.app_removed is True
    assert not paths.install_dir.exists()


def test_uninstall_restore_failure_is_reported(setup):
    install_ok(setup, InstallOptions(launch=False))
    paths = setup.paths
    backend = setup.backend
    previous_path = f"{paths.install_dir};C:\\Other"
    backend.path_value = previous_path
    backend.fail["write_path"] = OSError("write denied")
    with pytest.raises(InstallerError, match="installation was restored"):
        installer.uninstall_forgeai(paths, backend, env=setup.env)
    # Rollback is best effort: the error is reported and app files are restored.
    assert paths.install_dir.is_dir()
    assert paths.uninstall_key in backend.registry
    assert backend.path_value == previous_path
    assert not any(
        item.name.startswith(".ForgeAI-uninstall-")
        for item in paths.install_dir.parent.iterdir()
    )


def test_uninstall_data_deletion_failure_warns_and_keeps_data(setup, monkeypatch):
    install_ok(setup, InstallOptions(create_shortcut=False, launch=False))
    paths = setup.paths
    backend = setup.backend
    marker = paths.data_dir / "config.toml"
    marker.write_text("keep", encoding="utf8")
    real_rmtree = installer._remove_user_files

    def guarded_rmtree(path, *args, **kwargs):
        if Path(path).resolve(strict=False) == paths.data_dir.resolve(strict=False):
            raise OSError("data locked")
        return real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(installer, "_remove_user_files", guarded_rmtree)
    result = installer.uninstall_forgeai(
        paths,
        backend,
        options=UninstallOptions(delete_user_data=True),
        env=setup.env,
        approve_data_delete=lambda detail: True,
    )
    assert result.app_removed is True
    assert result.data_removed is False
    assert result.data_preserved is True
    assert any(
        "user-data folder could not be fully removed" in item
        for item in result.warnings
    )
    assert marker.read_text("utf8") == "keep"
    assert not paths.install_dir.exists()


def test_uninstall_bad_target_link_or_file_refused(setup, tmp_path):
    file_target = tmp_path / "not-a-dir"
    file_target.write_text("x", encoding="utf8")
    with pytest.raises(InstallerError, match="not a folder"):
        installer.uninstall_forgeai(
            replace(setup.paths, install_dir=file_target), setup.backend, env=setup.env
        )
    real = tmp_path / "real-target"
    real.mkdir()
    link = tmp_path / "linked-target"
    try:
        os.symlink(real, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlinks are unavailable on this host")
    with pytest.raises(InstallerError, match="link or reparse"):
        installer.uninstall_forgeai(
            replace(setup.paths, install_dir=link), setup.backend, env=setup.env
        )


def test_registry_helper_contract():
    assert installer._registry_location(None) == ""
    assert installer._registry_location({}) == ""
    assert installer._registry_location({"InstallLocation": "not-a-tuple"}) == ""
    assert (
        installer._registry_location({"InstallLocation": (123, installer.REG_SZ)}) == ""
    )
    assert (
        installer._registry_location(
            {"InstallLocation": ("C:\\ForgeAI", installer.REG_SZ)}
        )
        == "C:\\ForgeAI"
    )


def test_emit_ignores_broken_progress_callback(setup):
    def broken(*args):
        raise RuntimeError("UI closed")

    installer._emit(broken, "Checking", "Test")
    installer._emit(None, "Checking", "Test")
    result = install_ok(
        setup,
        InstallOptions(create_shortcut=False, launch=False),
        progress=broken,
    )
    assert result.action == "install"


def test_frozen_detection_and_relocation(tmp_path, monkeypatch):
    install_dir = tmp_path / "install"
    install_dir.mkdir()
    outside = tmp_path / "elsewhere" / "ForgeAI-Uninstall.exe"
    outside.parent.mkdir()
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    monkeypatch.setattr(sys, "executable", str(install_dir / "ForgeAI-Uninstall.exe"))
    assert not installer._is_frozen_in_dir(install_dir)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert installer._is_frozen_in_dir(install_dir)
    assert not installer._is_frozen_in_dir(tmp_path / "other")
    monkeypatch.setattr(sys, "executable", str(outside))
    assert not installer._is_frozen_in_dir(install_dir)
    assert installer._is_frozen_in_dir(outside.parent)

    paths = installer.paths_from_env(make_env(tmp_path))
    monkeypatch.setattr(installer, "_is_windows", lambda: False)
    assert installer._relocate_uninstaller([], paths, {}) is None
    monkeypatch.setattr(installer, "_is_windows", lambda: True)
    assert (
        installer._relocate_uninstaller([], paths, {installer.RELOCATED_ENV: "1"})
        is None
    )
    assert installer._relocate_uninstaller([], paths, {}) is None

    fake_install = paths.install_dir
    fake_install.mkdir(parents=True)
    monkeypatch.setattr(sys, "executable", str(fake_install / "ForgeAI-Uninstall.exe"))
    assert installer._is_frozen_in_dir(fake_install)
    temp_root = tmp_path / "ForgeAI-Uninstall-test"
    temp_root.mkdir()
    monkeypatch.setattr(installer.tempfile, "mkdtemp", lambda prefix="": str(temp_root))
    copied = []

    def fake_copy(source, destination):
        copied.append((Path(source), Path(destination)))
        Path(destination).write_bytes(b"fake uninstaller")

    monkeypatch.setattr(installer.shutil, "copy2", fake_copy)
    calls = []

    class Completed:
        returncode = 0

    def fake_run(args, **kwargs):
        calls.append(("run", args, kwargs))
        return Completed()

    monkeypatch.setattr(installer.subprocess, "run", fake_run)
    status = installer._relocate_uninstaller(
        ["--quiet", "--delete-user-data"],
        paths,
        {},
    )
    assert status == 0
    assert copied and copied[0][1] == temp_root / installer.UNINSTALLER_NAME
    mode, child_args, child_kwargs = calls[0]
    assert mode == "run"
    assert child_args[0] == str(temp_root / installer.UNINSTALLER_NAME)
    assert child_args[1:4] == ["--install-dir", str(paths.install_dir), "--quiet"]
    assert child_kwargs["env"][installer.RELOCATED_ENV] == "1"
    assert child_kwargs["env"][installer.TEMP_DIR_ENV] == str(temp_root)
    assert (
        child_kwargs["stdout"] == child_kwargs["stderr"] == installer.subprocess.DEVNULL
    )
    assert not temp_root.exists()

    temp_root.mkdir()
    calls.clear()

    class PopenRecorder:
        def __init__(self, args, **kwargs):
            calls.append(("popen", args, kwargs))

    monkeypatch.setattr(installer.subprocess, "Popen", PopenRecorder)
    status = installer._relocate_uninstaller([], paths, {})
    assert status == 0
    assert calls and calls[0][0] == "popen"
    assert calls[0][1][0] == str(temp_root / installer.UNINSTALLER_NAME)
    assert calls[0][2]["env"][installer.RELOCATED_ENV] == "1"
    assert temp_root.exists()
    # Explicit --install-dir is not duplicated.
    calls.clear()
    installer._relocate_uninstaller(
        ["--install-dir", str(paths.install_dir)], paths, {}
    )
    assert calls[0][1][1:3] == ["--install-dir", str(paths.install_dir)]
    shutil.rmtree(temp_root, ignore_errors=True)

    # Copy failure and launch failure are reported cleanly.
    def failing_copy(source, destination):
        raise OSError("disk full")

    temp_root.mkdir()
    monkeypatch.setattr(installer.shutil, "copy2", failing_copy)
    with pytest.raises(InstallerError, match="Could not copy the uninstaller"):
        installer._relocate_uninstaller([], paths, {})
    assert not temp_root.exists()
    temp_root.mkdir()
    monkeypatch.setattr(installer.shutil, "copy2", fake_copy)
    monkeypatch.setattr(installer.subprocess, "run", fake_run)
    monkeypatch.setattr(installer.tempfile, "mkdtemp", lambda prefix="": str(temp_root))

    def failing_run(*args, **kwargs):
        raise OSError("cannot start")

    monkeypatch.setattr(installer.subprocess, "run", failing_run)
    with pytest.raises(InstallerError, match="could not run from its temporary folder"):
        installer._relocate_uninstaller(["--quiet"], paths, {})
    assert not temp_root.exists()

    def failing_popen(*args, **kwargs):
        raise OSError("cannot start")

    temp_root.mkdir()
    monkeypatch.setattr(installer.subprocess, "Popen", failing_popen)
    with pytest.raises(
        InstallerError, match="could not start from its temporary folder"
    ):
        installer._relocate_uninstaller([], paths, {})
    assert not temp_root.exists()


def test_quiet_cleanup_defers_only_the_running_uninstaller(tmp_path, monkeypatch):
    monkeypatch.setattr(installer, "_is_windows", lambda: True)
    root = tmp_path / ".ForgeAI-uninstall-test"
    root.mkdir()
    running = root / installer.UNINSTALLER_NAME
    running.write_bytes(b"locked")
    other = root / installer.APP_EXE
    other.write_bytes(b"locked app")
    deferred = []
    monkeypatch.setattr(installer, "_defer_uninstaller_cleanup", deferred.append)
    env = {installer.RELOCATED_ENV: "1"}

    def locked_remove(path, *, onexc):
        onexc(os.unlink, running, PermissionError("running"))
        onexc(os.rmdir, root, OSError("not empty"))

    monkeypatch.setattr(installer.shutil, "rmtree", locked_remove)
    with pytest.raises(PermissionError, match="running"):
        installer._remove_staged_app(root, {})
    with pytest.raises(OSError, match="not empty"):
        installer._remove_staged_app(root, env)
    assert deferred == []
    other.unlink()
    installer._remove_staged_app(root, env)
    assert deferred == [root]


def test_schedule_temp_cleanup(tmp_path, monkeypatch):
    monkeypatch.setattr(installer, "_is_windows", lambda: True)
    monkeypatch.setattr(installer.tempfile, "gettempdir", lambda: str(tmp_path))
    env = {
        "FORGEAI_UNINSTALL_RELOCATED": "1",
        "FORGEAI_UNINSTALL_TEMP_DIR": str(tmp_path / "ForgeAI-Uninstall-abc"),
    }
    created = []

    class Recorder:
        def __init__(self, args, **kwargs):
            created.append((args, kwargs))

    monkeypatch.setattr(installer.subprocess, "Popen", Recorder)
    # Missing folder: nothing scheduled.
    installer._schedule_temp_cleanup(env)
    assert created == []
    root = tmp_path / "ForgeAI-Uninstall-abc"
    root.mkdir()
    installer._schedule_temp_cleanup(env)
    assert created == []
    monkeypatch.setattr(sys, "executable", str(root / installer.UNINSTALLER_NAME))
    installer._schedule_temp_cleanup(env)
    assert len(created) == 1
    args, kwargs = created[0]
    assert Path(args[0]).name == "powershell.exe"
    assert args[1:4] == ["-NoProfile", "-NonInteractive", "-Command"]
    assert "[IO.Directory]::Delete($dir)" in args[4]
    assert str(root) not in args[4]
    assert kwargs["creationflags"] >= 0
    assert kwargs["env"]["FORGEAI_CLEAN_DIR"] == str(root)
    created.clear()
    # Unsafe or non-relocated locations are ignored.
    for bad in (
        {"FORGEAI_UNINSTALL_RELOCATED": "0", "FORGEAI_UNINSTALL_TEMP_DIR": str(root)},
        {
            "FORGEAI_UNINSTALL_RELOCATED": "1",
            "FORGEAI_UNINSTALL_TEMP_DIR": str(tmp_path),
        },
        {
            "FORGEAI_UNINSTALL_RELOCATED": "1",
            "FORGEAI_UNINSTALL_TEMP_DIR": str(tmp_path / "Other"),
        },
        {"FORGEAI_UNINSTALL_RELOCATED": "1"},
    ):
        installer._schedule_temp_cleanup(bad)
    assert created == []
    root2 = tmp_path / "ForgeAI-Uninstall-fail"
    root2.mkdir()

    def broken(*args, **kwargs):
        raise OSError("cmd missing")

    monkeypatch.setattr(installer.subprocess, "Popen", broken)
    installer._schedule_temp_cleanup(
        {
            "FORGEAI_UNINSTALL_RELOCATED": "1",
            "FORGEAI_UNINSTALL_TEMP_DIR": str(root2),
        }
    )


def test_windows_backend_registry_and_path_with_fake_winreg(tmp_path):
    class FakeKey:
        def __init__(self, module, path):
            self.module = module
            self.path = path

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class FakeWinreg:
        HKEY_CURRENT_USER = "HKCU"
        KEY_WRITE = 1
        KEY_SET_VALUE = 2

        def __init__(self):
            self.keys: dict[str, dict[str, tuple[object, int]]] = {}
            self.deleted: list[str] = []
            self.fail: Exception | None = None

        def OpenKey(self, root, path, *args):
            if self.fail:
                raise self.fail
            if path not in self.keys:
                raise FileNotFoundError(path)
            return FakeKey(self, path)

        def CreateKeyEx(self, root, path, reserved, access):
            if self.fail:
                raise self.fail
            self.keys.setdefault(path, {})
            return FakeKey(self, path)

        def EnumValue(self, handle, index):
            values = list(self.keys[handle.path].items())
            if index >= len(values):
                raise OSError("no more data")
            name, (data, kind) = values[index]
            return name, data, kind

        def QueryValueEx(self, handle, name):
            if name not in self.keys[handle.path]:
                raise FileNotFoundError(name)
            return self.keys[handle.path][name]

        def SetValueEx(self, handle, name, reserved, kind, data):
            self.keys[handle.path][name] = (data, kind)

        def DeleteKey(self, root, path):
            if self.fail:
                raise self.fail
            if path not in self.keys:
                raise FileNotFoundError(path)
            del self.keys[path]
            self.deleted.append(path)

        def DeleteValue(self, handle, name):
            if self.fail:
                raise self.fail
            if name not in self.keys[handle.path]:
                raise FileNotFoundError(name)
            del self.keys[handle.path][name]

    fake = FakeWinreg()
    backend = installer.WindowsBackend()
    backend._winreg = lambda: fake
    key = r"Software\ForgeAI\Test"
    assert backend.read_registry(key) is None
    backend.write_registry(key, {"DisplayName": ("ForgeAI", installer.REG_SZ)})
    assert backend.read_registry(key) == {"DisplayName": ("ForgeAI", installer.REG_SZ)}
    backend.delete_registry(key)
    backend.delete_registry(key)
    assert key not in fake.keys
    env_key = "Environment"
    assert backend.read_path(env_key) == (None, None)
    backend.write_path(env_key, r"C:\Tools", None)
    assert backend.read_path(env_key) == (r"C:\Tools", installer.REG_EXPAND_SZ)
    backend.write_path(env_key, r"C:\Tools", installer.REG_SZ)
    assert backend.read_path(env_key) == (r"C:\Tools", installer.REG_SZ)
    backend.delete_path(env_key)
    backend.delete_path(env_key)
    assert backend.read_path(env_key) == (None, None)
    fake.fail = OSError("denied")
    with pytest.raises(InstallerError, match="read the per-user ForgeAI registration"):
        backend.read_registry(key)
    with pytest.raises(InstallerError, match="register ForgeAI"):
        backend.write_registry(key, {})
    with pytest.raises(InstallerError, match="remove the ForgeAI registration"):
        backend.delete_registry(key)
    with pytest.raises(InstallerError, match="read the per-user PATH"):
        backend.read_path(env_key)
    with pytest.raises(InstallerError, match="update the per-user PATH"):
        backend.write_path(env_key, "x", None)
    with pytest.raises(InstallerError, match="update the per-user PATH"):
        backend.delete_path(env_key)


def test_windows_backend_shortcut_launch_and_platform_helpers(tmp_path, monkeypatch):
    backend = installer.WindowsBackend()
    monkeypatch.setattr(installer, "_is_windows", lambda: False)
    backend.broadcast_environment_change()
    with pytest.raises(InstallerError, match="Windows-only"):
        backend.create_shortcut(
            tmp_path / "a.lnk",
            tmp_path / "app.exe",
            tmp_path,
            "desc",
            tmp_path / "app.exe",
        )
    assert (tmp_path / "a.lnk").parent.is_dir()
    shortcut_dir = tmp_path / "menu"
    shortcut_dir.mkdir()
    link = shortcut_dir / "ForgeAI.lnk"
    link.mkdir()
    with pytest.raises(InstallerError, match="occupied by another item"):
        backend.remove_shortcut(link)
    link.rmdir()
    backend.remove_shortcut(link)
    assert not link.exists()
    # Missing shortcut removal is a no-op.
    backend.remove_shortcut(link)
    usage = shutil.disk_usage(tmp_path)
    assert backend.disk_free(tmp_path) > 0
    assert isinstance(backend.disk_free(tmp_path), int)
    assert usage.total > 0

    launched = []

    def fake_popen(args, **kwargs):
        launched.append((args, kwargs))

    monkeypatch.setattr(installer.subprocess, "Popen", fake_popen)
    backend.launch(tmp_path / "app.exe", tmp_path, {"PATH": "x"})
    assert launched and launched[0][0] == [str(tmp_path / "app.exe")]
    assert launched[0][1]["cwd"] == str(tmp_path)
    assert "stdin" not in launched[0][1]
    assert launched[0][1]["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"

    def failing_popen(*args, **kwargs):
        raise OSError("cannot launch")

    monkeypatch.setattr(installer.subprocess, "Popen", failing_popen)
    with pytest.raises(InstallerError, match="could not be launched"):
        backend.launch(tmp_path / "app.exe", tmp_path, {})

    def failing_disk(path):
        raise OSError("unavailable")

    monkeypatch.setattr(installer.shutil, "disk_usage", failing_disk)
    with pytest.raises(InstallerError, match="Could not check free disk space"):
        backend.disk_free(tmp_path)


def test_windows_64_platform_checks(monkeypatch):
    monkeypatch.setattr(installer, "_is_windows", lambda: False)
    assert "Windows x64 only" in installer._windows_64_error()
    monkeypatch.setattr(installer, "_is_windows", lambda: True)
    monkeypatch.setattr(installer.platform, "machine", lambda: "ARM64")
    assert "requires 64-bit Windows x64" in installer._windows_64_error()
    monkeypatch.setattr(installer.platform, "machine", lambda: "AMD64")
    assert installer._windows_64_error() is None


def test_main_version_unknown_and_silent_flows(setup, monkeypatch, capsys):
    monkeypatch.setenv("USERPROFILE", setup.env["USERPROFILE"])
    monkeypatch.setenv("HOME", setup.env["HOME"])
    monkeypatch.setenv("LOCALAPPDATA", setup.env["LOCALAPPDATA"])
    monkeypatch.setenv("APPDATA", setup.env["APPDATA"])
    monkeypatch.setenv("SystemRoot", setup.env["SystemRoot"])
    monkeypatch.setenv("ProgramFiles", setup.env["ProgramFiles"])
    monkeypatch.setenv("ProgramFiles(x86)", setup.env["ProgramFiles(x86)"])
    monkeypatch.setenv("ProgramData", setup.env["ProgramData"])
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(sys, "argv", ["ForgeAI-Setup.exe"])
    fake = setup.backend
    assert installer.main(["--version"], backend=fake) == 0
    assert capsys.readouterr().out.strip() == __version__
    assert installer.main(["--bogus"], backend=fake) == 2
    assert "Unknown option" in capsys.readouterr().err
    status = installer.main(
        [
            "--silent",
            "--payload",
            str(setup.payload),
            "--no-launch",
            "--no-shortcut",
            "--no-path",
        ],
        backend=fake,
    )
    assert status == 0
    out = capsys.readouterr()
    assert f"Installed ForgeAI {__version__} at {setup.paths.install_dir}" in out.out
    assert "[Checking]" in out.out and "[Ready]" in out.out
    assert setup.paths.install_dir.is_dir()
    assert setup.paths.shortcut_path.exists() is False
    assert fake.path_value is None
    assert fake.launched == []
    status = installer.main(
        ["--uninstall", "--quiet", "--install-dir", str(setup.paths.install_dir)],
        backend=fake,
    )
    assert status == 0
    out = capsys.readouterr()
    assert f"Uninstalled ForgeAI {__version__}; user data preserved" in out.out
    assert setup.paths.data_dir.exists()
    assert not setup.paths.install_dir.exists()
    assert setup.paths.uninstall_key not in fake.registry


def test_main_silent_uninstall_flags_and_delete_consent(setup, monkeypatch, capsys):
    monkeypatch.setenv("USERPROFILE", setup.env["USERPROFILE"])
    monkeypatch.setenv("HOME", setup.env["HOME"])
    monkeypatch.setenv("LOCALAPPDATA", setup.env["LOCALAPPDATA"])
    monkeypatch.setenv("APPDATA", setup.env["APPDATA"])
    monkeypatch.setenv("SystemRoot", setup.env["SystemRoot"])
    monkeypatch.setenv("ProgramFiles", setup.env["ProgramFiles"])
    monkeypatch.setenv("ProgramFiles(x86)", setup.env["ProgramFiles(x86)"])
    monkeypatch.setenv("ProgramData", setup.env["ProgramData"])
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(sys, "argv", ["ForgeAI-Uninstall.exe"])
    fake = setup.backend
    status = installer.main(
        [
            "--quiet",
            "--install-dir",
            str(setup.paths.install_dir),
        ],
        backend=fake,
    )
    assert status == 1
    assert "not installed" in capsys.readouterr().err
    monkeypatch.setattr(sys, "argv", ["ForgeAI-Setup.exe"])
    assert (
        installer.main(
            [
                "--silent",
                "--install-dir",
                str(setup.paths.install_dir),
                "--payload",
                str(setup.payload),
                "--no-launch",
                "--no-shortcut",
                "--no-path",
            ],
            backend=fake,
        )
        == 0
    )
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["ForgeAI-Uninstall.exe"])
    marker = setup.paths.data_dir / "setup.json"
    marker.write_text("keep", encoding="utf8")
    status = installer.main(
        [
            "--quiet",
            "--install-dir",
            str(setup.paths.install_dir),
            "--delete-user-data",
        ],
        backend=fake,
    )
    assert status == 1
    assert "--yes-delete-user-data" in capsys.readouterr().err
    assert setup.paths.install_dir.is_dir()
    assert marker.exists()
    status = installer.main(
        [
            "--quiet",
            "--install-dir",
            str(setup.paths.install_dir),
            "--delete-user-data",
            "--yes-delete-user-data",
        ],
        backend=fake,
    )
    assert status == 0
    out = capsys.readouterr().out
    assert "user data removed" in out
    assert not setup.paths.install_dir.exists()
    assert not setup.paths.data_dir.exists()


def test_main_silent_conflict_and_warning_output(setup, monkeypatch, capsys):
    monkeypatch.setenv("USERPROFILE", setup.env["USERPROFILE"])
    monkeypatch.setenv("HOME", setup.env["HOME"])
    monkeypatch.setenv("LOCALAPPDATA", setup.env["LOCALAPPDATA"])
    monkeypatch.setenv("APPDATA", setup.env["APPDATA"])
    monkeypatch.setenv("SystemRoot", setup.env["SystemRoot"])
    monkeypatch.setenv("ProgramFiles", setup.env["ProgramFiles"])
    monkeypatch.setenv("ProgramFiles(x86)", setup.env["ProgramFiles(x86)"])
    monkeypatch.setenv("ProgramData", setup.env["ProgramData"])
    conflict_dir = setup.tmp_path / "old-bin"
    conflict_dir.mkdir()
    (conflict_dir / "forgeai.exe").write_bytes(b"old")
    monkeypatch.setenv("PATH", str(conflict_dir))
    monkeypatch.setattr(sys, "argv", ["ForgeAI-Setup.exe"])
    setup.backend.fail["launch"] = OSError("no launch")
    base = [
        "--silent",
        "--payload",
        str(setup.payload),
        "--no-shortcut",
    ]
    status = installer.main(base, backend=setup.backend)
    assert status == 1
    assert "Another forgeai command was found on PATH" in capsys.readouterr().err
    status = installer.main(
        [*base, "--accept-existing-launcher"], backend=setup.backend
    )
    assert status == 0
    captured = capsys.readouterr()
    assert "Installed ForgeAI" in captured.out
    assert (
        "Warning: ForgeAI was installed, but it could not be launched" in captured.err
    )
    assert setup.paths.install_dir.is_dir()
    assert setup.backend.launched == []


def test_main_platform_and_default_payload_errors(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(sys, "argv", ["ForgeAI-Setup.exe"])
    monkeypatch.setattr(
        installer,
        "_windows_64_error",
        lambda: "This installer requires 64-bit Windows x64.",
    )
    assert installer.main(["--silent", "--install-dir", str(tmp_path / "x")]) == 1
    assert "64-bit Windows x64" in capsys.readouterr().err
    monkeypatch.setattr(installer, "_windows_64_error", lambda: None)
    fake = FakeBackend()
    env = make_env(tmp_path)
    for key in (
        "USERPROFILE",
        "HOME",
        "LOCALAPPDATA",
        "APPDATA",
        "SystemRoot",
        "ProgramFiles",
        "ProgramFiles(x86)",
        "ProgramData",
    ):
        monkeypatch.setenv(key, env[key])
    monkeypatch.setenv("PATH", "")
    missing = tmp_path / "no-payload.zip"
    status = installer.main(
        [
            "--silent",
            "--install-dir",
            str(tmp_path / "custom-install"),
            "--payload",
            str(missing),
        ],
        backend=fake,
    )
    assert status == 1
    assert "missing or unsafe" in capsys.readouterr().err
    status = installer.main(
        [
            "--silent",
            "--install-dir",
            str(tmp_path / "custom-install"),
            "--bogus",
        ],
        backend=fake,
    )
    assert status == 2
    capsys.readouterr()
    assert installer._is_uninstaller_invocation("ForgeAI-Uninstall.exe")
    assert installer._is_uninstaller_invocation("uninstall-helper")
    assert not installer._is_uninstaller_invocation("ForgeAI-Setup.exe")


def test_default_payload_path_uses_resource_root(monkeypatch, tmp_path):
    assert installer.default_payload_path() == (
        Path(installer.__file__).resolve().parents[2]
        / "payload"
        / "forgeai-payload.zip"
    )
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert installer.default_payload_path() == (
        tmp_path / "payload" / "forgeai-payload.zip"
    )


def test_helpers_nearest_existing_and_norm_compare(tmp_path):
    nested = tmp_path / "a" / "b" / "c"
    nested.mkdir(parents=True)
    assert installer._nearest_existing(nested / "x" / "y") == nested
    root = Path(nested.anchor)
    assert installer._nearest_existing(root / "nonexistent-forgeai-test") == root
    assert installer._norm_compare("relative") == ""
    assert installer._norm_compare(tmp_path) == norm(tmp_path)
    linked = tmp_path / "link"
    try:
        os.symlink(tmp_path / "missing-target", linked)
    except (OSError, NotImplementedError):
        return
    assert installer._norm_compare(linked) == norm(tmp_path / "missing-target")


def test_path_entries_skip_missing_and_relative(setup, tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    file_entry = tmp_path / "file"
    file_entry.write_text("x", encoding="utf8")
    env = dict(setup.env, PATH=f"{real}{os.pathsep}relative{os.pathsep}{file_entry}")
    found = installer._path_entries(None, env)
    assert found == [real.resolve()]
    quoted = installer._path_entries(f'"{real}";"{real}"', env)
    assert quoted == [real.resolve()]
