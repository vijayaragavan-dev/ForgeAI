"""Inspect this checkout's release artifacts and smoke-test a clean wheel target."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import shutil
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
SCREENSHOTS = {
    f"docs/screenshots/{name}.png"
    for name in ("welcome", "conversation", "approval", "interruption")
}
STEM = f"forgeai-{VERSION}"
PRIVATE = re.compile(
    rb"(?i)(?:[a-z]:[\\/]+users[\\/]+[^%<]|/(?:home|Users)/[a-z0-9_-]+/|"
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    rb"(?:github_pat_|gh[pousr]_|sk-|AKIA)[a-z0-9_-]{16,}|"
    rb"https?://[^/\s:@]+:[^/\s@]+@)"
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
        if path in SCREENSHOTS:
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
            r"(?:scripts|src/forgeai|tests)/[^/]+\.py|docs/[^/]+\.md", path
        ):
            sources[path] = source.read_bytes()
    check(SCREENSHOTS <= sources.keys(), "missing reviewed terminal captures")
    return sources


def inspect(directory):
    sources = tracked_sources()
    archive = directory / (STEM + ".tar.gz")
    wheel = directory / (STEM + "-py3-none-any.whl")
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
            "console launcher, help, config, non-TTY denial"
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
    options = parser.parse_args()
    wheel = inspect(options.directory.resolve())
    smoke(wheel, options.live)
    if options.tool_install:
        tool_smoke(wheel)
