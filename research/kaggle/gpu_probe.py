"""Private Kaggle Linux diagnostic. No repository, user data or model required."""

import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import closing, suppress
from http.client import HTTPConnection, HTTPException
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

RUN_ID = "UNSTAGED"
PROBE_OLLAMA = False
WORK = Path("/kaggle/working")
HOST = "127.0.0.1"
PORT = 11434
RELEASE = "0.40.26"
ARCHIVE_SIZE = 1_757_318_934
ARCHIVE_SHA256 = "af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d"


def resources():
    memory = {}
    for row in Path("/proc/meminfo").read_text().splitlines():
        key, value, *_ = row.split()
        if key in ("MemTotal:", "MemAvailable:"):
            memory[key[:-1]] = int(value) * 1024
    for path in ("memory.max", "memory/memory.limit_in_bytes"):
        with suppress(OSError, ValueError):
            memory["cgroup_limit"] = int((Path("/sys/fs/cgroup") / path).read_text())
            break
    packages = {}
    for name in (
        "ollama",
        "pathspec",
        "platformdirs",
        "prompt-toolkit",
        "pydantic",
        "rich",
        "typer",
    ):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return {
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "os": platform.system(),
        "packages": packages,
        "ram_bytes": memory,
        "working_free_bytes": shutil.disk_usage(WORK).free,
        "tmp_free_bytes": shutil.disk_usage("/tmp").free,
    }


def compute(report):
    import torch

    report.update(
        torch=torch.__version__,
        cuda=torch.version.cuda,
        cuda_available=torch.cuda.is_available(),
        gpu_count=torch.cuda.device_count(),
        devices=[],
    )
    if not report["cuda_available"] or not report["gpu_count"]:
        raise RuntimeError("No CUDA device")
    with suppress(OSError, subprocess.SubprocessError):
        drivers = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            text=True,
            timeout=5,
            stderr=subprocess.DEVNULL,
        ).splitlines()
        if drivers and re.fullmatch(r"[\d.]+", drivers[0]):
            report["driver"] = drivers[0]
    for index in range(report["gpu_count"]):
        device = f"cuda:{index}"
        free, total = torch.cuda.mem_get_info(index)
        # Small integer operands and sums are exactly representable in float32.
        a = torch.arange(4096, dtype=torch.float32, device=device).reshape(64, 64) % 17
        product = a @ a.T
        torch.cuda.synchronize(index)
        if not product.is_cuda or product.device.index != index:
            raise RuntimeError("Wrong computation device")
        data = product.cpu().tolist()
        report["devices"].append(
            {
                "device": str(product.device),
                "name": torch.cuda.get_device_name(index),
                "capability": list(torch.cuda.get_device_capability(index)),
                "free_bytes": free,
                "total_bytes": total,
                "sum": sum(map(sum, data)),
                "sha256": hashlib.sha256(json.dumps(data).encode("ascii")).hexdigest(),
            }
        )


def install_runtime(root, result):
    """Verify the official Linux release before extracting into the temporary home."""
    if platform.machine() != "x86_64" or shutil.disk_usage(root).free < 9 * 1024**3:
        raise RuntimeError("Insufficient space or unsupported platform")
    archive = root / "ollama.tar.zst"
    url = f"https://github.com/ollama/ollama/releases/download/v{RELEASE}/ollama-linux-amd64.tar.zst"
    digest = hashlib.sha256()
    deadline = time.monotonic() + 180
    result["stage"] = "download"
    with urllib.request.urlopen(url, timeout=25) as source, archive.open("xb") as dst:
        while block := source.read(1024 * 1024):
            if dst.tell() + len(block) > ARCHIVE_SIZE or time.monotonic() > deadline:
                raise RuntimeError("Download limit")
            digest.update(block)
            dst.write(block)
    result["stage"] = "digest"
    if archive.stat().st_size != ARCHIVE_SIZE or digest.hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Release mismatch")
    result["archive_sha256"] = digest.hexdigest()
    result["stage"] = "extract"
    if shutil.which("zstd"):
        subprocess.run(
            ["tar", "--no-same-owner", "-xf", str(archive), "-C", str(root)],
            check=True,
            timeout=90,
            stderr=subprocess.DEVNULL,
        )
    else:
        import zstandard

        with (
            archive.open("rb") as file,
            zstandard.ZstdDecompressor().stream_reader(
                file, read_across_frames=True
            ) as stream,
            tarfile.open(fileobj=stream, mode="r|") as bundle,
        ):
            bundle.extractall(root, filter="data")
    archive.unlink()
    result["installed_bytes"] = sum(
        p.stat().st_size for p in root.rglob("*") if p.is_file() and not p.is_symlink()
    )


def request(route, body=None):
    with closing(HTTPConnection(HOST, PORT, timeout=2)) as client:
        client.request(
            "POST" if body else "GET",
            "/api/" + route,
            json.dumps(body) if body else None,
            {"Content-Type": "application/json"},
        )
        response = client.getresponse()
        data = json.loads(response.read(65536))
        if response.status != 200 and not body:
            raise RuntimeError("Unexpected metadata status")
        return response.status, data


def closed():
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex((HOST, PORT)) != 0


def serve(root, result):
    result["stage"] = "start"
    if not closed():
        raise RuntimeError("Occupied endpoint")
    env = {
        k: os.environ[k]
        for k in ("PATH", "LD_LIBRARY_PATH", "CUDA_VISIBLE_DEVICES")
        if k in os.environ
    }
    env.update(
        HOME=str(root),
        TMPDIR=str(root),
        OLLAMA_NO_CLOUD="1",
        OLLAMA_HOST=f"{HOST}:{PORT}",
        OLLAMA_MODELS=str(root / "models"),
    )
    log = root / "server.log"
    with (
        log.open("xb") as out,
        subprocess.Popen(
            [str(root / "bin/ollama"), "serve"],
            env=env,
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
        ) as child,
    ):
        try:
            for _ in range(40):
                if child.poll() is not None:
                    raise RuntimeError("Server exited")
                if not closed():
                    break
                time.sleep(0.5)
            result["stage"] = "metadata"
            result["version"] = request("version")[1]["version"]
            result["cloud_disabled"] = request("status")[1]["cloud"]["disabled"] is True
            if result["version"] != RELEASE or not result["cloud_disabled"]:
                raise RuntimeError("Unexpected server")
            if request("tags")[1]["models"] != []:
                raise RuntimeError("Unexpected models")
            result["empty_catalog"] = True
            # Negative control only: no pull, tool execution or inference.
            result["stage"] = "missing_model"
            status, data = request(
                "chat",
                {
                    "model": "forgeai-missing:probe",
                    "stream": False,
                    "messages": [{"role": "user", "content": "Check the fixture."}],
                    "tools": [
                        {
                            "type": "function",
                            "function": {
                                "name": "check_fixture",
                                "parameters": {"type": "object", "properties": {}},
                            },
                        }
                    ],
                },
            )
            result["tool_request_http"] = status
            if status != 404 or "not found" not in data.get("error", "").lower():
                raise RuntimeError("Expected missing model")
            result["stage"] = "discovery"
            for _ in range(20):
                if b"inference compute" in log.read_bytes():
                    break
                time.sleep(0.5)
        finally:
            child.terminate()
            try:
                result["exit_code"] = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                result["exit_code"] = child.wait(timeout=5)
                result["forced_kill"] = True
            result["port_closed"] = closed()
            result["cuda_devices"] = sum(
                b"inference compute" in line and b"library=CUDA" in line
                for line in log.read_bytes().splitlines()
            )
    result["stage"] = "finished"


def main():
    if not re.fullmatch("[a-f0-9]{12}", RUN_ID) or not WORK.is_dir():
        raise SystemExit("Use the Kaggle workflow to stage this probe.")
    report = {"schema": 1, "run_id": RUN_ID}
    try:
        report["system"] = resources()
        compute(report)
    except (OSError, ImportError, ValueError, RuntimeError, AssertionError) as exc:
        report["gpu_error"] = type(exc).__name__
    output = WORK / "result.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if PROBE_OLLAMA and "gpu_error" not in report:
        result = report["ollama"] = {"stage": "preflight"}
        try:
            with tempfile.TemporaryDirectory(dir="/tmp") as folder:
                install_runtime(Path(folder), result)
                serve(Path(folder), result)
            result["temporary_home_removed"] = not Path(folder).exists()
        except (
            OSError,
            ImportError,
            ValueError,
            RuntimeError,
            KeyError,
            TypeError,
            subprocess.SubprocessError,
            HTTPException,
            tarfile.TarError,
        ) as exc:
            result["error"] = type(exc).__name__
            if isinstance(exc, urllib.error.HTTPError):
                result["http_status"] = exc.code
        output.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
