"""Build the standalone, unsigned Windows x64 ForgeAI installer.

The build is deliberately self-contained and leaves all generated files under
ignored ``build/`` and ``dist/`` folders. It freezes three programs:

* the ``forgeai`` terminal app as a one-folder PyInstaller distribution,
* ``ForgeAI-Uninstall.exe`` as a one-file windowed uninstaller,
* ``ForgeAI-Setup-v<version>-windows-x64.exe`` as a one-file windowed installer
  carrying the compressed portable app payload.

A private CPython runtime is bundled, without a Python CLI, uv, Git, model
weights, private state or developer tooling. The results are unsigned; tests only run safe
``--version`` probes and never touch the real registry, PATH or user data.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from forgeai import __version__ as VERSION
from forgeai import installer as core

APP_NAME = "forgeai"
SETUP_BASENAME = "ForgeAI-Setup"
UNINSTALLER_BASENAME = "ForgeAI-Uninstall"
ARTIFACT_NAME = f"ForgeAI-Setup-v{VERSION}-windows-x64.exe"
PAYLOAD_NAME = "forgeai-payload.zip"
BUILD_ROOT = ROOT / "build" / "installer"
DIST = ROOT / "dist"
PE_MACHINE_AMD64 = 0x8664
MAX_PAYLOAD_CHECK = core.MAX_PAYLOAD_BYTES


class BuildError(Exception):
    """A clean, user-facing build failure."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def pe_machine(path: Path) -> int:
    """Return the PE COFF machine value so x64 output can be enforced."""
    with path.open("rb") as stream:
        header = stream.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            raise BuildError(f"{path.name} is not a Windows executable.")
        offset = struct.unpack_from("<I", header, 0x3C)[0]
        stream.seek(offset)
        coff = stream.read(6)
    if len(coff) != 6 or coff[:4] != b"PE\0\0":
        raise BuildError(f"{path.name} has no PE header.")
    return struct.unpack_from("<H", coff, 4)[0]


def run(args: list[str], *, timeout: int = 900) -> None:
    # Never collect DLLs from unrelated development tools on the host PATH.
    system = Path(os.environ["SystemRoot"])
    search_path = (
        Path(sys.base_prefix),
        Path(sys.base_prefix) / "DLLs",
        system / "System32",
        system,
    )
    process = subprocess.run(
        args,
        env={**os.environ, "PATH": os.pathsep.join(map(str, search_path))},
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf8",
        errors="replace",
        timeout=timeout,
    )
    if process.returncode != 0:
        tail = (process.stdout + "\n" + process.stderr).strip().splitlines()[-25:]
        raise BuildError(
            f"{Path(args[0]).name} exited {process.returncode}:\n" + "\n".join(tail)
        )


def _require_windows_x64() -> None:
    if sys.platform != "win32":
        raise BuildError("The standalone installer can only be built on Windows.")
    if platform.machine().casefold() not in ("amd64", "x86_64"):
        raise BuildError("Build the standalone installer on 64-bit Windows x64.")
    if sys.maxsize <= 2**32:
        raise BuildError("Build the standalone installer with 64-bit Python.")


def _write_entries(entries_dir: Path) -> dict[str, Path]:
    entries_dir.mkdir(parents=True, exist_ok=True)
    app_entry = entries_dir / "forgeai_entry.py"
    app_entry.write_text(
        "from forgeai.cli import main\n\n\nif __name__ == '__main__':\n    main()\n",
        encoding="utf8",
    )
    setup_entry = entries_dir / "setup_entry.py"
    setup_entry.write_text(
        "from forgeai.installer import main\n\n\n"
        "if __name__ == '__main__':\n    raise SystemExit(main())\n",
        encoding="utf8",
    )
    return {"app": app_entry, "setup": setup_entry}


def _pyinstaller(
    name: str,
    entry: Path,
    *,
    onefile: bool,
    windowed: bool,
    extra: list[str] | None = None,
) -> Path:
    work = BUILD_ROOT / "pyinstaller" / name
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    dist = work / "dist"
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile" if onefile else "--onedir",
        "--windowed" if windowed else "--console",
        "--name",
        name,
        "--exclude-module",
        "setuptools",
        "--exclude-module",
        "pip",
        "--exclude-module",
        "pkg_resources",
        "--distpath",
        str(dist),
        "--workpath",
        str(work / "work"),
        "--specpath",
        str(work),
        "--paths",
        str(SRC),
        *(extra or []),
        str(entry),
    ]
    run(args)
    if onefile:
        produced = dist / f"{name}.exe"
    else:
        produced = dist / name / f"{name}.exe"
    if not produced.is_file():
        raise BuildError(f"PyInstaller did not produce {produced.name}.")
    return produced


def build_app(entries: dict[str, Path]) -> Path:
    exe = _pyinstaller(
        APP_NAME,
        entries["app"],
        onefile=False,
        windowed=False,
        extra=[
            "--add-data",
            f"{ROOT / 'THIRD_PARTY_NOTICES.md'}{os.pathsep}forgeai",
            "--add-data",
            f"{SRC / 'forgeai/tui/cyberforge.tcss'}{os.pathsep}forgeai/tui",
            # Textual loads widgets and drivers dynamically.
            "--collect-submodules",
            "textual",
            "--collect-data",
            "textual",
            "--copy-metadata",
            "textual",
            "--exclude-module",
            "tkinter",
            "--exclude-module",
            "pytest",
            "--exclude-module",
            "ruff",
            "--exclude-module",
            "PyInstaller",
            "--exclude-module",
            "forgeai.installer",
            "--exclude-module",
            "forgeai.installer_gui",
        ],
    )
    return exe.parent


def build_uninstaller(entries: dict[str, Path]) -> Path:
    return _pyinstaller(
        UNINSTALLER_BASENAME,
        entries["setup"],
        onefile=True,
        windowed=True,
        extra=[
            "--exclude-module",
            "pytest",
            "--exclude-module",
            "ruff",
            "--exclude-module",
            "PyInstaller",
        ],
    )


def runtime_licenses() -> dict[str, Path]:
    """Collect local redistribution notices; fail rather than ship missing text."""
    prefix = Path(sys.base_prefix)
    files = {
        "licenses/python/LICENSE.txt": prefix / "LICENSE.txt",
        "licenses/tk/license.terms": prefix / "tcl" / "tk8.6" / "license.terms",
    }
    native = (
        "bzip2 expat libffi liblzma libuuid mpdecimal openssl-3 sqlite tcl tix zlib"
    )
    for component in native.split():
        relative = f"licenses/windows/LICENSE.{component}.txt"
        files[relative] = ROOT / relative
    packages = (
        "annotated-doc annotated-types anyio certifi colorama h11 httpcore httpx idna "
        "linkify-it-py markdown-it-py mdit-py-plugins mdurl ollama packaging pathspec "
        "platformdirs prompt-toolkit pydantic pydantic-core pygments rich shellingham "
        "textual typer typing-extensions "
        "typing-inspection wcwidth pyinstaller pyinstaller-hooks-contrib"
    )
    for name in packages.split():
        dist = importlib.metadata.distribution(name)
        notices = [
            p
            for p in dist.files or ()
            if p.parts[0].endswith(".dist-info")
            and p.name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
        ]
        if not notices:
            raise BuildError(f"No redistribution notice for {name}.")
        for notice in notices:
            files[f"licenses/{name}-{dist.version}/{notice.name}"] = Path(
                dist.locate_file(notice)
            )
    for name, path in files.items():
        if not path.is_file() or not path.stat().st_size:
            raise BuildError(f"Missing redistribution notice: {name}")
    return files


def assemble_payload(
    app_dir: Path, uninstaller: Path, payload_zip: Path
) -> core.PayloadInfo:
    """Create the validated portable payload archive installed by the setup."""
    if payload_zip.exists():
        payload_zip.unlink()
    app_dir = app_dir.resolve()
    payload_zip.parent.mkdir(parents=True, exist_ok=True)
    entries: dict[str, Path | bytes] = {}
    for path in sorted(app_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.is_symlink():
            raise BuildError(f"Refusing to package linked app file: {path.name}")
        relative = path.relative_to(app_dir).as_posix()
        if path.name.lower() in {
            "python.exe",
            "pythonw.exe",
            "git.exe",
            "uv.exe",
            "ruff.exe",
            "pytest.exe",
            ".env",
            "prompt_history",
            "config.toml",
        } or path.suffix.lower() in {
            ".gguf",
            ".safetensors",
            ".sqlite3",
            ".log",
            ".key",
        }:
            raise BuildError(f"Unexpected payload file: {relative}")
        entries[relative] = path
    if core.APP_EXE not in entries:
        raise BuildError("The frozen app folder is missing forgeai.exe.")
    entries.update(runtime_licenses())
    entries[core.UNINSTALLER_NAME] = uninstaller
    entries["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    entries["THIRD_PARTY_NOTICES.md"] = (ROOT / "THIRD_PARTY_NOTICES.md").read_bytes()
    with zipfile.ZipFile(payload_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(entries):
            value = entries[name]
            if isinstance(value, bytes):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, value)
            else:
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, value.read_bytes())
    try:
        return core.inspect_payload(payload_zip)
    except core.InstallerError as exc:
        raise BuildError(str(exc)) from None


def build_setup(entries: dict[str, Path], payload_zip: Path) -> Path:
    return _pyinstaller(
        SETUP_BASENAME,
        entries["setup"],
        onefile=True,
        windowed=True,
        extra=[
            "--add-data",
            f"{payload_zip}{os.pathsep}payload",
            "--exclude-module",
            "pytest",
            "--exclude-module",
            "ruff",
            "--exclude-module",
            "PyInstaller",
        ],
    )


def _probe_version(executable: Path) -> str:
    process = subprocess.run(
        [str(executable), "--version"],
        cwd=DIST,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf8",
        errors="replace",
        timeout=120,
    )
    if process.returncode != 0:
        raise BuildError(f"{executable.name} --version exited {process.returncode}.")
    return process.stdout.strip()


def _check_frozen_runtime(executable: Path) -> None:
    if pe_machine(executable) != PE_MACHINE_AMD64:
        raise BuildError(f"{executable.name} is not an x64 executable.")
    reported = _probe_version(executable)
    if reported != VERSION:
        raise BuildError(
            f"{executable.name} reported version {reported!r}, expected {VERSION!r}."
        )


def write_checksums() -> list[tuple[str, str]]:
    names = [
        f"forgeai-{VERSION}-py3-none-any.whl",
        f"forgeai-{VERSION}.tar.gz",
        ARTIFACT_NAME,
    ]
    lines: list[tuple[str, str]] = []
    for name in names:
        path = DIST / name
        if path.is_file():
            lines.append((sha256_file(path), name))
    checksum_file = DIST / "SHA256SUMS.txt"
    checksum_file.write_text(
        "".join(f"{digest}  {name}\n" for digest, name in lines), encoding="utf8"
    )
    return lines


def _pyinstaller_version() -> str:
    try:
        import PyInstaller

        return str(PyInstaller.__version__)
    except Exception:  # noqa: BLE001 - optional metadata only
        return "unknown"


def build() -> dict[str, object]:
    _require_windows_x64()
    if not BUILD_ROOT.resolve().is_relative_to((ROOT / "build").resolve()):
        raise BuildError("Unexpected build directory.")
    if BUILD_ROOT.exists():
        shutil.rmtree(BUILD_ROOT)
    BUILD_ROOT.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(parents=True, exist_ok=True)
    entries = _write_entries(BUILD_ROOT / "entries")

    print(f"Building ForgeAI {VERSION} terminal app with PyInstaller...")
    app_dir = build_app(entries)
    print("Building ForgeAI-Uninstall.exe...")
    uninstaller = build_uninstaller(entries)
    payload_zip = BUILD_ROOT / PAYLOAD_NAME
    print("Assembling and validating the installer payload...")
    payload = assemble_payload(app_dir, uninstaller, payload_zip)
    if payload.uncompressed_bytes > MAX_PAYLOAD_CHECK:
        raise BuildError("The payload is larger than the installer limit.")
    print("Building the standalone ForgeAI-Setup.exe...")
    setup = build_setup(entries, payload_zip)
    final = DIST / ARTIFACT_NAME
    if final.exists():
        final.unlink()
    shutil.copy2(setup, final)
    for executable in (app_dir / core.APP_EXE, uninstaller, final):
        _check_frozen_runtime(executable)
    manifest: dict[str, object] = {
        "schema_version": 1,
        "app": "ForgeAI",
        "version": VERSION,
        "platform": "windows-x64",
        "unsigned": True,
        "built_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "artifact": {
            "name": ARTIFACT_NAME,
            "sha256": sha256_file(final),
            "size": final.stat().st_size,
        },
        "payload": {
            "name": PAYLOAD_NAME,
            "sha256": payload.sha256,
            "size": payload_zip.stat().st_size,
            "uncompressed_bytes": payload.uncompressed_bytes,
            "files": len(payload.files),
        },
        "uninstaller": {
            "name": core.UNINSTALLER_NAME,
            "sha256": sha256_file(uninstaller),
            "size": uninstaller.stat().st_size,
        },
        "runtime": {
            "frozen": True,
            "python": platform.python_version(),
            "pyinstaller": _pyinstaller_version(),
        },
    }
    manifest_file = BUILD_ROOT / "artifact-manifest.json"
    manifest_file.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    sums = write_checksums()
    print(f"Built {ARTIFACT_NAME}")
    print(f"  sha256  {sha256_file(final)}")
    print(f"  size    {final.stat().st_size} bytes")
    print(f"  payload {payload.sha256} ({len(payload.files)} files)")
    for digest, name in sums:
        print(f"  sums    {digest}  {name}")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        build()
    except (
        BuildError,
        core.InstallerError,
        OSError,
        subprocess.SubprocessError,
    ) as exc:
        print(f"Installer build failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
