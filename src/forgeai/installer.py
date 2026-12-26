"""Per-user Windows installer/uninstaller core for ForgeAI.

The module uses only the Python standard library. Operating-system integration
(registry, user PATH, Start Menu shortcut, detached launch) sits behind
``Backend`` so installation, upgrade, repair, conflict and uninstall logic can
be tested offline without touching the real registry or PATH.

ForgeAI data, projects, sessions and Ollama models live outside the install
folder. By default uninstall removes only managed app files, PATH entries,
shortcuts and registration. Deleting ForgeAI user data requires an explicit
separate consent callback and never touches projects or Ollama models.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from forgeai import __version__ as VERSION

APP_NAME = "ForgeAI"
PUBLISHER = "Vijayaragavan"
MANIFEST_NAME = ".forgeai-install.json"
APP_EXE = "forgeai.exe"
UNINSTALLER_NAME = "ForgeAI-Uninstall.exe"
SHORTCUT_NAME = "ForgeAI.lnk"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\ForgeAI"
ENVIRONMENT_KEY = "Environment"
PROJECT_URL = "https://github.com/vijayaragavan-dev/ForgeAI"
RELEASES_URL = PROJECT_URL + "/releases"
OFFICIAL_UNSIGNED = True

REG_SZ = 1
REG_EXPAND_SZ = 2
REG_DWORD = 4

WORKING_SPACE_BYTES = 32 * 1024 * 1024
MAX_PAYLOAD_BYTES = 2 * 1024**3
MAX_PAYLOAD_FILES = 50_000
CHUNK = 256 * 1024
PROGRESS_EVERY = 512 * 1024
PERCENT_VAR = re.compile(r"%([^%]+)%")
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class InstallerError(Exception):
    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


class InstallerCancelled(InstallerError):
    def __init__(self, message: str = "Cancelled; no changes were made."):
        super().__init__(message, 130)


Progress = Callable[[str, str, int | None, int | None], None]
Approve = Callable[[str], bool]


def _env_dict(source: Mapping[str, str] | None = None) -> dict[str, str]:
    env = os.environ if source is None else source
    if _is_windows():
        return {str(key).upper(): str(value) for key, value in env.items()}
    return {str(key): str(value) for key, value in env.items()}


@dataclass(frozen=True)
class InstallerPaths:
    install_dir: Path
    data_dir: Path
    home: Path
    start_menu_root: Path
    uninstall_key: str = UNINSTALL_KEY
    environment_key: str = ENVIRONMENT_KEY

    @property
    def shortcut_path(self) -> Path:
        return self.start_menu_root / SHORTCUT_NAME


@dataclass(frozen=True)
class InstallOptions:
    create_shortcut: bool = True
    launch: bool = True
    register_path: bool = True
    accept_conflicts: bool = False


@dataclass(frozen=True)
class UninstallOptions:
    delete_user_data: bool = False


@dataclass(frozen=True)
class PayloadInfo:
    path: Path
    sha256: str
    files: tuple[tuple[str, int], ...]
    uncompressed_bytes: int


@dataclass(frozen=True)
class InstallPlan:
    paths: InstallerPaths
    payload: PayloadInfo
    options: InstallOptions
    action: str
    existing_version: str
    conflicts: tuple[str, ...]
    existing_data: bool
    required_bytes: int
    free_bytes: int


@dataclass(frozen=True)
class InstallResult:
    action: str
    version: str
    install_dir: Path
    executable: Path
    uninstaller: Path
    files_count: int
    installed_bytes: int
    path_registered: bool
    shortcut_registered: str
    existing_data_preserved: bool
    conflicts: tuple[str, ...]
    warnings: tuple[str, ...] = ()
    launch_error: str = ""


@dataclass(frozen=True)
class UninstallResult:
    version: str
    install_dir: Path
    app_removed: bool
    data_removed: bool
    data_preserved: bool
    warnings: tuple[str, ...] = ()


def _is_windows() -> bool:
    return os.name == "nt"


def format_bytes(value: int) -> str:
    amount = float(max(0, int(value)))
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if amount < 1024 or unit == "TiB":
            if unit == "B":
                return f"{int(amount)} B"
            return f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{int(value)} B"


def _linked(path: Path) -> bool:
    try:
        return (
            path.is_symlink()
            or path.is_junction()
            or bool(getattr(path.lstat(), "st_file_attributes", 0) & 0x400)
        )
    except OSError:
        return False


def _clean_path_text(value: object) -> str:
    text = str(value).strip()
    if not text or any(ord(char) < 32 for char in text):
        raise InstallerError("Enter an installation folder path.")
    if text.startswith(("\\\\", "//", "\\\\?\\")):
        raise InstallerError(
            "Choose a local installation folder on a local drive, not a "
            "network or device path."
        )
    return text


def _absolute_path(raw: object, *, base: Path | None = None) -> Path:
    text = _clean_path_text(raw)
    expanded = Path(os.path.expandvars(os.path.expanduser(text)))
    if not expanded.is_absolute():
        if base is None:
            raise InstallerError("Choose an absolute installation folder path.")
        expanded = base / expanded
    try:
        # Normalize lexically without following a final symlink or junction so
        # validation can reject linked installation targets.
        return Path(os.path.abspath(str(expanded)))
    except (OSError, ValueError):
        raise InstallerError(
            "Check the installation folder path and permissions."
        ) from None


def paths_from_env(
    env: Mapping[str, str] | None = None,
    *,
    install_dir: str | Path | None = None,
    start_menu_root: Path | None = None,
) -> InstallerPaths:
    env = _env_dict(env)
    home_text = env.get("USERPROFILE") or env.get("HOME") or str(Path.home())
    home = Path(home_text).expanduser().resolve(strict=False)
    local = env.get("LOCALAPPDATA")
    if not local:
        if _is_windows():
            local = str(home / "AppData" / "Local")
        else:
            local = env.get("XDG_DATA_HOME") or str(home / ".local" / "share")
    appdata = env.get("APPDATA")
    if not appdata:
        appdata = str(home / "AppData" / "Roaming")
    local_root = _absolute_path(local)
    data_dir = local_root / APP_NAME
    target = (
        _absolute_path(install_dir, base=Path.cwd())
        if install_dir is not None
        else local_root / "Programs" / APP_NAME
    )
    if start_menu_root is None:
        start_menu_root = (
            Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        ).resolve(strict=False)
    return InstallerPaths(
        install_dir=target,
        data_dir=data_dir,
        home=home,
        start_menu_root=start_menu_root.resolve(strict=False),
    )


def _protected_dirs(paths: InstallerPaths, env: Mapping[str, str]) -> list[Path]:
    names = ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")
    folded = {key.casefold(): value for key, value in env.items()}
    result = []
    for name in names:
        value = env.get(name) or folded.get(name.casefold())
        if value:
            try:
                result.append(Path(value).resolve(strict=False))
            except OSError:
                pass
    if not _is_windows():
        result.extend(
            Path(item).resolve(strict=False)
            for item in ("/usr", "/etc", "/bin", "/sbin", "/opt", "/var")
            if Path(item).exists()
        )
    return result


def validate_install_dir(
    raw: str | Path,
    paths: InstallerPaths,
    env: Mapping[str, str] | None = None,
) -> Path:
    """Return a normalized target or raise a clear safety error."""
    env = _env_dict(env)
    target = _absolute_path(raw)
    if (
        ";" in str(target)
        or "%" in str(target)
        or any(_linked(p) for p in target.parents if os.path.lexists(p))
    ):
        raise InstallerError(
            "Choose an ordinary local folder without links, % or semicolons."
        )
    home = paths.home.expanduser().resolve(strict=False)
    if target.parent == target:
        raise InstallerError(
            "A drive or filesystem root cannot be the installation folder."
        )
    if target == home or target in home.parents:
        raise InstallerError(
            "The user home directory or its parent cannot be the installation "
            "folder. Keep the default per-user Programs folder or choose a "
            "subfolder."
        )
    for protected in _protected_dirs(paths, env):
        if target == protected or target.is_relative_to(protected):
            raise InstallerError(
                "A protected Windows system directory cannot be the "
                "installation folder. Keep the default per-user location."
            )
    data_dir = paths.data_dir.expanduser().resolve(strict=False)
    if (
        target == data_dir
        or target.is_relative_to(data_dir)
        or data_dir.is_relative_to(target)
    ):
        raise InstallerError(
            "Keep the application installation folder separate from ForgeAI "
            "private state. Choose a different location."
        )
    if os.path.lexists(target):
        if _linked(target):
            raise InstallerError(
                "The installation folder is a link or reparse point. Choose an "
                "ordinary local folder."
            )
        if not target.is_dir():
            raise InstallerError(
                "The installation path already exists and is not a folder. "
                "Choose another location."
            )
    return target


def inspect_payload(payload_zip: str | Path) -> PayloadInfo:
    path = Path(payload_zip)
    if not path.is_file() or _linked(path):
        raise InstallerError("The installer payload is missing or unsafe.")
    try:
        if path.stat().st_size > MAX_PAYLOAD_BYTES:
            raise InstallerError("The installer payload is larger than expected.")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        total = 0
        files: list[tuple[str, int]] = []
        seen: set[str] = set()
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_PAYLOAD_FILES:
                raise InstallerError("The installer payload has too many files.")
            for info in infos:
                name = info.filename
                if info.is_dir():
                    continue
                if "\\" in name or name.startswith("/"):
                    raise InstallerError(
                        "The installer payload contains an unsafe path."
                    )
                pure = PurePosixPath(name)
                if (
                    not pure.parts
                    or any(
                        part in ("", ".", "..") or ":" in part for part in pure.parts
                    )
                    or any(ord(char) < 32 for char in name)
                ):
                    raise InstallerError(
                        "The installer payload contains an unsafe path."
                    )
                mode = (info.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    raise InstallerError("The installer payload contains a link.")
                if name in seen:
                    raise InstallerError(
                        "The installer payload contains duplicate files."
                    )
                seen.add(name)
                total += int(info.file_size)
                if total > MAX_PAYLOAD_BYTES:
                    raise InstallerError(
                        "The installer payload is larger than expected."
                    )
                files.append((name, int(info.file_size)))
    except InstallerError:
        raise
    except (OSError, zipfile.BadZipFile, RuntimeError):
        raise InstallerError(
            "The installer payload is unreadable or corrupt."
        ) from None
    names = {name for name, _ in files}
    if APP_EXE not in names or UNINSTALLER_NAME not in names:
        raise InstallerError(
            "The installer payload is incomplete; rebuild the installer."
        )
    return PayloadInfo(path, digest.hexdigest(), tuple(files), total)


class Backend:
    """OS integration surface. Tests substitute a deterministic fake."""

    def read_registry(self, key: str) -> dict[str, tuple[object, int]] | None:
        raise NotImplementedError

    def write_registry(self, key: str, values: dict[str, tuple[object, int]]) -> None:
        raise NotImplementedError

    def delete_registry(self, key: str) -> None:
        raise NotImplementedError

    def read_path(self, key: str) -> tuple[str | None, int | None]:
        raise NotImplementedError

    def write_path(self, key: str, value: str, kind: int | None) -> None:
        raise NotImplementedError

    def delete_path(self, key: str) -> None:
        raise NotImplementedError

    def broadcast_environment_change(self) -> None:
        raise NotImplementedError

    def create_shortcut(
        self,
        path: Path,
        target: Path,
        working_dir: Path,
        description: str,
        icon: Path,
    ) -> None:
        raise NotImplementedError

    def remove_shortcut(self, path: Path) -> None:
        raise NotImplementedError

    def disk_free(self, path: Path) -> int:
        raise NotImplementedError

    def launch(
        self, executable: Path, working_dir: Path, env: Mapping[str, str]
    ) -> None:
        raise NotImplementedError


class WindowsBackend(Backend):
    """Real per-user Windows integration using only the standard library."""

    def _winreg(self):
        import winreg

        return winreg

    def read_registry(self, key: str) -> dict[str, tuple[object, int]] | None:
        winreg = self._winreg()
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                values: dict[str, tuple[object, int]] = {}
                index = 0
                while True:
                    try:
                        name, data, kind = winreg.EnumValue(handle, index)
                    except OSError:
                        break
                    values[str(name)] = (data, int(kind))
                    index += 1
                return values
        except FileNotFoundError:
            return None
        except OSError:
            raise InstallerError(
                "Could not read the per-user ForgeAI registration; check "
                "account permissions and try again."
            ) from None

    def write_registry(self, key: str, values: dict[str, tuple[object, int]]) -> None:
        winreg = self._winreg()
        try:
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_WRITE
            ) as handle:
                for name, (data, kind) in values.items():
                    winreg.SetValueEx(handle, name, 0, int(kind), data)
        except OSError:
            raise InstallerError(
                "Could not register ForgeAI for the current user; check "
                "account permissions and try again."
            ) from None

    def delete_registry(self, key: str) -> None:
        winreg = self._winreg()
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
        except FileNotFoundError:
            return
        except OSError:
            raise InstallerError(
                "Could not remove the ForgeAI registration; check account "
                "permissions and try again."
            ) from None

    def read_path(self, key: str) -> tuple[str | None, int | None]:
        winreg = self._winreg()
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                value, kind = winreg.QueryValueEx(handle, "Path")
                return str(value), int(kind)
        except FileNotFoundError:
            return None, None
        except OSError:
            raise InstallerError(
                "Could not read the per-user PATH; check account permissions "
                "and try again."
            ) from None

    def write_path(self, key: str, value: str, kind: int | None) -> None:
        winreg = self._winreg()
        try:
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE
            ) as handle:
                chosen = kind if kind in (REG_SZ, REG_EXPAND_SZ) else REG_EXPAND_SZ
                winreg.SetValueEx(handle, "Path", 0, chosen, value)
        except OSError:
            raise InstallerError(
                "Could not update the per-user PATH; check account "
                "permissions and try again."
            ) from None

    def delete_path(self, key: str) -> None:
        winreg = self._winreg()
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE
            ) as handle:
                winreg.DeleteValue(handle, "Path")
        except FileNotFoundError:
            return
        except OSError:
            raise InstallerError(
                "Could not update the per-user PATH; check account "
                "permissions and try again."
            ) from None

    def broadcast_environment_change(self) -> None:
        if not _is_windows():
            return
        try:
            import ctypes

            result = ctypes.c_ulong()
            ctypes.windll.user32.SendMessageTimeoutW(
                0xFFFF,
                0x001A,
                0,
                "Environment",
                0x0002,
                5000,
                ctypes.byref(result),
            )
        except (AttributeError, OSError, ValueError):
            pass

    def create_shortcut(
        self,
        path: Path,
        target: Path,
        working_dir: Path,
        description: str,
        icon: Path,
    ) -> None:
        if not _is_windows():
            raise InstallerError("Start Menu shortcuts are Windows-only.")
        path.parent.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env.update(
            {
                "FORGEAI_SHORTCUT_PATH": str(path),
                "FORGEAI_SHORTCUT_TARGET": str(target),
                "FORGEAI_SHORTCUT_WORKDIR": str(working_dir),
                "FORGEAI_SHORTCUT_DESCRIPTION": description,
                "FORGEAI_SHORTCUT_ICON": f"{icon},0",
            }
        )
        script = (
            "$w=New-Object -ComObject WScript.Shell;"
            "$s=$w.CreateShortcut($env:FORGEAI_SHORTCUT_PATH);"
            "$s.TargetPath=$env:FORGEAI_SHORTCUT_TARGET;"
            "$s.WorkingDirectory=$env:FORGEAI_SHORTCUT_WORKDIR;"
            "$s.Description=$env:FORGEAI_SHORTCUT_DESCRIPTION;"
            "$s.IconLocation=$env:FORGEAI_SHORTCUT_ICON;"
            "$s.Save()"
        )
        powershell = str(
            Path(os.environ.get("SystemRoot", r"C:\Windows"))
            / "System32"
            / "WindowsPowerShell"
            / "v1.0"
            / "powershell.exe"
        )
        try:
            completed = subprocess.run(
                [
                    powershell,
                    "-NoLogo",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    script,
                ],
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise InstallerError(
                "The Start Menu shortcut could not be created. Clear the "
                "shortcut option or check account permissions."
            ) from None
        if completed.returncode != 0 or not path.is_file():
            raise InstallerError(
                "The Start Menu shortcut could not be created. Clear the "
                "shortcut option or check account permissions."
            )

    def remove_shortcut(self, path: Path) -> None:
        if not os.path.lexists(path):
            return
        if path.is_dir() or _linked(path):
            raise InstallerError(
                "The Start Menu shortcut path is occupied by another item; "
                "nothing was changed."
            )
        try:
            path.unlink()
        except OSError:
            raise InstallerError(
                "Could not remove the Start Menu shortcut; check permissions "
                "and try again."
            ) from None

    def disk_free(self, path: Path) -> int:
        try:
            return int(shutil.disk_usage(path).free)
        except OSError:
            raise InstallerError(
                "Could not check free disk space for the installation folder."
            ) from None

    def launch(
        self, executable: Path, working_dir: Path, env: Mapping[str, str]
    ) -> None:
        try:
            subprocess.Popen(
                [str(executable)],
                cwd=str(working_dir),
                env={**env, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        except OSError:
            raise InstallerError(
                "ForgeAI could not be launched automatically."
            ) from None


def _norm_compare(path: str | Path) -> str:
    try:
        value = Path(str(path)).expanduser()
        if not value.is_absolute():
            return ""
        value = value.resolve(strict=False)
    except OSError:
        return ""
    return os.path.normcase(os.path.normpath(str(value)))


def _manifest_path(target: Path) -> Path:
    return target / MANIFEST_NAME


def _read_manifest(target: Path) -> dict | None:
    path = _manifest_path(target)
    if not os.path.lexists(path):
        return None
    try:
        if _linked(path) or not path.is_file() or path.stat().st_size > 1024 * 1024:
            raise ValueError
        payload = json.loads(path.read_text("utf8"))
    except (OSError, ValueError, UnicodeError):
        raise InstallerError(
            "The existing ForgeAI installation record is invalid; nothing was "
            "overwritten. Choose another folder or repair the installation manually."
        ) from None
    if (
        not isinstance(payload, dict)
        or payload.get("schema_version") != 1
        or payload.get("app") != APP_NAME
        or not isinstance(payload.get("version"), str)
        or not SEMVER.fullmatch(payload["version"])
        or not isinstance(payload.get("install_dir"), str)
        or _norm_compare(payload["install_dir"]) != _norm_compare(target)
        or not isinstance(payload.get("files"), list)
    ):
        raise InstallerError(
            "The existing ForgeAI installation record is invalid; nothing was "
            "overwritten. Choose another folder or repair the installation manually."
        )
    _check_owned_tree(target, payload)
    return payload


def _check_owned_tree(target: Path, manifest: dict) -> None:
    """Refuse to swap or remove a tree that also holds unrelated files."""
    try:
        names = {entry["path"] for entry in manifest["files"]}
        if not {APP_EXE, UNINSTALLER_NAME}.issubset(names) or any(
            not isinstance(name, str)
            or not name
            or "\\" in name
            or PurePosixPath(name).is_absolute()
            or ".." in PurePosixPath(name).parts
            for name in names
        ):
            raise ValueError
        parents = {
            str(parent) for name in names for parent in PurePosixPath(name).parents
        }
        todo = [target]
        while todo:
            for path in todo.pop().iterdir():
                rel = path.relative_to(target).as_posix()
                if not _linked(path):
                    if path.is_dir() and rel in parents:
                        todo.append(path)
                        continue
                    if path.is_file() and (rel == MANIFEST_NAME or rel in names):
                        continue
                raise InstallerError(
                    "The installation folder contains unrecognized files or links. "
                    "Move your own files elsewhere before repair or removal."
                )
    except (TypeError, KeyError, ValueError, OSError):
        raise InstallerError(
            "The installation record is invalid or inaccessible."
        ) from None


def _shortcut_digest(path: Path) -> str:
    if _linked(path) or not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise InstallerError(
            "The Start Menu shortcut path is occupied by another item."
        )
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _semver(value: str) -> tuple[int, int, int]:
    match = SEMVER.fullmatch(value)
    if not match:
        raise InstallerError(
            "The installation version is invalid; nothing was changed."
        )
    return tuple(int(part) for part in match.groups())


def _expand_entry(entry: str, env: Mapping[str, str]) -> str:
    text = entry.strip().strip('"')
    lowered = {key.casefold(): value for key, value in env.items()}
    for _ in range(4):
        match = PERCENT_VAR.search(text)
        if not match:
            break
        value = lowered.get(match.group(1).casefold())
        if value is None:
            break
        text = text[: match.start()] + value + text[match.end() :]
    return text


def _entry_is_target(entry: str, target: Path, env: Mapping[str, str]) -> bool:
    expanded = _expand_entry(entry, env)
    if not expanded:
        return False
    expected = _norm_compare(target)
    if expected and _norm_compare(expanded) == expected:
        return True
    try:
        raw = os.path.normcase(os.path.normpath(expanded))
    except (OSError, ValueError):
        return False
    wanted = os.path.normcase(os.path.normpath(str(target)))
    return raw == wanted


def _build_user_path(previous: str | None, target: Path, env: Mapping[str, str]) -> str:
    entries = previous.split(";") if previous else []
    kept = [entry for entry in entries if not _entry_is_target(entry, target, env)]
    return ";".join([str(target), *kept])


def _remove_target_from_path(
    previous: str | None, target: Path, env: Mapping[str, str]
) -> tuple[str | None, bool]:
    if previous is None:
        return None, False
    entries = previous.split(";") if previous else []
    kept = [entry for entry in entries if not _entry_is_target(entry, target, env)]
    if len(kept) == len(entries):
        return previous, False
    if not any(item.strip() for item in kept):
        return None, True
    return ";".join(kept), True


def _path_entries(user_value: str | None, env: Mapping[str, str]) -> list[Path]:
    raw = []
    if user_value:
        raw.extend(user_value.split(";"))
    raw.extend(env.get("PATH", "").split(os.pathsep))
    result = []
    seen = set()
    for entry in raw:
        expanded = _expand_entry(entry, env)
        if not expanded:
            continue
        try:
            candidate = Path(expanded)
            if not candidate.is_absolute() or not candidate.is_dir():
                continue
            resolved = candidate.resolve(strict=False)
        except OSError:
            continue
        key = os.path.normcase(str(resolved))
        if key in seen:
            continue
        seen.add(key)
        result.append(resolved)
    return result


def _find_conflicts(
    target: Path,
    user_path: str | None,
    env: Mapping[str, str],
) -> tuple[str, ...]:
    conflicts: list[str] = []
    seen: set[str] = set()
    target_key = _norm_compare(target)
    names = ("forgeai.exe", "forgeai.cmd", "forgeai.bat", "forgeai.com", "forgeai")
    for directory in _path_entries(user_path, env):
        if os.path.normcase(str(directory)) == target_key:
            continue
        for name in names:
            candidate = directory / name
            try:
                if not candidate.is_file():
                    continue
                key = os.path.normcase(str(candidate.resolve(strict=False)))
            except OSError:
                continue
            if key in seen:
                continue
            seen.add(key)
            conflicts.append(str(candidate.resolve(strict=False)))
    return tuple(sorted(conflicts))


def _registry_location(reg: dict[str, tuple[object, int]] | None) -> str:
    if not reg:
        return ""
    item = reg.get("InstallLocation")
    if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str):
        return item[0]
    return ""


def _nearest_existing(path: Path) -> Path:
    current = path
    while not current.exists():
        parent = current.parent
        if parent == current:
            return current
        current = parent
    return current


def prepare_install(
    paths: InstallerPaths,
    payload_zip: str | Path,
    backend: Backend,
    options: InstallOptions | None = None,
    *,
    env: Mapping[str, str] | None = None,
    payload_info: PayloadInfo | None = None,
) -> InstallPlan:
    options = options or InstallOptions()
    env = _env_dict(env)
    target = validate_install_dir(paths.install_dir, paths, env)
    resolved_paths = replace(paths, install_dir=target)
    if payload_info is not None and Path(payload_info.path).resolve(
        strict=False
    ) == Path(payload_zip).resolve(strict=False):
        payload = payload_info
    else:
        payload = inspect_payload(payload_zip)
    existing_version = ""
    action = "install"
    if os.path.lexists(target):
        manifest = _read_manifest(target)
        if manifest is None:
            try:
                nonempty = next(target.iterdir(), None) is not None
            except OSError:
                raise InstallerError(
                    "Could not inspect the installation folder; check permissions."
                ) from None
            if nonempty:
                raise InstallerError(
                    "The target folder already exists and is not managed by "
                    "ForgeAI. Choose another installation folder; nothing was "
                    "overwritten."
                )
        else:
            existing_version = str(manifest["version"])
            if _semver(VERSION) > _semver(existing_version):
                action = "upgrade"
            elif _semver(VERSION) == _semver(existing_version):
                action = "repair"
            else:
                raise InstallerError(
                    f"ForgeAI {existing_version} is newer than this "
                    f"{VERSION} installer; downgrades are not supported. "
                    "Nothing was changed."
                )
    try:
        registry = backend.read_registry(resolved_paths.uninstall_key)
    except InstallerError:
        raise
    except OSError:
        raise InstallerError(
            "Could not inspect ForgeAI registration; check permissions and try again."
        ) from None
    registered = _registry_location(registry)
    if registry and not registered:
        raise InstallerError(
            "Existing ForgeAI registration is incomplete; check it before installing."
        )
    if registered and _norm_compare(registered) != _norm_compare(target):
        raise InstallerError(
            f"Another ForgeAI installation is registered at {registered}. "
            "This installer will not overwrite it. Choose that folder to "
            "upgrade or repair, or remove the other installation first."
        )
    try:
        previous_path, _ = backend.read_path(resolved_paths.environment_key)
    except InstallerError:
        raise
    except OSError:
        raise InstallerError(
            "Could not read the per-user PATH; check permissions and try again."
        ) from None
    conflicts = _find_conflicts(target, previous_path, env)
    existing_data = os.path.lexists(resolved_paths.data_dir)
    try:
        free = backend.disk_free(_nearest_existing(target))
    except InstallerError:
        raise
    except OSError:
        raise InstallerError(
            "Could not check free disk space for the installation folder."
        ) from None
    required = payload.uncompressed_bytes + WORKING_SPACE_BYTES
    if free < required:
        raise InstallerError(
            f"Not enough free disk space in {target.parent}: "
            f"{format_bytes(required)} is needed and {format_bytes(free)} is "
            "available. Free space or choose another local drive; nothing was changed."
        )
    return InstallPlan(
        resolved_paths,
        payload,
        options,
        action,
        existing_version,
        conflicts,
        existing_data,
        required,
        free,
    )


def _emit(
    progress: Progress | None,
    status: str,
    detail: str,
    done: int | None = None,
    total: int | None = None,
) -> None:
    if progress is None:
        return
    try:
        progress(status, detail, done, total)
    except Exception:  # noqa: BLE001, S110 - UI status must not abort installation
        pass


def _check_cancel(cancelled: Callable[[], bool] | None) -> None:
    if cancelled is not None and cancelled():
        raise InstallerCancelled("Installation cancelled before completion.")


def _append_log(paths: InstallerPaths, message: str, *, create: bool = True) -> None:
    try:
        if _linked(paths.data_dir) or (
            not create and not os.path.lexists(paths.data_dir)
        ):
            return
        logs = paths.data_dir / "logs"
        if os.path.lexists(logs) and _linked(logs):
            return
        logs.mkdir(parents=True, exist_ok=True)
        log = logs / "installer.log"
        if os.path.lexists(log) and (
            _linked(log) or not log.is_file() or log.stat().st_nlink != 1
        ):
            return
        stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with log.open("a", encoding="utf8") as stream:
            stream.write(f"{stamp} {message}\n")
    except OSError:
        pass


def _extract_payload(
    payload: PayloadInfo,
    staging: Path,
    progress: Progress | None,
    cancelled: Callable[[], bool] | None,
) -> None:
    sizes = dict(payload.files)
    total = payload.uncompressed_bytes
    done = 0
    last_report = -PROGRESS_EVERY
    _emit(progress, "Installing", f"Copying ForgeAI {VERSION} files", 0, total)
    try:
        with zipfile.ZipFile(payload.path) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                name = info.filename
                pure = PurePosixPath(name)
                if not pure.parts or any(
                    part in ("", ".", "..") or ":" in part for part in pure.parts
                ):
                    raise InstallerError(
                        "The installer payload contains an unsafe path."
                    )
                destination = staging.joinpath(*pure.parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                written = 0
                with archive.open(info) as source, destination.open("xb") as target:
                    while True:
                        _check_cancel(cancelled)
                        block = source.read(CHUNK)
                        if not block:
                            break
                        target.write(block)
                        written += len(block)
                        done += len(block)
                        if done - last_report >= PROGRESS_EVERY:
                            _emit(
                                progress,
                                "Installing",
                                f"Copying ForgeAI {VERSION} files",
                                done,
                                total,
                            )
                            last_report = done
                if written != sizes.get(name):
                    raise InstallerError(
                        "The installer payload did not match its manifest."
                    )
            _emit(
                progress,
                "Installing",
                f"Copying ForgeAI {VERSION} files",
                done,
                total,
            )
    except InstallerError:
        raise
    except (OSError, zipfile.BadZipFile, RuntimeError, KeyError):
        raise InstallerError(
            "Installation files could not be copied; nothing was overwritten."
        ) from None


def _manifest_files(staging: Path) -> list[dict[str, object]]:
    files = []
    for path in sorted(staging.rglob("*")):
        if path == _manifest_path(staging):
            continue
        if _linked(path):
            raise InstallerError("The extracted payload contains a link.")
        if path.is_file():
            files.append(
                {
                    "path": path.relative_to(staging).as_posix(),
                    "bytes": path.stat().st_size,
                }
            )
    return files


def _write_manifest(
    staging: Path,
    plan: InstallPlan,
    files: list[dict[str, object]],
    *,
    path_registered: bool,
    shortcut: str,
) -> dict:
    manifest = {
        "schema_version": 1,
        "app": APP_NAME,
        "version": VERSION,
        "install_dir": str(plan.paths.install_dir),
        "executable": APP_EXE,
        "uninstaller": UNINSTALLER_NAME,
        "payload_sha256": plan.payload.sha256,
        "path_registered": path_registered,
        "registered_path_entry": (
            str(plan.paths.install_dir) if path_registered else ""
        ),
        "shortcut": shortcut,
        "unsigned": OFFICIAL_UNSIGNED,
        "installed_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": files,
    }
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf8")
    path = _manifest_path(staging)
    with path.open("xb") as stream:
        stream.write(raw)
    return manifest


def _make_parents(parent: Path) -> list[Path]:
    missing = []
    current = parent
    while not os.path.lexists(current):
        missing.append(current)
        next_parent = current.parent
        if next_parent == current:
            break
        current = next_parent
    if os.path.lexists(current) and (_linked(current) or not current.is_dir()):
        raise InstallerError(
            "The parent installation folder is not an ordinary directory."
        )
    created = []
    for directory in reversed(missing):
        try:
            directory.mkdir()
        except OSError:
            for item in reversed(created):
                try:
                    item.rmdir()
                except OSError:
                    pass
            raise InstallerError(
                "Could not create the installation folder; check permissions."
            ) from None
        created.append(directory)
    return created


def _remove_created_dirs(dirs: list[Path]) -> None:
    for directory in reversed(dirs):
        try:
            directory.rmdir()
        except OSError:
            break


def _shortcut_backup(path: Path) -> Path | None:
    if not os.path.lexists(path):
        return None
    if _linked(path) or not path.is_file():
        raise InstallerError(
            "The Start Menu shortcut path is occupied by another item. Clear "
            "the shortcut option or remove the item first."
        )
    backup = path.with_name(f".{path.name}.forgeai-backup-{uuid.uuid4().hex}")
    try:
        os.replace(path, backup)
    except OSError:
        raise InstallerError(
            "Could not replace the existing Start Menu shortcut; nothing was changed."
        ) from None
    return backup


def _restore_shortcut(path: Path, backup: Path | None) -> None:
    try:
        if os.path.lexists(path):
            path.unlink()
    except OSError:
        pass
    if backup is not None and os.path.lexists(backup):
        try:
            os.replace(backup, path)
        except OSError:
            pass


def _delete_shortcut_backup(backup: Path | None) -> None:
    if backup is not None:
        try:
            backup.unlink(missing_ok=True)
        except OSError:
            pass


def _uninstall_registry_values(
    target: Path, estimated_kb: int
) -> dict[str, tuple[object, int]]:
    exe = target / APP_EXE
    uninstaller = target / UNINSTALLER_NAME
    date = datetime.now(UTC).strftime("%Y%m%d")
    return {
        "DisplayName": (APP_NAME, REG_SZ),
        "DisplayVersion": (VERSION, REG_SZ),
        "Publisher": (PUBLISHER, REG_SZ),
        "DisplayIcon": (f"{exe},0", REG_SZ),
        "InstallLocation": (str(target), REG_SZ),
        "UninstallString": (f'"{uninstaller}"', REG_SZ),
        "QuietUninstallString": (f'"{uninstaller}" --quiet', REG_SZ),
        "InstallDate": (date, REG_SZ),
        "EstimatedSize": (max(1, estimated_kb), REG_DWORD),
        "NoModify": (1, REG_DWORD),
        "NoRepair": (1, REG_DWORD),
        "URLInfoAbout": (PROJECT_URL, REG_SZ),
        "Comments": (
            (
                "Local-first terminal coding agent for Ollama. Experimental "
                "preview; unsigned build."
            ),
            REG_SZ,
        ),
    }


def _launch_env(
    env: Mapping[str, str], target: Path, register_path: bool
) -> dict[str, str]:
    updated = dict(env)
    if register_path:
        old = updated.get("PATH", "")
        updated["PATH"] = str(target) + (os.pathsep + old if old else "")
    return updated


def _safe_remove_staging(staging: Path | None, target: Path) -> None:
    if staging is None:
        return
    try:
        resolved = staging.resolve(strict=False)
        if not staging.name.startswith(".ForgeAI-install-"):
            return
        if resolved == target.resolve(strict=False):
            return
        if staging.parent.resolve(strict=False) != target.parent.resolve(strict=False):
            return
        shutil.rmtree(staging, ignore_errors=True)
    except OSError:
        pass


def _rollback_state(
    *,
    backend: Backend,
    paths: InstallerPaths,
    target: Path,
    backup: Path | None,
    staging: Path | None,
    previous_path: tuple[str | None, int | None] | None,
    previous_registry: dict[str, tuple[object, int]] | object,
    path_changed: bool,
    registry_changed: bool,
    shortcut_backup: Path | None,
    shortcut_path: Path,
) -> None:
    if shortcut_backup is not None:
        _restore_shortcut(shortcut_path, shortcut_backup)
    if registry_changed:
        try:
            if previous_registry is None:
                backend.delete_registry(paths.uninstall_key)
            else:
                backend.write_registry(
                    paths.uninstall_key,
                    previous_registry,  # type: ignore[arg-type]
                )
        except Exception:  # noqa: BLE001, S110 - best-effort restore
            pass
    if path_changed and previous_path is not None:
        try:
            if previous_path[0] is None:
                backend.delete_path(paths.environment_key)
            else:
                backend.write_path(
                    paths.environment_key,
                    previous_path[0],
                    previous_path[1],
                )
            backend.broadcast_environment_change()
        except Exception:  # noqa: BLE001, S110 - best-effort restore
            pass
    if os.path.lexists(target):
        trash = target.with_name(f".ForgeAI-failed-{uuid.uuid4().hex}")
        try:
            os.replace(target, trash)
            if backup is not None and os.path.lexists(backup):
                os.replace(backup, target)
            shutil.rmtree(trash, ignore_errors=True)
        except OSError:
            if (
                backup is not None
                and os.path.lexists(backup)
                and not os.path.lexists(target)
            ):
                try:
                    os.replace(backup, target)
                except OSError:
                    pass
    elif backup is not None and os.path.lexists(backup):
        try:
            os.replace(backup, target)
        except OSError:
            pass
    _safe_remove_staging(staging, target)


def execute_install(
    plan: InstallPlan,
    backend: Backend,
    *,
    env: Mapping[str, str] | None = None,
    progress: Progress | None = None,
    approve_conflict: Approve | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> InstallResult:
    env = _env_dict(env)
    options = plan.options
    paths = plan.paths
    target = paths.install_dir
    payload = plan.payload
    warnings: list[str] = []
    if plan.conflicts and not options.accept_conflicts:
        detail = (
            "Another forgeai command was found on PATH: "
            + ", ".join(plan.conflicts)
            + ". Continuing adds this installation to the front of the "
            "per-user PATH without removing or changing the existing launcher."
        )
        if approve_conflict is None:
            raise InstallerError(
                detail + " Confirm continuing to proceed; nothing was changed."
            )
        _emit(progress, "Waiting for approval", "Confirm existing launcher conflict")
        if not approve_conflict(detail):
            raise InstallerCancelled(
                "Installation cancelled; the existing launcher and system were "
                "not changed."
            )
    try:
        _check_cancel(cancelled)
    except InstallerCancelled as exc:
        _emit(progress, "Cancelled", str(exc))
        raise
    _emit(
        progress,
        "Checking",
        f"Preparing {APP_NAME} {VERSION} in {target}",
        None,
        None,
    )
    created_parents: list[Path] = []
    staging: Path | None = None
    backup: Path | None = None
    swapped = False
    path_changed = False
    registry_changed = False
    shortcut_backup: Path | None = None
    shortcut_created = False
    previous_path: tuple[str | None, int | None] | None = None
    previous_registry: object = None
    try:
        created_parents = _make_parents(target.parent)
        if _is_frozen_in_dir(target):
            raise InstallerError(
                "The ForgeAI setup program is running from inside the "
                "installation folder it would replace. Move the setup program "
                "to another folder and run it again; nothing was changed."
            )
        try:
            staging = Path(
                tempfile.mkdtemp(prefix=".ForgeAI-install-", dir=str(target.parent))
            )
        except OSError:
            raise InstallerError(
                "Could not create a staging folder beside the installation "
                "target. Check permissions and free space."
            ) from None
        _extract_payload(payload, staging, progress, cancelled)
        _check_cancel(cancelled)
        files = _manifest_files(staging)
        shortcut = str(paths.shortcut_path) if options.create_shortcut else ""
        _write_manifest(
            staging,
            plan,
            files,
            path_registered=options.register_path,
            shortcut=shortcut,
        )
        validate_install_dir(target, paths, env)
        if os.path.lexists(target):
            current = _read_manifest(target)
            if (current and current["version"] != plan.existing_version) or (
                current is None
                and (plan.existing_version or next(target.iterdir(), None) is not None)
            ):
                raise InstallerError(
                    "Installation folder changed; review it and retry."
                )
            backup = target.with_name(f".ForgeAI-backup-{uuid.uuid4().hex}")
            try:
                os.replace(target, backup)
            except OSError:
                raise InstallerError(
                    "Could not replace the existing ForgeAI files. Close any "
                    "running ForgeAI windows and retry; the existing installation "
                    "was not changed."
                ) from None
        try:
            os.replace(staging, target)
        except OSError:
            if backup is not None and os.path.lexists(backup):
                try:
                    os.replace(backup, target)
                    backup = None
                except OSError:
                    pass
            raise InstallerError(
                "Could not install ForgeAI files into the target folder. Check "
                "permissions and retry; the previous state was preserved."
            ) from None
        staging = None
        swapped = True
        try:
            previous_path = backend.read_path(paths.environment_key)
        except InstallerError:
            raise
        except OSError:
            raise InstallerError(
                "Could not read the per-user PATH; changes were rolled back."
            ) from None
        if options.register_path:
            new_path = _build_user_path(previous_path[0], target, env)
            if previous_path[0] is None or new_path != previous_path[0]:
                try:
                    backend.write_path(
                        paths.environment_key,
                        new_path,
                        previous_path[1],
                    )
                except InstallerError:
                    raise
                except OSError:
                    raise InstallerError(
                        "Could not update the per-user PATH; changes were rolled back."
                    ) from None
                path_changed = True
        try:
            previous_registry = backend.read_registry(paths.uninstall_key)
        except InstallerError:
            raise
        except OSError:
            raise InstallerError(
                "Could not inspect ForgeAI registration; changes were rolled back."
            ) from None
        if previous_registry and not _uninstall_owned_registry(
            target, previous_registry
        ):
            raise InstallerError(
                "ForgeAI registration changed; review it before retrying."
            )
        previous = previous_registry or {}
        shortcut_digest = previous.get("ForgeAIShortcutSHA256", ("", REG_SZ))[0]
        if options.create_shortcut:
            if os.path.lexists(paths.shortcut_path) and (
                _shortcut_digest(paths.shortcut_path) != shortcut_digest
            ):
                raise InstallerError(
                    "The Start Menu shortcut path is occupied by another item. "
                    "Clear the shortcut option to preserve it."
                )
            _emit(
                progress,
                "Installing",
                "Creating the Start Menu shortcut",
                None,
                None,
            )
            shortcut_backup = _shortcut_backup(paths.shortcut_path)
            try:
                backend.create_shortcut(
                    paths.shortcut_path,
                    target / APP_EXE,
                    paths.home,
                    f"{APP_NAME} {VERSION} - local coding agent",
                    target / APP_EXE,
                )
            except InstallerError:
                raise
            except OSError:
                raise InstallerError(
                    "Could not create the Start Menu shortcut; changes were rolled back."
                ) from None
            shortcut_created = True
            if not os.path.lexists(paths.shortcut_path):
                raise InstallerError(
                    "Could not create the Start Menu shortcut; changes were rolled back."
                )
            shortcut_digest = _shortcut_digest(paths.shortcut_path)
        estimated_kb = max(1, sum(int(item["bytes"]) for item in files) // 1024)
        registration = _uninstall_registry_values(target, estimated_kb)
        registration["ForgeAIShortcutSHA256"] = (shortcut_digest, REG_SZ)
        owns_path = previous.get("ForgeAIPathAdded", (0, REG_DWORD))[0] or (
            options.register_path
            and not any(
                _entry_is_target(value, target, env)
                for value in (previous_path[0] or "").split(";")
            )
        )
        registration["ForgeAIPathAdded"] = (int(owns_path), REG_DWORD)
        registry_changed = True
        try:
            backend.write_registry(paths.uninstall_key, registration)
        except OSError:
            raise InstallerError(
                "Could not register ForgeAI; changes were rolled back."
            ) from None
        if path_changed:
            backend.broadcast_environment_change()
        if backup is not None:
            try:
                shutil.rmtree(backup)
                backup = None
            except OSError:
                warnings.append(
                    "Previous ForgeAI app files could not be fully removed from "
                    f"{backup}; the new installation is active."
                )
        _delete_shortcut_backup(shortcut_backup)
        shortcut_backup = None
        _append_log(
            paths,
            f"Installed {APP_NAME} {VERSION} ({plan.action}) at {target}",
        )
        launch_error = ""
        if options.launch:
            try:
                backend.launch(
                    target / APP_EXE,
                    paths.home,
                    _launch_env(env, target, options.register_path),
                )
            except (InstallerError, OSError):
                launch_error = (
                    "ForgeAI was installed, but it could not be launched "
                    "automatically. Open a new terminal and run forgeai, or use "
                    "the Start Menu shortcut."
                )
                warnings.append(launch_error)
                _append_log(
                    paths, f"Launch after install failed for {APP_NAME} {VERSION}"
                )
        _emit(
            progress,
            "Ready",
            f"{APP_NAME} {VERSION} installed in {target}",
            None,
            None,
        )
        result = InstallResult(
            action=plan.action,
            version=VERSION,
            install_dir=target,
            executable=target / APP_EXE,
            uninstaller=target / UNINSTALLER_NAME,
            files_count=len(files),
            installed_bytes=sum(int(item["bytes"]) for item in files),
            path_registered=options.register_path,
            shortcut_registered=str(paths.shortcut_path) if shortcut_created else "",
            existing_data_preserved=plan.existing_data,
            conflicts=plan.conflicts,
            warnings=tuple(warnings),
            launch_error=launch_error,
        )
        return result
    except InstallerCancelled as exc:
        if swapped:
            _rollback_state(
                backend=backend,
                paths=paths,
                target=target,
                backup=backup,
                staging=staging,
                previous_path=previous_path,
                previous_registry=previous_registry,
                path_changed=path_changed,
                registry_changed=registry_changed,
                shortcut_backup=shortcut_backup if not shortcut_created else None,
                shortcut_path=paths.shortcut_path,
            )
            if shortcut_created:
                _restore_shortcut(paths.shortcut_path, shortcut_backup)
        elif staging is not None:
            _safe_remove_staging(staging, target)
        if not swapped:
            _remove_created_dirs(created_parents)
        _emit(progress, "Cancelled", str(exc))
        raise
    except Exception as exc:
        message = (
            str(exc)
            if isinstance(exc, InstallerError)
            else (
                "Installation failed; previous app files, PATH and registration "
                "were preserved."
            )
        )
        if swapped:
            _rollback_state(
                backend=backend,
                paths=paths,
                target=target,
                backup=backup,
                staging=staging,
                previous_path=previous_path,
                previous_registry=previous_registry,
                path_changed=path_changed,
                registry_changed=registry_changed,
                shortcut_backup=shortcut_backup if not shortcut_created else None,
                shortcut_path=paths.shortcut_path,
            )
            if shortcut_created:
                _restore_shortcut(paths.shortcut_path, shortcut_backup)
            _remove_created_dirs(created_parents)
        else:
            _safe_remove_staging(staging, target)
            if (
                backup is not None
                and os.path.lexists(backup)
                and not os.path.lexists(target)
            ):
                try:
                    os.replace(backup, target)
                except OSError:
                    pass
            _remove_created_dirs(created_parents)
        _append_log(paths, f"Install failed for {APP_NAME} {VERSION}: {message}")
        _emit(progress, "Failed", message)
        if isinstance(exc, InstallerError):
            raise
        raise InstallerError(message) from None


def install_forgeai(
    paths: InstallerPaths,
    payload_zip: str | Path,
    backend: Backend,
    options: InstallOptions | None = None,
    *,
    env: Mapping[str, str] | None = None,
    progress: Progress | None = None,
    approve_conflict: Approve | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> InstallResult:
    options = options or InstallOptions()
    plan = prepare_install(paths, payload_zip, backend, options, env=env)
    return execute_install(
        plan,
        backend,
        env=env,
        progress=progress,
        approve_conflict=approve_conflict,
        cancelled=cancelled,
    )


def _validate_data_delete(paths: InstallerPaths, env: Mapping[str, str]) -> Path:
    env = _env_dict(env)
    try:
        data_dir = Path(os.path.abspath(str(paths.data_dir.expanduser())))
        home = Path(os.path.abspath(str(paths.home.expanduser())))
        target = Path(os.path.abspath(str(paths.install_dir.expanduser())))
    except (OSError, ValueError):
        raise InstallerError(
            "Refusing to remove an unsafe user-data location; nothing was changed."
        ) from None
    if data_dir.parent == data_dir or data_dir == home or data_dir in home.parents:
        raise InstallerError(
            "Refusing to remove an unsafe user-data location; nothing was changed."
        )
    if data_dir.name.casefold() != APP_NAME.casefold():
        raise InstallerError(
            "Refusing to remove an unexpected user-data folder; nothing was changed."
        )
    for protected in _protected_dirs(paths, env):
        if data_dir == protected or data_dir.is_relative_to(protected):
            raise InstallerError(
                "Refusing to remove a protected system folder; nothing was changed."
            )
    if (
        _norm_compare(data_dir) == _norm_compare(target)
        or data_dir.is_relative_to(target)
        or target.is_relative_to(data_dir)
    ):
        raise InstallerError(
            "Refusing to remove overlapping application and user-data folders; "
            "nothing was changed."
        )
    if any(_linked(p) for p in data_dir.parents if os.path.lexists(p)):
        raise InstallerError("Refusing to remove user data through a linked folder.")
    if os.path.lexists(data_dir) and (_linked(data_dir) or not data_dir.is_dir()):
        raise InstallerError(
            "The ForgeAI user-data folder is not an ordinary directory; "
            "delete it manually only after checking it."
        )
    return data_dir


def _remove_user_files(root: Path) -> None:
    """A data directory can also hold a developer environment or other user files."""
    groups = {
        "": ("config.toml", "setup.json", "workspaces.json", "prompt_history"),
        "state": (
            "history.sqlite3",
            "history.sqlite3-journal",
            "history.sqlite3-shm",
            "history.sqlite3-wal",
        ),
        "logs": ("installer.log", "ollama-managed.log", "ollama-managed.log.1"),
        "runtime": ("ollama-managed.json", "ollama.lock"),
        "runtime/installers": (
            "OllamaSetup.exe",
            "OllamaSetup.part.exe",
            "OllamaSetup.exe.part",
        ),
    }
    folders = []
    for key, names in groups.items():
        folder = root / key
        if not folder.exists():
            continue
        if _linked(folder) or not folder.is_dir() or _linked(folder.parent):
            raise InstallerError("Unexpected linked or invalid user-data folder.")
        folders.append(folder)
        for path in folder.iterdir():
            if path.name not in names and not (
                key == "state" and re.fullmatch(r"[0-9a-f]{64}\.lock", path.name)
            ):
                continue
            if _linked(path) or not path.is_file() or path.stat().st_nlink != 1:
                raise InstallerError("Unexpected user-data item.")
            path.unlink()
    for folder in reversed(folders):
        if not any(folder.iterdir()):
            folder.rmdir()


def _uninstall_owned_registry(
    target: Path, reg: dict[str, tuple[object, int]] | None
) -> bool:
    if not reg:
        return False
    location = _registry_location(reg)
    if not location:
        return False
    return _norm_compare(location) == _norm_compare(target)


def _defer_uninstaller_cleanup(root: Path) -> None:
    """Retry only the locked executable and its empty parent after exit."""
    env = dict(os.environ)
    env["FORGEAI_CLEAN_DIR"] = str(root)
    shell = (
        Path(env.get("SystemRoot", r"C:\Windows"))
        / "System32"
        / "WindowsPowerShell"
        / "v1.0"
        / "powershell.exe"
    )
    # No command interpolation, wildcards, recursion or changes to permissions.
    script = (
        "$dir = $env:FORGEAI_CLEAN_DIR; "
        "$exe = [IO.Path]::Combine($dir, 'ForgeAI-Uninstall.exe'); "
        "for ($i=0; $i -lt 60; $i++) { try { "
        "if (([IO.File]::GetAttributes($dir) -band 1024) -or "
        "([IO.File]::GetAttributes($exe) -band 1024)) { exit 1 }; "
        "[IO.File]::Delete($exe); [IO.Directory]::Delete($dir); exit 0 "
        "} catch { [Threading.Thread]::Sleep(200) } }; exit 1"
    )
    subprocess.Popen(
        [str(shell), "-NoProfile", "-NonInteractive", "-Command", script],
        env=env,
        cwd=str(shell.parent),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        close_fds=True,
    )


def _remove_staged_app(trash: Path, env: Mapping[str, str]) -> None:
    # A quiet invocation waits for the relocated child to return its real exit
    # status, so Windows can still hold the original executable open.
    locked = trash / UNINSTALLER_NAME
    deferred = False

    def on_error(function, path, error):
        nonlocal deferred
        if (
            Path(path) == locked
            and isinstance(error, PermissionError)
            and _is_windows()
            and env.get(RELOCATED_ENV) == "1"
            and not _linked(locked)
            and locked.is_file()
        ):
            deferred = True
            return
        if (
            deferred
            and function is os.rmdir
            and Path(path) == trash
            and not _linked(trash)
            and list(trash.iterdir()) == [locked]
        ):
            _defer_uninstaller_cleanup(trash)
            return
        raise error

    shutil.rmtree(trash, onexc=on_error)


def uninstall_forgeai(
    paths: InstallerPaths,
    backend: Backend,
    *,
    options: UninstallOptions | None = None,
    env: Mapping[str, str] | None = None,
    progress: Progress | None = None,
    approve_data_delete: Approve | None = None,
) -> UninstallResult:
    options = options or UninstallOptions()
    env = _env_dict(env)
    target = validate_install_dir(paths.install_dir, paths, env)
    paths = replace(paths, install_dir=target)
    warnings: list[str] = []
    _emit(progress, "Checking", "Checking the ForgeAI installation", None, None)
    if os.path.lexists(target):
        if _linked(target) or not target.is_dir():
            raise InstallerError(
                "The ForgeAI installation folder is not an ordinary directory; "
                "nothing was removed."
            )
        manifest = _read_manifest(target)
        if manifest is None:
            raise InstallerError(
                "The ForgeAI installation record is missing; nothing was removed. "
                "Use the installer to repair ForgeAI or remove only files you "
                "installed yourself."
            )
        version = str(manifest["version"])
    else:
        version = ""
        try:
            registry_probe = backend.read_registry(paths.uninstall_key)
        except OSError:
            registry_probe = None
        if not _uninstall_owned_registry(target, registry_probe):
            raise InstallerError(
                "ForgeAI is not installed in that folder; nothing was removed."
            )
        warnings.append(
            "The application folder was already missing; only matching "
            "registration, PATH entries and shortcuts were cleaned."
        )
    data_dir: Path | None = None
    if options.delete_user_data:
        data_dir = _validate_data_delete(paths, env)
        detail = (
            "Also delete ForgeAI user settings, sessions, prompt history, logs "
            f"and local state in {data_dir}? Projects, other files and Ollama "
            "models are never deleted."
        )
        if approve_data_delete is None or not approve_data_delete(detail):
            raise InstallerCancelled("Uninstall cancelled; nothing was removed.")
    _emit(
        progress,
        "Installing",
        "Removing ForgeAI app files and registration",
        None,
        None,
    )
    previous_cwd = Path.cwd()
    trash: Path | None = None
    try:
        if os.path.lexists(target):
            try:
                current = Path.cwd().resolve(strict=False)
                if current == target or current.is_relative_to(target):
                    os.chdir(tempfile.gettempdir())
            except OSError:
                pass
            trash = target.with_name(f".ForgeAI-uninstall-{uuid.uuid4().hex}")
            try:
                os.replace(target, trash)
            except OSError:
                raise InstallerError(
                    "Could not remove the ForgeAI app files. Close all ForgeAI "
                    "windows and retry; nothing was removed."
                ) from None
    finally:
        try:
            if Path.cwd() != previous_cwd:
                os.chdir(previous_cwd)
        except OSError:
            pass
    previous_path_state: tuple[str | None, int | None] | None = None
    previous_registry: dict[str, tuple[object, int]] | None = None
    registry_owned = False
    registry_changed = False
    path_changed = False
    shortcut_backup: Path | None = None
    shortcut_removed = False
    try:
        try:
            previous_registry = backend.read_registry(paths.uninstall_key)
        except InstallerError:
            raise
        except OSError:
            raise InstallerError(
                "Could not inspect ForgeAI registration; the installation was restored."
            ) from None
        registry_owned = _uninstall_owned_registry(target, previous_registry)
        if registry_owned:
            backend.delete_registry(paths.uninstall_key)
            registry_changed = True
        elif previous_registry is not None:
            warnings.append(
                "A ForgeAI registration for a different folder was left unchanged."
            )
        previous_path_state = backend.read_path(paths.environment_key)
        remaining, changed = _remove_target_from_path(
            previous_path_state[0], target, env
        )
        ownership = previous_registry if registry_owned else {}
        if changed and ownership.get("ForgeAIPathAdded", (0,))[0] == 1:
            if remaining is None:
                backend.delete_path(paths.environment_key)
            else:
                backend.write_path(
                    paths.environment_key,
                    remaining,
                    previous_path_state[1],
                )
            path_changed = True
        shortcut = paths.shortcut_path
        shortcut_digest = ownership.get("ForgeAIShortcutSHA256", ("",))[0]
        if (
            shortcut_digest
            and os.path.lexists(shortcut)
            and _shortcut_digest(shortcut) == shortcut_digest
        ):
            shortcut_backup = _shortcut_backup(shortcut)
            try:
                backend.remove_shortcut(shortcut)
            except Exception:
                _restore_shortcut(paths.shortcut_path, shortcut_backup)
                shortcut_backup = None
                raise
            shortcut_removed = True
        if path_changed:
            backend.broadcast_environment_change()
        if shortcut_removed:
            _delete_shortcut_backup(shortcut_backup)
            shortcut_backup = None
        if trash is not None:
            try:
                _remove_staged_app(trash, env)
                trash = None
            except OSError:
                warnings.append(
                    "ForgeAI was unregistered, but some app files could not be "
                    f"removed from {trash}; close running processes and remove "
                    "that folder manually."
                )
    except Exception as exc:
        try:
            if shortcut_removed:
                _restore_shortcut(paths.shortcut_path, shortcut_backup)
            if path_changed and previous_path_state is not None:
                if previous_path_state[0] is None:
                    backend.delete_path(paths.environment_key)
                else:
                    backend.write_path(
                        paths.environment_key,
                        previous_path_state[0],
                        previous_path_state[1],
                    )
                backend.broadcast_environment_change()
            if registry_changed:
                assert previous_registry is not None
                backend.write_registry(paths.uninstall_key, previous_registry)
            if trash is not None and os.path.lexists(trash):
                os.replace(trash, target)
        except Exception:  # noqa: BLE001, S110 - best-effort restore
            pass
        message = (
            str(exc)
            if isinstance(exc, InstallerError)
            else ("Uninstall failed; the installation was restored where possible.")
        )
        _append_log(paths, f"Uninstall failed for {APP_NAME}: {message}")
        _emit(progress, "Failed", message)
        if isinstance(exc, InstallerError):
            raise
        raise InstallerError(message) from None
    data_removed = False
    data_error = ""
    if options.delete_user_data and data_dir is not None:
        try:
            if os.path.lexists(data_dir):
                _validate_data_delete(replace(paths, data_dir=data_dir), env)
                _remove_user_files(data_dir)
            data_removed = True
        except (InstallerError, OSError):
            data_error = (
                "ForgeAI was uninstalled, but its user-data folder could not be "
                "fully removed. Close ForgeAI and inspect the remaining files. "
                "Only remove settings, sessions and logs you recognize."
            )
            warnings.append(data_error)
    if not options.delete_user_data:
        _append_log(
            paths,
            f"Uninstalled {APP_NAME} from {target}; user data preserved",
            create=False,
        )
    _emit(progress, "Ready", f"{APP_NAME} was uninstalled", None, None)
    if data_error:
        _emit(progress, "Failed", data_error)
    return UninstallResult(
        version=version,
        install_dir=target,
        app_removed=True,
        data_removed=data_removed,
        data_preserved=not data_removed,
        warnings=tuple(warnings),
    )


RELOCATED_ENV = "FORGEAI_UNINSTALL_RELOCATED"
TEMP_DIR_ENV = "FORGEAI_UNINSTALL_TEMP_DIR"


def _is_frozen_in_dir(directory: Path) -> bool:
    if not getattr(sys, "frozen", False):
        return False
    try:
        executable = Path(sys.executable).resolve(strict=False)
        root = directory.resolve(strict=False)
    except OSError:
        return False
    return executable == root or root in executable.parents


def _relocate_uninstaller(
    argv: list[str],
    paths: InstallerPaths,
    env: Mapping[str, str],
) -> int | None:
    """Run a frozen installed uninstaller from a temporary copy outside the app.

    Windows cannot rename or delete a folder containing the running executable.
    The temporary copy removes the original app folder; quiet invocations wait
    and clean up, while the GUI copy schedules cleanup of its own temp file.
    """
    env = _env_dict(env)
    if not _is_windows() or env.get(RELOCATED_ENV) == "1":
        return None
    if not _is_frozen_in_dir(paths.install_dir):
        return None
    try:
        temp_root = Path(tempfile.mkdtemp(prefix="ForgeAI-Uninstall-"))
    except OSError:
        raise InstallerError(
            "Could not prepare a temporary uninstaller outside the "
            "application folder. Check free space and permissions."
        ) from None
    copy = temp_root / UNINSTALLER_NAME
    try:
        shutil.copy2(sys.executable, copy)
    except OSError:
        shutil.rmtree(temp_root, ignore_errors=True)
        raise InstallerError(
            "Could not copy the uninstaller to a temporary folder. Check "
            "free space and permissions; nothing was removed."
        ) from None
    child_env = dict(os.environ)
    child_env[RELOCATED_ENV] = "1"
    child_env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    child_env[TEMP_DIR_ENV] = str(temp_root)
    child_argv = [str(copy)]
    if not any(
        item == "--install-dir" or item.startswith("--install-dir=") for item in argv
    ):
        child_argv.extend(["--install-dir", str(paths.install_dir)])
    child_argv.extend(argv)
    quiet = "--quiet" in argv or "--silent" in argv
    if quiet:
        try:
            completed = subprocess.run(
                child_argv,
                env=child_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=temp_root,
                timeout=300,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            shutil.rmtree(temp_root, ignore_errors=True)
            raise InstallerError(
                "The uninstaller could not run from its temporary folder; "
                "close ForgeAI and try again."
            ) from None
        shutil.rmtree(temp_root, ignore_errors=True)
        return int(completed.returncode)
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(
        subprocess, "DETACHED_PROCESS", 0
    )
    try:
        subprocess.Popen(
            child_argv,
            env=child_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=temp_root,
            creationflags=flags,
            close_fds=True,
        )
    except OSError:
        shutil.rmtree(temp_root, ignore_errors=True)
        raise InstallerError(
            "The uninstaller could not start from its temporary folder. "
            "Close ForgeAI and try again; nothing was removed."
        ) from None
    return 0


def _schedule_temp_cleanup(env: Mapping[str, str] | None = None) -> None:
    """Best-effort removal of a relocated GUI uninstaller's temporary copy."""
    env = _env_dict(env)
    if not _is_windows() or env.get(RELOCATED_ENV) != "1":
        return
    raw = env.get(TEMP_DIR_ENV)
    if not raw:
        return
    try:
        root = Path(raw).resolve(strict=False)
        system_temp = Path(tempfile.gettempdir()).resolve(strict=False)
        if root.parent != system_temp or not root.name.startswith("ForgeAI-Uninstall-"):
            return
        if not root.is_dir():
            return
        executable = Path(sys.executable)
        if executable != root / UNINSTALLER_NAME or _linked(executable):
            return
    except OSError:
        return
    try:
        _defer_uninstaller_cleanup(root)
    except OSError:
        pass


def _is_uninstaller_invocation(argv0: str | None = None) -> bool:
    name = Path(argv0 or sys.argv[0] or "").stem.casefold()
    return "uninstall" in name


def _resource_root() -> Path:
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        return Path(bundled)
    return Path(__file__).resolve().parents[2]


def default_payload_path() -> Path:
    return _resource_root() / "payload" / "forgeai-payload.zip"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=APP_NAME,
        description=f"{APP_NAME} {VERSION} per-user Windows installer and uninstaller",
    )
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    parser.add_argument("--silent", action="store_true", help="Run without dialogs")
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Use defaults without an interactive window (uninstaller)",
    )
    parser.add_argument("--install-dir", help="Override the installation folder")
    parser.add_argument("--payload", help="Bundled payload archive (testing/build)")
    parser.add_argument(
        "--no-launch", action="store_true", help="Do not launch after install"
    )
    parser.add_argument(
        "--no-shortcut", action="store_true", help="Skip Start Menu shortcut"
    )
    parser.add_argument(
        "--no-path", action="store_true", help="Skip per-user PATH registration"
    )
    parser.add_argument(
        "--accept-existing-launcher",
        action="store_true",
        help="Continue when another forgeai launcher exists on PATH",
    )
    parser.add_argument(
        "--delete-user-data",
        action="store_true",
        help="Also delete ForgeAI settings, sessions and local state",
    )
    parser.add_argument(
        "--yes-delete-user-data",
        action="store_true",
        help="Explicit consent for --delete-user-data in silent mode",
    )
    return parser


def _windows_64_error() -> str | None:
    if not _is_windows():
        return "This standalone installer is for Windows x64 only."
    machine = platform.machine().casefold()
    if machine not in ("amd64", "x86_64"):
        return "This installer requires 64-bit Windows x64."
    return None


def main(argv: list[str] | None = None, *, backend: Backend | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    mode = (
        "uninstall"
        if _is_uninstaller_invocation() or "--uninstall" in argv
        else "install"
    )
    if "--uninstall" in argv:
        argv.remove("--uninstall")
    parser = _build_parser()
    try:
        args, unknown = parser.parse_known_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    if unknown:
        if sys.stderr is not None:
            print(f"Unknown option: {unknown[0]}", file=sys.stderr)
        return 2
    if args.payload and getattr(sys, "frozen", False):
        return 2
    if args.version:
        if sys.stdout is not None:
            print(VERSION)
        return 0
    platform_error = _windows_64_error()
    if platform_error and backend is None:
        if sys.stderr is not None:
            print(platform_error, file=sys.stderr)
        return 1
    env = _env_dict(None)
    inferred_install = args.install_dir
    if (
        mode == "uninstall"
        and inferred_install is None
        and getattr(sys, "frozen", False)
        and env.get(RELOCATED_ENV) != "1"
    ):
        try:
            inferred_install = Path(sys.executable).resolve(strict=False).parent
        except OSError:
            inferred_install = None
    paths = paths_from_env(env, install_dir=inferred_install)
    real_backend = backend if backend is not None else WindowsBackend()
    if mode == "uninstall" and backend is None:
        try:
            relocated = _relocate_uninstaller(argv, paths, env)
        except InstallerError as exc:
            if sys.stderr is not None:
                print(str(exc), file=sys.stderr)
            return exc.code
        if relocated is not None:
            return relocated
    if args.silent or args.quiet:
        try:
            if mode == "uninstall":
                if args.delete_user_data and not args.yes_delete_user_data:
                    raise InstallerError(
                        "--delete-user-data requires explicit --yes-delete-user-data "
                        "consent in silent mode; nothing was changed."
                    )
                result = uninstall_forgeai(
                    paths,
                    real_backend,
                    options=UninstallOptions(delete_user_data=args.delete_user_data),
                    env=env,
                    progress=_console_progress,
                    approve_data_delete=lambda detail: bool(args.yes_delete_user_data),
                )
                if sys.stdout is not None:
                    print(
                        f"Uninstalled ForgeAI {result.version}; user data "
                        + ("removed" if result.data_removed else "preserved")
                    )
                    for warning in result.warnings:
                        print(f"Warning: {warning}", file=sys.stderr)
                return 0
            options = InstallOptions(
                create_shortcut=not args.no_shortcut,
                launch=not args.no_launch,
                register_path=not args.no_path,
                accept_conflicts=args.accept_existing_launcher,
            )
            result = install_forgeai(
                paths,
                args.payload or default_payload_path(),
                real_backend,
                options,
                env=env,
                progress=_console_progress,
            )
            if sys.stdout is not None:
                print(
                    f"Installed ForgeAI {result.version} at {result.install_dir} "
                    f"({result.action})"
                )
                for warning in result.warnings:
                    print(f"Warning: {warning}", file=sys.stderr)
            return 0
        except InstallerError as exc:
            if sys.stderr is not None:
                print(str(exc), file=sys.stderr)
            return exc.code
    try:
        from forgeai import installer_gui

        if mode == "uninstall":
            installer_gui.run_uninstaller(
                paths,
                real_backend,
                env=env,
            )
            _schedule_temp_cleanup(env)
        else:
            installer_gui.run_installer(
                paths,
                args.payload or default_payload_path(),
                real_backend,
                env=env,
            )
        return 0
    except InstallerError as exc:
        if sys.stderr is not None:
            print(str(exc), file=sys.stderr)
        return exc.code
    except ImportError:
        if sys.stderr is not None:
            print(
                "The graphical setup is unavailable in this build. Use the "
                "--silent option with --install-dir.",
                file=sys.stderr,
            )
        return 1
    except Exception as exc:  # noqa: BLE001 - never show a raw trace to users
        if sys.stderr is not None:
            print(
                "The setup window could not be opened. Run on an interactive "
                "Windows desktop session or use the --silent option."
                + (f" ({type(exc).__name__})" if str(exc) else ""),
                file=sys.stderr,
            )
        return 1


def _console_progress(
    status: str,
    detail: str,
    done: int | None,
    total: int | None,
) -> None:
    if sys.stdout is None:
        return
    suffix = ""
    if done is not None and total:
        suffix = (
            f" [{format_bytes(done)} / {format_bytes(total)}, "
            f"{min(100, done * 100 // total)}%]"
        )
    print(f"[{status}] {detail}{suffix}")


if __name__ == "__main__":
    raise SystemExit(main())
