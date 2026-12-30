"""Inspect this checkout's release artifacts and smoke-test a clean wheel target."""

import argparse
import hashlib
import importlib.metadata
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]
VERSION = PROJECT["version"]
INSTALLER_NAME = f"ForgeAI-Setup-v{VERSION}-windows-x64.exe"
SCREENSHOTS = {
    f"docs/screenshots/{name}.png"
    for name in (
        "welcome",
        "conversation",
        "approval",
        "interruption",
        "installer",
        "workspace",
        "ready",
        "chat",
        "recovery",
        "ollama",
        "model",
        "cyberforge-welcome",
        "cyberforge-compact",
        "cyberforge-ascii",
        "cyberforge-classic",
        "cyberforge-offline",
        "cyberforge-chat",
        "installer-v0.2.0",
        "cyberforge-answer",
        "cyberforge-explain",
        "cyberforge-plan",
        "cyberforge-plan-approval",
        "cyberforge-file-approval",
        "cyberforge-build",
        "cyberforge-diff",
        "cyberforge-sessions",
        "cyberforge-blocked",
        "cyberforge-cancelled",
    )
}
STEM = f"forgeai-{VERSION}"
CHECKSUM_NAME = "SHA256SUMS.txt"
PE_MACHINE_AMD64 = 0x8664
PRIVATE = re.compile(
    rb"(?i)(?:[a-z]:[\\/]+users[\\/]+[^%<]|/(?:home|Users)/[a-z0-9_-]+/|"
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    rb"(?:github_pat_|gh[pousr]_|sk-|AKIA)[a-z0-9_-]{16,}|"
    rb"https?://[^/\s:@]+:[^/\s@]+@)"
)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_checksums(directory):
    path = directory / CHECKSUM_NAME
    check(path.is_file(), f"missing {CHECKSUM_NAME}")
    entries = {}
    for line in path.read_text("utf8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([^/\\]+)", line)
        check(match is not None, f"invalid checksum line: {line[:30]}")
        digest, name = match.groups()
        check(name not in entries, f"duplicate checksum entry: {name}")
        entries[name] = digest
    return entries


def verify_checksums(directory, *, require_installer=False):
    expected = {
        f"{STEM}-py3-none-any.whl",
        f"{STEM}.tar.gz",
    }
    if require_installer or (directory / INSTALLER_NAME).exists():
        expected.add(INSTALLER_NAME)
    checksum_file = directory / CHECKSUM_NAME
    if not checksum_file.exists():
        if require_installer:
            raise SystemExit(f"FAIL: missing {CHECKSUM_NAME}")
        return {}
    entries = read_checksums(directory)
    check(
        set(entries) == expected,
        f"checksum entries do not match artifacts: {set(entries) ^ expected}",
    )
    for name, digest in entries.items():
        artifact = directory / name
        check(artifact.is_file(), f"checksum lists a missing artifact: {name}")
        actual = sha256_file(artifact)
        check(actual == digest, f"checksum mismatch: {name}")
    return entries


def pe_machine(path):
    with path.open("rb") as stream:
        header = stream.read(64)
        check(len(header) == 64 and header[:2] == b"MZ", f"not a PE file: {path.name}")
        offset = struct.unpack_from("<I", header, 0x3C)[0]
        stream.seek(offset)
        coff = stream.read(6)
    check(len(coff) == 6 and coff[:4] == b"PE\0\0", f"missing PE header: {path.name}")
    return struct.unpack_from("<H", coff, 4)[0]


def verify_windows_installer(directory, *, required):
    installer = directory / INSTALLER_NAME
    if not installer.exists():
        if required:
            raise SystemExit(f"FAIL: missing Windows installer {INSTALLER_NAME}")
        return
    entries = verify_checksums(directory, require_installer=True)
    check(INSTALLER_NAME in entries, "installer is not in SHA256SUMS.txt")
    check(
        installer.stat().st_size > 10 * 1024 * 1024, "installer is suspiciously small"
    )
    check(pe_machine(installer) == PE_MACHINE_AMD64, "installer is not x64 PE")
    manifest_file = ROOT / "build" / "installer" / "artifact-manifest.json"
    if directory.resolve() == (ROOT / "dist").resolve():
        check(manifest_file.is_file(), "missing installer build manifest")
        manifest = json.loads(manifest_file.read_text("utf8"))
        check(manifest.get("schema_version") == 1, "unexpected build manifest schema")
        check(manifest.get("version") == VERSION, "build manifest version mismatch")
        check(manifest.get("unsigned") is True, "build manifest unsigned flag missing")
        artifact = manifest.get("artifact", {})
        check(artifact.get("name") == INSTALLER_NAME, "build manifest name mismatch")
        check(
            artifact.get("sha256") == entries[INSTALLER_NAME],
            "build manifest sha256 mismatch",
        )
        check(
            artifact.get("size") == installer.stat().st_size,
            "build manifest size mismatch",
        )
        payload = manifest.get("payload", {})
        check(
            isinstance(payload.get("files"), int) and payload["files"] > 2,
            "build manifest payload missing",
        )
        from PyInstaller.archive.readers import CArchiveReader

        executable = CArchiveReader(str(installer))
        archive = executable.extract("payload\\" + payload["name"])
        check(
            hashlib.sha256(archive).hexdigest() == payload["sha256"],
            "embedded payload mismatch",
        )
        with zipfile.ZipFile(io.BytesIO(archive)) as app:
            check(
                len(app.namelist()) == payload["files"] and app.testzip() is None,
                "corrupt installer payload",
            )
            css = "forgeai/tui/cyberforge.tcss"
            check(
                app.read("_internal/" + css) == (ROOT / "src" / css).read_bytes(),
                "CyberForge stylesheet mismatch",
            )
            check("_internal/python312.dll" in app.namelist(), "missing Python runtime")
            for name in ("textual", "linkify-it-py", "mdit-py-plugins"):
                dist = importlib.metadata.distribution(name)
                check(
                    app.read(f"licenses/{name}-{dist.version}/LICENSE")
                    == dist.read_text("licenses/LICENSE").encode(),
                    f"missing or incorrect {name} license",
                )
            for notice in (ROOT / "licenses" / "windows").glob("LICENSE.*.txt"):
                check(
                    app.read(notice.relative_to(ROOT).as_posix())
                    == notice.read_bytes(),
                    "native notice mismatch",
                )
            check(
                any(
                    n.startswith("licenses/packaging-") and n.endswith("/LICENSE.BSD")
                    for n in app.namelist()
                ),
                "missing packaging license",
            )
    if sys.platform != "win32":
        check(not required, "run --windows-installer verification on Windows")
        return
    process = subprocess.run(
        [str(installer), "--version"],
        cwd=directory,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf8",
        timeout=180,
    )
    check(process.returncode == 0, "installer --version failed")
    check(process.stdout.strip() == VERSION, "installer reported the wrong version")
    print(
        f"PASS: unsigned Windows x64 installer {INSTALLER_NAME} "
        f"sha256={entries[INSTALLER_NAME]} size={installer.stat().st_size} "
        "version probe and checksums verified"
    )


def check(condition, message):
    if not condition:
        raise SystemExit(f"FAIL: {message}")


def run(args, cwd, *, codes=(0,), timeout=60, env=None):
    process = subprocess.run(
        args,
        cwd=cwd,
        timeout=timeout,
        check=False,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        env=env,
    )
    if process.returncode not in codes:
        raise SystemExit(
            f"FAIL: {Path(args[0]).name} exited {process.returncode}: "
            + process.stderr.decode("utf8", "replace")[-500:]
        )
    return process.stdout.decode("utf8", "replace").strip(), process.returncode


def tracked_sources():
    listing, _ = run(["git", "ls-files", "-z"], ROOT)
    sources = {}
    for path in listing.split("\0"):
        if not path:
            continue
        check(
            not re.search(
                r"(?i)(^|/)(\.forgeai-local|\.env($|\.)|ForgeAI_MASTER_DEVELOPMENT\.md|environment_inventory\.json|\.venv|dist)(/|$)|\.(gguf|key|pem|sqlite3|log|bin|pfx|db)$",
                path,
            ),
            f"private file tracked: {path}",
        )
        source = ROOT / path
        check(
            source.is_file() and not source.is_symlink(),
            f"unexpected tracked entry: {path}",
        )
        data = source.read_bytes()
        # Test fixtures and this scanner contain literal mock key delimiters.
        if path.startswith("tests/") or path == "scripts/verify_release.py":
            data = data.replace(b"-----BEGIN PRIVATE KEY-----", b"<synthetic marker>")
        check(not PRIVATE.search(data), f"review possible private data in {path}")
        if re.fullmatch(r"licenses/windows/LICENSE\.[a-z0-9-]+\.txt", path):
            sources[path] = data
        elif path in SCREENSHOTS:
            check(data.startswith(b"\x89PNG\r\n\x1a\n"), f"invalid capture: {path}")
            sources[path] = data
        elif path in {
            "LICENSE",
            "README.md",
            "THIRD_PARTY_NOTICES.md",
            "CHANGELOG.md",
            "CONTRIBUTING.md",
            "SECURITY.md",
            "pyproject.toml",
            "uv.lock",
            ".gitignore",
            ".python-version",
        } or re.fullmatch(
            r"(?:scripts|src/forgeai|tests)/[^/]+\.py|docs/[^/]+\.md"
            r"|src/forgeai/tui/(?:(?:dialogs|screens|themes|widgets)/)?\w+\.py"
            r"|src/forgeai/tui/cyberforge\.tcss",
            path,
        ):
            sources[path] = source.read_bytes()
    check(SCREENSHOTS <= sources.keys(), "missing reviewed terminal captures")
    return sources


def inspect(directory, *, require_installer=False):
    sources = tracked_sources()
    archive = directory / (STEM + ".tar.gz")
    wheel = directory / (STEM + "-py3-none-any.whl")
    verify_windows_installer(directory, required=require_installer)
    with tarfile.open(archive, "r:gz") as tar:
        files = {}
        for item in tar:
            path = item.name.removeprefix(STEM + "/")
            check(
                item.name == STEM + "/" + path and item.isfile() and path not in files,
                f"invalid source member: {item.name}",
            )
            files[path] = tar.extractfile(item).read()
        check(
            set(files) == set(sources) | {"PKG-INFO"},
            f"unexpected source contents: {set(files) ^ (set(sources) | {'PKG-INFO'})}",
        )
        for name, data in sources.items():
            check(files[name] == data, f"source mismatch: {name}")
        check(not PRIVATE.search(files["PKG-INFO"]), "review PKG-INFO")
        metadata = BytesParser().parsebytes(files["PKG-INFO"], headersonly=True)
        for key, value in {
            "Name": "forgeai",
            "Version": VERSION,
            "Summary": PROJECT["description"],
            "License-Expression": "MIT",
            "License-File": "LICENSE",
            "Description-Content-Type": "text/markdown",
        }.items():
            check(metadata.get_all(key) == [value], f"unexpected metadata: {key}")
        check(
            set(metadata["Requires-Python"].split(",")) == {">=3.12", "<3.13"},
            "unexpected Python range",
        )
        check(
            set(metadata.get_all("Classifier", [])) == set(PROJECT["classifiers"]),
            "classifier mismatch",
        )
        check(
            set(metadata["Keywords"].split(",")) == set(PROJECT["keywords"]),
            "keyword mismatch",
        )
        check(
            set(metadata.get_all("Project-URL", []))
            == {f"{key}, {url}" for key, url in PROJECT["urls"].items()},
            "project URL mismatch",
        )
        check(
            sorted(metadata.get_all("Requires-Dist", []))
            == sorted(PROJECT["dependencies"]),
            "dependency metadata mismatch",
        )
    expected = {
        name.removeprefix("src/"): data
        for name, data in sources.items()
        if name.startswith("src/")
    }
    expected["forgeai/THIRD_PARTY_NOTICES.md"] = sources["THIRD_PARTY_NOTICES.md"]
    expected[f"{STEM}.dist-info/licenses/LICENSE"] = sources["LICENSE"]
    meta = STEM + ".dist-info/"
    names = set(expected) | {
        meta + f for f in ("METADATA", "WHEEL", "RECORD", "entry_points.txt")
    }
    with zipfile.ZipFile(wheel) as z:
        check(
            len(z.namelist()) == len(names) and set(z.namelist()) == names,
            f"unexpected wheel contents: {set(z.namelist()) ^ names}",
        )
        for name, data in expected.items():
            check(z.read(name) == data, f"wheel mismatch: {name}")
        check(z.read(meta + "METADATA") == files["PKG-INFO"], "metadata mismatch")
        check(
            z.read(meta + "entry_points.txt").decode().splitlines()
            == ["[console_scripts]", "forgeai = forgeai.cli:main"],
            "unexpected console entry point",
        )
        for name in names - set(expected):
            check(not PRIVATE.search(z.read(name)), f"review {name}")
    for artifact in (archive, wheel):
        print(hashlib.sha256(artifact.read_bytes()).hexdigest(), artifact.name)
    return wheel


# -I -S excludes the checkout, user site, editable project and venv metadata.
# The installed dist-info supplies the real console entry point. Locked
# dependencies are appended only after the clean wheel target.
PROBE = """
import importlib.metadata, os, pathlib, sys
target = pathlib.Path(os.environ["FORGEAI_VERIFY_TARGET"]).resolve()
sys.path.insert(0, str(target))
for directory in os.environ["FORGEAI_VERIFY_DEPS"].split(os.pathsep):
    if directory:
        sys.path.append(directory)
import forgeai
if not pathlib.Path(forgeai.__file__).resolve().is_relative_to(target):
    raise SystemExit('Unexpected package origin')
dist = importlib.metadata.distribution('forgeai')
if not pathlib.Path(dist.locate_file('')).resolve().is_relative_to(target):
    raise SystemExit('Unexpected metadata origin')
if dist.version != os.environ['FORGEAI_VERIFY_VERSION']:
    raise SystemExit('Unexpected installed version')
from forgeai.tui.app import CyberForgeApp
css = target / 'forgeai' / 'tui' / CyberForgeApp.CSS_PATH
if not css.is_file() or not css.read_bytes():
    raise SystemExit('Installed CyberForge stylesheet missing')
entry, = dist.entry_points.select(group='console_scripts', name='forgeai')
sys.argv[0] = 'forgeai'
entry.load()()
"""


def verification_pins():
    """Use uv's project + dev dependency closure, then evaluate PEP 508 markers."""
    exported, _ = run(
        [
            "uv",
            "export",
            "--locked",
            "--offline",
            "--no-default-groups",
            "--group",
            "dev",
            "--no-emit-project",
            "--no-hashes",
            "--no-annotate",
            "--no-header",
        ],
        ROOT,
    )
    locked = {}
    for line in exported.splitlines():
        req = Requirement(line)
        if req.marker and not req.marker.evaluate():
            continue
        pins = list(req.specifier)
        check(
            len(pins) == 1
            and pins[0].operator == "=="
            and "*" not in pins[0].version
            and req.name not in locked,
            f"expected one exact registry pin for {req.name}",
        )
        locked[req.name] = pins[0].version
    check(locked, "no applicable locked dependencies")
    return locked


def smoke(wheel, live):
    with tempfile.TemporaryDirectory(prefix="forgeai-install-") as tmp:
        work = Path(tmp).resolve()
        check(
            not work.is_relative_to(ROOT), "temporary install must be outside checkout"
        )
        target = work / "packages"
        locked = verification_pins()
        for name, version in locked.items():
            try:
                installed = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                raise SystemExit(
                    f"FAIL: locked dependency missing from verification environment: {name}"
                ) from None
            check(
                installed == version,
                f"verification environment has {name} {installed}, lock has {version}",
            )
        paths = sysconfig.get_paths()
        deps = list(
            dict.fromkeys(Path(paths[k]).resolve() for k in ("purelib", "platlib"))
        )
        check(
            all(path.is_dir() and not path.is_relative_to(target) for path in deps),
            "unexpected dependency location",
        )
        # The offline wheel cache need not contain every platform wheel. Install
        # the artifact alone into a clean target, then supply the exact locked
        # runtime closure from the existing validation environment.
        run(
            [
                "uv",
                "pip",
                "install",
                "--offline",
                "--no-config",
                "--python",
                sys.executable,
                "--link-mode",
                "copy",
                "--target",
                str(target),
                "--no-deps",
                str(wheel),
            ],
            work,
            timeout=120,
        )
        probe_env = os.environ | {
            "FORGEAI_VERIFY_TARGET": str(target),
            "FORGEAI_VERIFY_DEPS": os.pathsep.join(map(str, deps)),
            "FORGEAI_VERIFY_VERSION": VERSION,
            "PYTHONNOUSERSITE": "1",
        }
        base = [sys.executable, "-I", "-S", "-c", PROBE]
        check(
            run([*base, "--version"], work, env=probe_env)[0] == VERSION,
            "wrong installed version",
        )
        check(
            "doctor" in run([*base, "--help"], work, env=probe_env)[0],
            "missing CLI help",
        )
        check(
            json.loads(run([*base, "config"], work, env=probe_env)[0])["model"],
            "invalid configuration",
        )
        run(
            [*base, "run", "synthetic", "--mode", "build"],
            work,
            codes=(4,),
            env=probe_env,
        )
        cli = target / "bin" / ("forgeai.exe" if os.name == "nt" else "forgeai")
        if not cli.is_file():
            cli = target / "Scripts" / cli.name
        check(cli.is_file(), "missing console launcher")
        env = os.environ | {"PYTHONPATH": str(target), "PYTHONNOUSERSITE": "1"}
        check(
            run([str(cli), "--version"], work, env=env)[0] == VERSION,
            "console launcher failed",
        )
        run(
            [str(cli), "run", "synthetic", "--mode", "build"],
            work,
            codes=(4,),
            env=env,
        )
        print(
            f"PASS: {sys.platform} {VERSION}, clean target with --no-deps, "
            f"{len(locked)} locked dependencies verified, isolated import, "
            "CyberForge import and stylesheet, console launcher, help, config, non-TTY denial"
        )
        if live:
            check(
                "Ready:" in run([*base, "setup"], work, env=probe_env)[0],
                "setup failed",
            )
            report = json.loads(
                run([*base, "doctor", "--json"], work, env=probe_env)[0]
            )
            check(report["ok"] and report["local_only"], "local readiness failed")
            print("PASS: live setup and doctor", report)


def tool_smoke(wheel):
    uv = shutil.which("uv")
    check(uv, "uv executable not found for clean tool install")
    with tempfile.TemporaryDirectory(prefix="forgeai-tool-") as tmp:
        work = Path(tmp).resolve()
        check(
            not work.is_relative_to(ROOT),
            "temporary tool install must be outside checkout",
        )
        env = os.environ.copy()
        for key in (
            "VIRTUAL_ENV",
            "UV_PROJECT_ENVIRONMENT",
            "PYTHONPATH",
            "PYTHONHOME",
            "UV_TOOL_PYTHON",
            "UV_TOOL_DIR",
            "UV_TOOL_BIN_DIR",
            "UV_CACHE_DIR",
        ):
            env.pop(key, None)
        bin_dir = work / "bin"
        env.update(
            {
                "UV_TOOL_DIR": str(work / "tools"),
                "UV_TOOL_BIN_DIR": str(bin_dir),
                "UV_CACHE_DIR": str(work / "cache"),
                "UV_NO_PROGRESS": "1",
                "NO_COLOR": "1",
            }
        )
        run(
            [uv, "--no-config", "tool", "install", "--python", "3.12", str(wheel)],
            work,
            timeout=300,
            env=env,
        )
        exe = bin_dir / ("forgeai.exe" if os.name == "nt" else "forgeai")
        check(exe.is_file(), "clean tool install did not create the forgeai launcher")
        cli_env = env | {
            "PATH": str(bin_dir) + os.pathsep + env.get("PATH", ""),
            "PYTHONNOUSERSITE": "1",
        }
        check(
            run([str(exe), "--version"], work, env=cli_env)[0] == VERSION,
            "clean tool install returned the wrong version",
        )
        check(
            "doctor" in run([str(exe), "--help"], work, env=cli_env)[0],
            "clean tool install help failed",
        )
        check(
            json.loads(run([str(exe), "config"], work, env=cli_env)[0])["model"],
            "clean tool install configuration failed",
        )
        run(
            [str(exe), "run", "synthetic", "--mode", "build"],
            work,
            codes=(4,),
            env=cli_env,
        )
        listed = run([uv, "--no-config", "tool", "list"], work, env=env)[0]
        check(
            f"forgeai v{VERSION}" in listed,
            "clean tool install is missing from the isolated tool list",
        )
        # Re-run the documented upgrade command in the same isolated directories.
        run(
            [
                uv,
                "--no-config",
                "tool",
                "install",
                "--force",
                "--python",
                "3.12",
                str(wheel),
            ],
            work,
            timeout=300,
            env=env,
        )
        check(
            run([str(exe), "--version"], work, env=cli_env)[0] == VERSION,
            "forced tool reinstall returned the wrong version",
        )
        check(
            "doctor" in run([str(exe), "--help"], work, env=cli_env)[0],
            "forced tool reinstall help failed",
        )
        run(
            [str(exe), "run", "synthetic", "--mode", "build"],
            work,
            codes=(4,),
            env=cli_env,
        )
        run([uv, "--no-config", "tool", "uninstall", "forgeai"], work, env=env)
        check(not exe.exists(), "clean tool launcher remained after uninstall")
        listed = run([uv, "--no-config", "tool", "list"], work, env=env)[0]
        check(
            f"forgeai v{VERSION}" not in listed,
            "forced tool uninstall left forgeai registered",
        )
        print(
            "PASS: isolated clean uv tool install, console CLI, config, "
            "non-TTY denial, forced reinstall/upgrade and uninstall"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--tool-install",
        action="store_true",
        help="also test an isolated online uv tool install (needs network)",
    )
    parser.add_argument("--directory", type=Path, default=ROOT / "dist")
    parser.add_argument(
        "--windows-installer",
        action="store_true",
        help="require and verify the Windows x64 installer and SHA256SUMS.txt",
    )
    options = parser.parse_args()
    wheel = inspect(
        options.directory.resolve(), require_installer=options.windows_installer
    )
    smoke(wheel, options.live)
    if options.tool_install:
        tool_smoke(wheel)
