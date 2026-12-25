"""Read-only environment checks, apart from an automatically removed write probe."""

import argparse
import importlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from contextlib import closing
from functools import partial
from http.client import HTTPConnection, HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLLAMA_URL = "http://127.0.0.1:11434"
MODULES = (
    "forgeai",
    "ollama",
    "typer",
    "rich",
    "prompt_toolkit",
    "pydantic",
    "pathspec",
    "platformdirs",
    "pytest",
    "pytest_cov",
    "ruff",
)


def api(route, payload=None, timeout=5):
    """Use only loopback, without proxy settings or redirect handling."""
    host = OLLAMA_URL.removeprefix("http://")
    with closing(HTTPConnection(host, timeout=timeout)) as conn:
        body = json.dumps(payload) if payload is not None else None
        conn.request(
            "POST" if body else "GET",
            f"/api/{route}",
            body,
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"{route}: HTTP {response.status}")
        data = json.loads(response.read(4_000_000))
        if not isinstance(data, dict):
            raise TypeError(f"{route}: invalid response")
        return data


def local_models():
    return [
        model["name"]
        for model in api("tags")["models"]
        if isinstance(model, dict)
        and isinstance(model.get("name"), str)
        and model["name"]
        and model.get("size", 0) > 0
        and not model.get("remote_model")
        and not model.get("remote_host")
        and not model["name"].lower().endswith(("-cloud", ":cloud"))
    ]


def project_check():
    import tomllib

    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    files = (".python-version", "uv.lock", "src/forgeai/__init__.py")
    return (
        config["project"]["name"] == "forgeai"
        and config["tool"]["forgeai"]["ollama-url"] == OLLAMA_URL
        and all((ROOT / path).is_file() for path in files)
    )


def write_check():
    with tempfile.NamedTemporaryFile(dir=ROOT, suffix=".tmp") as probe:
        probe.write(b"ok")
        probe.flush()
    return True


def venv_check():
    configured = os.environ.get("UV_PROJECT_ENVIRONMENT")
    isolated = sys.prefix != sys.base_prefix
    if configured:
        isolated = (
            isolated and (ROOT / configured).resolve() == Path(sys.prefix).resolve()
        )
    return isolated, sys.executable


def sqlite_check():
    import sqlite3

    try:
        with closing(sqlite3.connect(":memory:")) as db:
            return True, db.execute("SELECT sqlite_version()").fetchone()[0]
    except sqlite3.Error:
        return False, "in-memory query failed"


def imports_check():
    missing = []
    for name in MODULES:
        try:
            importlib.import_module(name)
        except (ImportError, OSError, RuntimeError):
            missing.append(name)
    return not missing, ", ".join(missing) if missing else "all imports available"


def tool_check(name):
    path = shutil.which(name)
    if not path:
        return False, "not on PATH"
    # Check Ollama's version separately via loopback, without starting a daemon.
    if name == "ollama":
        return True, path
    proc = subprocess.run(
        [path, "--version"],
        check=False,
        timeout=8,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc.returncode == 0, path


def verify():
    checks = []

    def check(name, probe, *, optional=False):
        try:
            ok, detail = probe()
        except (
            HTTPException,
            ImportError,
            KeyError,
            OSError,
            subprocess.SubprocessError,
            TypeError,
            ValueError,
        ) as exc:
            # Do not include environment variables, server payloads or stderr.
            ok, detail = False, type(exc).__name__
        status = "PASS" if ok else ("SKIP" if optional else "FAIL")
        checks.append(
            {"name": name, "status": status, "required": not optional, "detail": detail}
        )
        return ok

    bits = struct.calcsize("P") * 8
    check(
        "Python 3.12", lambda: (sys.version_info[:2] == (3, 12), sys.version.split()[0])
    )
    check("64-bit Python", lambda: (bits == 64, f"{bits} bit"))
    check("Virtual environment", venv_check)
    check("Project layout and endpoint", lambda: (project_check(), str(ROOT)))
    check("Project writable", lambda: (write_check(), "temporary file removed"))
    check("Package imports", imports_check)
    check("SQLite", sqlite_check)
    for name in ("git", "uv", "ollama", "gh"):
        check(name, partial(tool_check, name), optional=name == "gh")

    def version():
        value = api("version")["version"]
        return isinstance(value, str) and bool(value), f"{OLLAMA_URL} v{value}"

    def cloud():
        disabled = api("status")["cloud"]["disabled"] is True
        return disabled, "cloud disabled" if disabled else "set OLLAMA_NO_CLOUD=1"

    def models():
        names = local_models()
        return bool(names), f"{len(names)} installed locally"

    if check("Ollama API", version):
        check("Local-only inference", cloud)
        check("Local model", models)
    else:
        for name in ("Local-only inference", "Local model"):
            checks.append(
                {"name": name, "status": "SKIP", "required": True, "detail": "API down"}
            )
    ok = all(c["status"] == "PASS" for c in checks if c["required"])
    return {"ok": ok, "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json", action="store_true", help="print machine-readable JSON"
    )
    args = parser.parse_args()
    report = verify()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for item in report["checks"]:
            kind = "" if item["required"] else " (optional)"
            print(f"{item['status']} {item['name']}{kind}: {item['detail']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
