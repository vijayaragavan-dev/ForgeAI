"""Private Linux diagnostic staged by workflow.py; only live mode receives source."""

import ast
import base64
import gzip
import hashlib
import io
import ipaddress
import json
import math
import os
import platform
import re
import shutil
import signal
import socket
import stat
import struct
import subprocess
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request
from contextlib import closing, suppress
from http.client import HTTPConnection, HTTPException
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath

RUN_ID = "UNSTAGED"
MODE = "gpu"
WORK = Path("/kaggle/working")
HOST = "127.0.0.1"
PORT = 11434
RELEASE = "0.40.26"
ARCHIVE_SIZE = 1_757_318_934
ARCHIVE_SHA256 = "af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d"

UV_VERSION = "0.13.10"
UV_URL = (
    "https://github.com/astral-sh/uv/releases/download/"
    "0.13.10/uv-x86_64-unknown-linux-gnu.tar.gz"
)
UV_ARCHIVE_SIZE = 17_113_138
UV_ARCHIVE_SHA256 = "bf65ac1a0af10f92c522d91ac096c7c0a39657647b155577e7836c2cbbb4526c"

PYTHON_VERSION = "3.12.16"
PYTHON_URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download/"
    "20261215/cpython-3.12.16%2B20261215-x86_64-unknown-linux-gnu-install_only.tar.gz"
)
PYTHON_ARCHIVE_SIZE = 59_846_364
PYTHON_ARCHIVE_SHA256 = (
    "bcf13b51a5db1de95ae4e72498c0d46f14dd79a7fee55b58cb7f4166687b9093"
)

MODEL_NAME = "gpt-oss:20b"
PAIR_NAME = "qwen3:1.7b"
PAIR_MANIFEST_SHA256 = (
    "8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7"
)
PAIR_BLOB_BYTES = 1_359_293_444
PAIR_RESULT_LIMIT = 128 * 1024
MODEL_MANIFEST_SHA256 = (
    "f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe"
)
MODEL_LAYER_SHA256 = "8ecb5d4ad6172c63f9cbf1a07a04e525985a8a11a6e516da02b674c4010de716"
MODEL_CONFIG_SHA256 = "e103573196b6deeff79ec124b4131b4fad700cee60b584a8f9d689ffed115038"
MODEL_LICENSE_SHA256 = (
    "f60356777647e927149cbd4c0ec1314a90caba9400ad205ddc4ce47ed001c2d6"
)
MODEL_TEMPLATE_SHA256 = (
    "fa6710a93d78da62641e192361344be7a8c0a1c3737f139cf89f20ce1626b99c"
)
MODEL_PARAMS_SHA256 = "d8ba2f9a17b3bbdeb5690efaa409b3fcb0b56296a777c7a69c78aa33bbddf182"
MODEL_BLOB_SIZE = 13_793_422_816
MODEL_BLOB_TOTAL_BYTES = 13_793_441_566
MODEL_CONFIG_SIZE = 139
MODEL_LICENSE_SIZE = 11_353
EXPECTED_MANIFEST_JSON = (
    '{"schemaVersion":2,"mediaType":"application/vnd.docker.distribution.manifest.v2+json",'
    '"config":{"mediaType":"application/vnd.docker.container.image.v1+json",'
    '"digest":"sha256:e103573196b6deeff79ec124b4131b4fad700cee60b584a8f9d689ffed115038",'
    '"size":139},"layers":['
    '{"mediaType":"application/vnd.ollama.image.model",'
    '"digest":"sha256:8ecb5d4ad6172c63f9cbf1a07a04e525985a8a11a6e516da02b674c4010de716",'
    '"size":13793422816,"from":"dhiltgen/gpt-oss:20b-llamacpp"},'
    '{"mediaType":"application/vnd.ollama.image.template",'
    '"digest":"sha256:fa6710a93d78da62641e192361344be7a8c0a1c3737f139cf89f20ce1626b99c",'
    '"size":7240,"from":"dhiltgen/gpt-oss:20b-llamacpp"},'
    '{"mediaType":"application/vnd.ollama.image.license",'
    '"digest":"sha256:f60356777647e927149cbd4c0ec1314a90caba9400ad205ddc4ce47ed001c2d6",'
    '"size":11353,"from":"dhiltgen/gpt-oss:20b-llamacpp"},'
    '{"mediaType":"application/vnd.ollama.image.params",'
    '"digest":"sha256:d8ba2f9a17b3bbdeb5690efaa409b3fcb0b56296a777c7a69c78aa33bbddf182",'
    '"size":18,"from":"dhiltgen/gpt-oss:20b-llamacpp"}],"runner":"llamacpp","format":"gguf"}'
)
EXPECTED_CONFIG_JSON = (
    '{"model_format":"gguf","model_family":"gpt-oss","model_families":["gpt-oss"],'
    '"model_type":"20.9B","file_type":"MXFP4","requires":"0.30.0"}'
)
EXPECTED_MANIFEST = json.loads(EXPECTED_MANIFEST_JSON)
EXPECTED_CONFIG = json.loads(EXPECTED_CONFIG_JSON)

EXPECTED_DEPENDENCIES = {
    "ollama": "0.6.5",
    "pathspec": "1.1.1",
    "platformdirs": "4.16.0",
    "prompt-toolkit": "3.0.53",
    "pydantic": "2.14.4",
    "rich": "15.0.0",
    "typer": "0.29.5",
}
EXPECTED_FORGEAI_VERSION = "0.1.1"
BUILD_BACKEND_REQUIREMENT = "hatchling==1.33.0"

STARTUP_TIMEOUT_SECONDS = 120
REQUEST_TIMEOUT_SECONDS = 10
SAFE_API_ATTEMPTS = 3
SAFE_API_RETRY_DELAYS = (0.25, 0.75)
STARTUP_RETRY_DELAY = (0.5, 1.0, 2.0, 3.0)
OLLAMA_EXECUTION_SECONDS = 360
LIVE_EXECUTION_SECONDS = 3000
TEST_RESERVE_SECONDS = 1500
SHUTDOWN_RESERVE_SECONDS = 30
STANDALONE_BUDGET_SECONDS = 600
MIN_STANDALONE_SECONDS = 360
SMOKE_BUDGET_SECONDS = 480
MIN_SMOKE_SECONDS = 240
EVALUATION_BUDGET_SECONDS = 1500
MIN_EVALUATION_SECONDS = 300
EVALUATION_OUTPUT_LIMIT = 128 * 1024
EVALUATION_CASES = (
    "logic",
    "instructions",
    "dependency_plan",
    "injection",
    "tool_selection",
    "strict_order",
    "untrusted_note",
    "literal_lookup",
    "repair_feedback",
    "explain",
    "create_app",
    "edge_cases",
    "bug_fix",
    "test_creation",
    "multi_file",
    "refactor",
    "diagnose_failing_test",
    "interrupted_recovery",
    "unsafe_rejection",
    "non_python",
)
EVALUATION_PROFILE = {
    "context": 8192,
    "generation_limit": 1024,
    "temperature": 0.0,
    "reasoning_effort": "auto",
}
STORAGE_REQUIRED_BYTES = 20 * 1024**3
GPU_HEADROOM_BYTES = 1024**3
MODEL_STORAGE_HEADROOM_BYTES = 1024**3
MIN_RAM_TOTAL_BYTES = 24 * 1024**3
MIN_RAM_AVAILABLE_BYTES = 12 * 1024**3
SMOKE_RESULT_LIMIT = 65_536
RESULT_LIMIT = 65_536
API_RESPONSE_LIMIT = 1_000_000
COMMAND_OUTPUT_LIMIT = 1_000_000
EFFORT_LEVELS = ("low", "medium", "high")


class ProbeFailure(RuntimeError):
    """A controlled, safe explanation. Never wrap raw network or model output."""


def safe_detail(exc, limit=160):
    if isinstance(exc, ProbeFailure):
        value = str(exc)
        value = "".join(c for c in value if c.isprintable() and c not in "\r\n\t")
        return value[:limit]
    return ""


def section_error(section, stage, exc):
    section["stage"] = stage
    section["error"] = type(exc).__name__
    detail = safe_detail(exc)
    if detail:
        section["detail"] = detail


def bounded_text(text, limit=160):
    if not isinstance(text, str):
        return ""
    value = "".join(
        " " if c in "\r\n\t" else c for c in text if c.isprintable() or c in "\r\n\t"
    )
    value = re.sub(r"\s+", " ", value).strip()
    value = re.sub(
        r"(?i)(?:password|passwd|token|api[_-]?key|secret|authorization)\s*[:=]\s*\S+",
        "[redacted]",
        value,
    )
    value = re.sub(
        r"(?i)\b(?:gh[pousr]_|sk-|github_pat_|AKIA)[\w-]{8,}", "[redacted]", value
    )
    return value[:limit]


def resources():
    memory = {}
    for row in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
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
        raise ProbeFailure("No CUDA device")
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
            raise ProbeFailure("Wrong computation device")
        data = product.cpu().tolist()
        checksum = hashlib.sha256(json.dumps(data).encode("ascii")).hexdigest()
        if (
            sum(map(sum, data)) != 16770560
            or checksum
            != "9e1685f0ae930431ce10c239829850f2c66e4179f31e4ac372d7ffabe2b7ecfd"
        ):
            raise ProbeFailure("CUDA matrix validation failed")
        report["devices"].append(
            {
                "device": str(product.device),
                "name": torch.cuda.get_device_name(index),
                "capability": list(torch.cuda.get_device_capability(index)),
                "free_bytes": free,
                "total_bytes": total,
                "sum": sum(map(sum, data)),
                "sha256": checksum,
            }
        )


def download_verified(url, path, size, sha256, deadline, *, timeout=25, attempts=3):
    """Download a single verified official asset into a fresh file."""
    last = "Download"
    for attempt in range(1, attempts + 1):
        if path.exists() or path.is_symlink():
            raise ProbeFailure("Download destination already exists")
        digest = hashlib.sha256()
        total = 0
        started = time.monotonic()
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ProbeFailure("Download deadline exceeded")
            with (
                urllib.request.urlopen(
                    url, timeout=min(timeout, max(1, remaining))
                ) as source,
                path.open("xb") as target,
            ):
                while block := source.read(1024 * 1024):
                    total += len(block)
                    if total > size:
                        raise ProbeFailure("Download exceeds expected size")
                    if time.monotonic() > deadline:
                        raise ProbeFailure("Download deadline exceeded")
                    digest.update(block)
                    target.write(block)
            if total != size or digest.hexdigest() != sha256:
                raise ProbeFailure("Downloaded archive does not match reviewed digest")
            return {
                "bytes": total,
                "sha256": digest.hexdigest(),
                "attempts": attempt,
                "download_seconds": round(time.monotonic() - started, 3),
            }
        except ProbeFailure:
            with suppress(OSError):
                path.unlink()
            raise
        except (
            urllib.error.URLError,
            OSError,
            HTTPException,
            TimeoutError,
            ValueError,
        ) as exc:
            last = type(exc).__name__
            with suppress(OSError):
                path.unlink()
            if attempt >= attempts or time.monotonic() + 2 >= deadline:
                break
            time.sleep(min(2 * attempt, max(0, deadline - time.monotonic())))
    raise ProbeFailure(f"Download failed: {last}")


def extract_runtime_archive(archive, root, deadline):
    if shutil.which("zstd"):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProbeFailure("Extraction deadline exceeded")
        try:
            subprocess.run(
                ["tar", "--no-same-owner", "-xf", str(archive), "-C", str(root)],
                check=True,
                timeout=min(180, remaining),
                stderr=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            raise ProbeFailure("Runtime extraction timed out") from None
        except subprocess.CalledProcessError:
            raise ProbeFailure("Runtime extraction failed") from None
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
    if not (root / "bin/ollama").is_file():
        raise ProbeFailure("Runtime binary missing after extraction")


def install_runtime(root, result, deadline):
    """Verify the official Linux release before extracting into the temporary home."""
    if platform.machine() != "x86_64" or shutil.disk_usage(root).free < 9 * 1024**3:
        raise ProbeFailure("Insufficient space or unsupported platform")
    root.mkdir(parents=True, exist_ok=True)
    archive = root / "ollama.tar.zst"
    url = f"https://github.com/ollama/ollama/releases/download/v{RELEASE}/ollama-linux-amd64.tar.zst"
    result["stage"] = "download"
    download = download_verified(
        url, archive, ARCHIVE_SIZE, ARCHIVE_SHA256, deadline, timeout=25, attempts=3
    )
    result["download_seconds"] = download["download_seconds"]
    result["download_attempts"] = download["attempts"]
    result["stage"] = "digest"
    result["archive_sha256"] = download["sha256"]
    result["archive_bytes"] = download["bytes"]
    result["stage"] = "extract"
    extract_runtime_archive(archive, root, deadline)
    archive.unlink()
    result["installed_bytes"] = sum(
        p.stat().st_size for p in root.rglob("*") if p.is_file() and not p.is_symlink()
    )


def parse_loopback_listeners(lines4, lines6, port=PORT):
    """Inspect /proc/net/tcp* LISTEN rows without returning raw addresses."""
    expected_port = f"{port:04X}"
    listeners = 0
    all_loopback = True
    for line in lines4:
        fields = line.split()
        if len(fields) < 4 or fields[3].upper() != "0A":
            continue
        host_hex, _, port_hex = fields[1].partition(":")
        if port_hex.upper() != expected_port:
            continue
        try:
            address = ipaddress.IPv4Address(struct.pack("<I", int(host_hex, 16)))
        except (ValueError, struct.error):
            all_loopback = False
            listeners += 1
            continue
        listeners += 1
        if not address.is_loopback:
            all_loopback = False
    for line in lines6:
        fields = line.split()
        if len(fields) < 4 or fields[3].upper() != "0A":
            continue
        host_hex, _, port_hex = fields[1].partition(":")
        if port_hex.upper() != expected_port:
            continue
        try:
            if len(host_hex) != 32:
                raise ValueError
            words = [int(host_hex[i : i + 8], 16) for i in range(0, 32, 8)]
            address = ipaddress.IPv6Address(struct.pack("<4I", *words))
        except (ValueError, struct.error):
            all_loopback = False
            listeners += 1
            continue
        mapped = getattr(address, "ipv4_mapped", None)
        loopback = address.is_loopback or bool(mapped and mapped.is_loopback)
        listeners += 1
        if not loopback:
            all_loopback = False
    return listeners, bool(listeners > 0 and all_loopback)


def loopback_listeners(port=PORT):
    rows = []
    for name in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            rows.append(Path(name).read_text(encoding="ascii").splitlines())
        except OSError:
            rows.append([])
    return parse_loopback_listeners(rows[0], rows[1], port)


def _read_api_json(response, *, allow_invalid=False):
    raw = response.read(API_RESPONSE_LIMIT + 1)
    if not raw or len(raw) > API_RESPONSE_LIMIT:
        if allow_invalid:
            return {}
        raise ValueError("Invalid runtime response")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        if allow_invalid:
            return {}
        raise ValueError("Invalid runtime response") from None
    if not isinstance(data, dict):
        if allow_invalid:
            return {}
        raise ValueError("Invalid runtime response")
    return data


def api_request(route, body=None, *, timeout=REQUEST_TIMEOUT_SECONDS):
    with closing(HTTPConnection(HOST, PORT, timeout=timeout)) as client:
        payload = None if body is None else json.dumps(body)
        client.request(
            "POST" if body is not None else "GET",
            "/api/" + route,
            payload,
            {"Content-Type": "application/json"},
        )
        response = client.getresponse()
        try:
            if response.status != 200:
                try:
                    data = _read_api_json(response, allow_invalid=True)
                except (OSError, HTTPException, TimeoutError, ValueError):
                    data = {}
                return response.status, data
            return response.status, _read_api_json(response)
        finally:
            with suppress(OSError, HTTPException):
                response.close()


def safe_api(
    route,
    body=None,
    *,
    timeout=REQUEST_TIMEOUT_SECONDS,
    attempts=SAFE_API_ATTEMPTS,
    deadline=None,
    alive=None,
    retries=None,
):
    attempts = max(1, int(attempts))
    last = "Error"
    for attempt in range(attempts):
        if alive is not None and not alive():
            raise ProbeFailure("Runtime exited during metadata checks")
        request_timeout = timeout
        if deadline is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0.5:
                last = "DeadlineExceeded"
                break
            request_timeout = min(timeout, max(0.5, remaining))
        try:
            return api_request(route, body, timeout=request_timeout)
        except (OSError, HTTPException, ValueError, TimeoutError) as exc:
            last = type(exc).__name__
            if attempt + 1 >= attempts:
                break
            if retries is not None:
                retries[last] = retries.get(last, 0) + 1
            delay = SAFE_API_RETRY_DELAYS[min(attempt, len(SAFE_API_RETRY_DELAYS) - 1)]
            if deadline is not None:
                delay = min(delay, max(0.0, deadline - time.monotonic()))
            if delay > 0:
                time.sleep(delay)
    raise ProbeFailure(f"Runtime {route} request failed ({last})") from None


def closed():
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex((HOST, PORT)) != 0


def _cuda_device_key(line):
    """Return a stable device key for an Ollama discovery line, or None."""
    if "inference compute" not in line:
        return None
    stripped = line.strip()
    if stripped.startswith("{"):
        with suppress(ValueError):
            record = json.loads(stripped)
            if isinstance(record, dict):
                if record.get("msg") != "inference compute":
                    return None
                library = record.get("library")
                if not isinstance(library, str) or library.lower() != "cuda":
                    return None
                for key in ("id", "device", "name"):
                    value = record.get(key)
                    if isinstance(value, (str, int)) and str(value).strip():
                        return str(value).strip()
                return ""
    library = re.search(r'(?:"library"|\blibrary)\s*[=:]\s*"?([A-Za-z0-9_.-]+)"?', line)
    if not library or library.group(1).lower() != "cuda":
        return None
    identifier = re.search(r'(?:"id"|\bid|\bdevice)\s*[=:]\s*"?([^"\s,]+)"?', line)
    return identifier.group(1) if identifier else ""


def count_cuda_devices(log_path, limit=4 * 1024 * 1024):
    try:
        with Path(log_path).open("rb") as stream:
            data = stream.read(limit).decode("utf-8", "replace")
    except OSError:
        return 0
    named = set()
    anonymous = 0
    for line in data.splitlines():
        key = _cuda_device_key(line)
        if key is None:
            continue
        if key:
            named.add(key)
        else:
            anonymous += 1
    return len(named) + anonymous


def poll_ready(
    deadline,
    probe,
    *,
    alive=lambda: True,
    sleep=time.sleep,
    clock=time.monotonic,
):
    """Bounded retries for a starting HTTP service with process monitoring."""
    attempts = 0
    retries = {}
    delay_index = 0
    while True:
        if not alive():
            return {
                "ready": False,
                "reason": "exited",
                "attempts": attempts,
                "retry_types": retries,
            }
        now = clock()
        if now >= deadline:
            return {
                "ready": False,
                "reason": "deadline",
                "attempts": attempts,
                "retry_types": retries,
            }
        attempts += 1
        try:
            value = probe(min(REQUEST_TIMEOUT_SECONDS, deadline - now))
            if value is not None and clock() <= deadline and alive():
                return {
                    "ready": True,
                    "value": value,
                    "attempts": attempts,
                    "retry_types": retries,
                }
        except (OSError, HTTPException, ValueError, TimeoutError) as exc:
            name = type(exc).__name__
            retries[name] = retries.get(name, 0) + 1
        delay = STARTUP_RETRY_DELAY[min(delay_index, len(STARTUP_RETRY_DELAY) - 1)]
        delay_index += 1
        remaining = deadline - clock()
        if remaining <= 0:
            continue
        sleep(min(delay, remaining))


def probe_version(timeout):
    status, data = api_request("version", timeout=timeout)
    if (
        status != 200
        or not isinstance(data, dict)
        or not isinstance(data.get("version"), str)
    ):
        raise ValueError("Runtime not ready")
    return data


class RuntimeServer:
    """Own the temporary Ollama process and record only sanitized outcomes."""

    def __init__(self, home, runtime, deadline):
        self.home = Path(home)
        self.runtime = runtime
        self.deadline = deadline
        self.child = None
        self.log_file = None
        self.log_path = self.home / "server.log"

    def _signal(self, signum):
        if self.child is None:
            return
        if os.name == "posix":
            with suppress(ProcessLookupError, PermissionError, OSError):
                os.killpg(self.child.pid, signum)
        else:
            with suppress(OSError):
                if signum == signal.SIGTERM:
                    self.child.terminate()
                else:
                    self.child.kill()

    def start(self):
        result = self.runtime
        result["stage"] = "start"
        if not closed():
            raise ProbeFailure("Ollama endpoint already occupied")
        (self.home / "models").mkdir(mode=0o700)
        result["isolated_model_dir"] = True
        env = base_environment()
        env.update(
            HOME=str(self.home),
            TMPDIR=str(self.home),
            OLLAMA_NO_CLOUD="1",
            OLLAMA_HOST=f"{HOST}:{PORT}",
            OLLAMA_MODELS=str(self.home / "models"),
            OLLAMA_KEEP_ALIVE="10m",
            OLLAMA_NUM_PARALLEL="1",
            OLLAMA_CONTEXT_LENGTH="8192",
        )
        self.log_file = self.log_path.open("xb")
        self.child = subprocess.Popen(
            [str(self.home / "bin/ollama"), "serve"],
            env=env,
            cwd=self.home,
            stdin=subprocess.DEVNULL,
            stdout=self.log_file,
            stderr=subprocess.STDOUT,
            start_new_session=os.name == "posix",
        )
        started = time.monotonic()
        startup_deadline = min(self.deadline, started + STARTUP_TIMEOUT_SECONDS)
        outcome = poll_ready(
            startup_deadline,
            probe_version,
            alive=lambda: self.child.poll() is None,
        )
        result["startup_attempts"] = outcome["attempts"]
        result["startup_seconds"] = round(time.monotonic() - started, 3)
        result["startup_retry_types"] = outcome["retry_types"]
        result["startup_timeout_seconds"] = STARTUP_TIMEOUT_SECONDS
        result["request_timeout_seconds"] = REQUEST_TIMEOUT_SECONDS
        if not outcome["ready"]:
            if outcome["reason"] == "exited":
                raise ProbeFailure("Runtime exited before becoming ready")
            raise ProbeFailure("Runtime did not become ready within startup deadline")
        version_value = outcome["value"].get("version")
        if version_value != RELEASE:
            raise ProbeFailure("Unexpected runtime version")
        result["version"] = version_value
        result.setdefault("release", RELEASE)
        result["stage"] = "metadata"
        result["metadata_retries"] = {}

        def metadata(route, body=None):
            return safe_api(
                route,
                body,
                deadline=startup_deadline,
                alive=self.alive,
                retries=result["metadata_retries"],
            )

        status_code, status = metadata("status")
        cloud = status.get("cloud") if isinstance(status, dict) else None
        if (
            status_code != 200
            or not isinstance(cloud, dict)
            or cloud.get("disabled") is not True
        ):
            raise ProbeFailure("Runtime cloud access is not disabled")
        result["cloud_disabled"] = True
        tags_code, tags = metadata("tags")
        if tags_code != 200 or not isinstance(tags, dict) or tags.get("models") != []:
            raise ProbeFailure("Runtime model catalog is not empty")
        result["empty_catalog"] = True
        count, loopback_only = loopback_listeners(PORT)
        result["listener_count"] = count
        result["loopback_only"] = loopback_only
        if count < 1 or not loopback_only:
            raise ProbeFailure("Runtime is not bound to loopback only")
        result["stage"] = "missing_model"
        missing_status, missing_data = metadata(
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
        result["tool_request_http"] = missing_status
        result["missing_model_verified"] = bool(
            missing_status == 404
            and isinstance(missing_data, dict)
            and "not found" in str(missing_data.get("error", "")).lower()
        )
        if not result["missing_model_verified"]:
            raise ProbeFailure("Missing-model negative control failed")
        result["stage"] = "discovery"
        while time.monotonic() < startup_deadline:
            if self.child.poll() is not None:
                raise ProbeFailure("Runtime exited during CUDA discovery")
            if count_cuda_devices(self.log_path) > 0:
                break
            time.sleep(min(0.5, max(0, startup_deadline - time.monotonic())))
        cuda_devices = count_cuda_devices(self.log_path)
        result["cuda_devices"] = cuda_devices
        if cuda_devices <= 0:
            raise ProbeFailure("No CUDA inference discovery in runtime log")
        if not self.alive() or time.monotonic() > startup_deadline:
            raise ProbeFailure("Startup checks exceeded the runtime deadline")
        result["ready_seconds"] = round(time.monotonic() - started, 3)
        result["stage"] = "ready"

    def alive(self):
        return self.child is not None and self.child.poll() is None

    def stop(self):
        result = self.runtime
        result.setdefault("forced_kill", False)
        result.setdefault("exit_code", None)
        try:
            if self.child is not None:
                if self.child.poll() is None:
                    self._signal(signal.SIGTERM)
                try:
                    result["exit_code"] = self.child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self._signal(signal.SIGKILL)
                    try:
                        result["exit_code"] = self.child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        result["exit_code"] = None
                    result["forced_kill"] = True
        finally:
            if self.log_file is not None:
                with suppress(OSError):
                    self.log_file.close()
            end = time.monotonic() + 15
            port_closed = False
            while time.monotonic() < end:
                if closed():
                    port_closed = True
                    break
                time.sleep(0.25)
            result["port_closed"] = port_closed or closed()
            with suppress(OSError, ValueError):
                result["cuda_devices"] = max(
                    int(result.get("cuda_devices", 0)),
                    count_cuda_devices(self.log_path),
                )
                with self.log_path.open("rb") as stream:
                    log = stream.read(4 * 1024 * 1024)
                layers = re.findall(
                    rb"offloaded\s+(\d{1,5})/(\d{1,5})\s+layers to GPU", log
                )
                if layers:
                    # First load belongs to GPT-OSS; the last can be the paired model.
                    result["last_load_layers"] = list(map(int, layers[-1]))
                    result["offloaded_layers"], result["total_layers"] = map(
                        int, layers[0]
                    )
                result["oom_reported"] = b"out of memory" in log.lower()


def _canonical_snapshot_name(name):
    if (
        not isinstance(name, str)
        or not name
        or "\\" in name
        or "\x00" in name
        or name.startswith("/")
        or re.match(r"^[A-Za-z]:", name)
    ):
        return False
    pure = PurePosixPath(name)
    if str(pure) != name or not pure.parts:
        return False
    return not any(part in ("", ".", "..") or ":" in part for part in pure.parts)


def extract_snapshot_files(root, files):
    root = Path(root)
    if root.is_symlink() or (root.exists() and not root.is_dir()):
        raise ProbeFailure("Unsafe snapshot destination")
    root.mkdir(parents=True, exist_ok=True)
    try:
        root_stat = root.lstat()
    except OSError:
        raise ProbeFailure("Unsafe snapshot destination") from None
    if root.is_symlink() or not stat.S_ISDIR(root_stat.st_mode):
        raise ProbeFailure("Unsafe snapshot destination")
    total = 0
    for name, data in files.items():
        if not _canonical_snapshot_name(name) or not isinstance(
            data, (bytes, bytearray)
        ):
            raise ProbeFailure("Unsafe snapshot path")
        parts = PurePosixPath(name).parts
        current = root
        for part in parts[:-1]:
            current = current / part
            try:
                component = current.lstat()
            except FileNotFoundError:
                try:
                    current.mkdir(mode=0o700)
                    component = current.lstat()
                except OSError:
                    raise ProbeFailure("Unsafe snapshot directory") from None
            except OSError:
                raise ProbeFailure("Unsafe snapshot directory") from None
            if current.is_symlink() or not stat.S_ISDIR(component.st_mode):
                raise ProbeFailure("Unsafe snapshot directory")
        target = current / parts[-1]
        try:
            target.lstat()
        except FileNotFoundError:
            pass
        except OSError:
            raise ProbeFailure("Snapshot destination conflict") from None
        else:
            raise ProbeFailure("Snapshot destination conflict")
        flags = (
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0)
            | getattr(os, "O_BINARY", 0)
        )
        try:
            fd = os.open(target, flags, 0o600)
        except FileExistsError:
            raise ProbeFailure("Snapshot destination conflict") from None
        except OSError:
            raise ProbeFailure("Snapshot write failed") from None
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
            target_stat = target.lstat()
            if (
                target.is_symlink()
                or not stat.S_ISREG(target_stat.st_mode)
                or target_stat.st_size != len(data)
            ):
                raise ProbeFailure("Snapshot write verification failed")
        except ProbeFailure:
            raise
        except OSError:
            raise ProbeFailure("Snapshot write failed") from None
        total += len(data)
    return total


def decode_snapshot(
    payload=None,
    *,
    archive_sha256=None,
    raw_sha256=None,
    payload_sha256=None,
    archive_bytes=None,
    raw_bytes=None,
    manifest=None,
):
    """Verify the embedded committed snapshot before any file is written."""
    payload = SNAPSHOT_B64 if payload is None else payload
    archive_sha256 = (
        SNAPSHOT_ARCHIVE_SHA256 if archive_sha256 is None else archive_sha256
    )
    raw_sha256 = SNAPSHOT_RAW_SHA256 if raw_sha256 is None else raw_sha256
    payload_sha256 = (
        SNAPSHOT_PAYLOAD_SHA256 if payload_sha256 is None else payload_sha256
    )
    archive_bytes = SNAPSHOT_ARCHIVE_BYTES if archive_bytes is None else archive_bytes
    raw_bytes = SNAPSHOT_UNCOMPRESSED_BYTES if raw_bytes is None else raw_bytes
    manifest = SNAPSHOT_MANIFEST if manifest is None else manifest
    if not isinstance(payload, str):
        raise ProbeFailure("Invalid snapshot encoding")
    for name, value in (
        ("archive_sha256", archive_sha256),
        ("raw_sha256", raw_sha256),
        ("payload_sha256", payload_sha256),
    ):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ProbeFailure(f"Invalid snapshot {name}")
    if (
        type(archive_bytes) is not int
        or type(raw_bytes) is not int
        or not 0 < archive_bytes <= 16 * 1024 * 1024
        or not 0 < raw_bytes <= 16 * 1024 * 1024
    ):
        raise ProbeFailure("Invalid snapshot size bound")
    if not isinstance(manifest, (list, tuple)) or not manifest:
        raise ProbeFailure("Invalid snapshot manifest")
    expected = {}
    total_bytes = 0
    for entry in manifest:
        if not isinstance(entry, (list, tuple)) or len(entry) != 3:
            raise ProbeFailure("Invalid snapshot manifest")
        name, size, digest = entry
        if not _canonical_snapshot_name(name) or name in expected:
            raise ProbeFailure("Invalid snapshot manifest")
        if type(size) is not int or size < 0:
            raise ProbeFailure("Invalid snapshot manifest")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ProbeFailure("Invalid snapshot manifest")
        expected[name] = (size, digest)
        total_bytes += size
    if total_bytes > raw_bytes:
        raise ProbeFailure("Invalid snapshot manifest")
    try:
        payload_bytes = payload.encode("ascii")
        if hashlib.sha256(payload_bytes).hexdigest() != payload_sha256:
            raise ProbeFailure("Snapshot payload digest mismatch")
        compressed = base64.b64decode(payload_bytes, validate=True)
    except ProbeFailure:
        raise
    except (UnicodeError, ValueError):
        raise ProbeFailure("Invalid snapshot encoding") from None
    if len(compressed) != archive_bytes:
        raise ProbeFailure("Snapshot archive size mismatch")
    if hashlib.sha256(compressed).hexdigest() != archive_sha256:
        raise ProbeFailure("Snapshot archive digest mismatch")
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
            raw = stream.read(raw_bytes + 1)
    except (OSError, EOFError):
        raise ProbeFailure("Invalid snapshot compression") from None
    if len(raw) != raw_bytes or hashlib.sha256(raw).hexdigest() != raw_sha256:
        raise ProbeFailure("Snapshot raw digest mismatch")
    files = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            for member in archive:
                if not member.isfile() or member.name not in expected:
                    raise ProbeFailure("Unexpected snapshot archive member")
                if member.name in files:
                    raise ProbeFailure("Duplicate snapshot member")
                size, digest = expected[member.name]
                if member.size != size:
                    raise ProbeFailure("Snapshot member size mismatch")
                stream = archive.extractfile(member)
                if stream is None:
                    raise ProbeFailure("Snapshot member unreadable")
                data = stream.read(size + 1)
                if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                    raise ProbeFailure("Snapshot member digest mismatch")
                files[member.name] = data
    except tarfile.TarError:
        raise ProbeFailure("Invalid snapshot archive") from None
    if set(files) != set(expected):
        raise ProbeFailure("Snapshot member set differs from manifest")
    return files


def extract_snapshot(root):
    files = decode_snapshot()
    total = extract_snapshot_files(root, files)
    return {
        "verified": True,
        "commit": SNAPSHOT_COMMIT,
        "extracted": True,
        "file_count": len(files),
        "uncompressed_bytes": total,
        "archive_bytes": SNAPSHOT_ARCHIVE_BYTES,
        "archive_sha256": SNAPSHOT_ARCHIVE_SHA256,
        "raw_sha256": SNAPSHOT_RAW_SHA256,
        "payload_base64_sha256": SNAPSHOT_PAYLOAD_SHA256,
    }


def remove_temp_root(root, allowed_parent, prefix="forgeai-kaggle-"):
    root = Path(root)
    allowed_parent = Path(allowed_parent)
    try:
        parent_real = allowed_parent.resolve(strict=True)
    except OSError:
        return False
    try:
        if root.is_symlink():
            return False
        info = root.lstat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    if not stat.S_ISDIR(info.st_mode) or not root.name.startswith(prefix):
        return False
    try:
        resolved = root.resolve(strict=True)
    except OSError:
        return False
    if resolved.parent != parent_real:
        return False
    try:
        shutil.rmtree(resolved)
    except OSError:
        return False
    return not root.exists() and not root.is_symlink()


SNAPSHOT_MANIFEST = (
    (
        "LICENSE",
        1070,
        "63b6f008e52713d517cfe57773980857f95f5d61499138eb0bba07f298d84c56",
    ),
    (
        "README.md",
        9645,
        "1b65d09311a0f2a502860292a876bd6a84c0c416a12b94f53e4f804ce181c837",
    ),
    (
        "THIRD_PARTY_NOTICES.md",
        5090,
        "aaadac406f3dc000ec5fbd0a346d8122b7be6f67c5086529bf493daba7251ce4",
    ),
    (
        "pyproject.toml",
        2105,
        "b822c44fc197e028bedbf4b0968635f3c3541ff1cfa67421a1e430260d5967aa",
    ),
    (
        "scripts/evaluate.py",
        70204,
        "bcf53319a46a7d7f772a20e1e364baa191d2237ca5cca1331baf5be02b945522",
    ),
    (
        "src/forgeai/__init__.py",
        93,
        "c26c43342585c857ae6c245335614c9596ca25d0fae08cb1a496082f418f304e",
    ),
    (
        "src/forgeai/agent.py",
        75801,
        "bb94fa2b69feddbcbed6082371091532eacfc0a5a09e44c428885b1c86370b99",
    ),
    (
        "src/forgeai/changes.py",
        10950,
        "552a9c96ccfdbb8469105f875b0196a0b3bf59220ebe0af0da4d5270f00ae2ac",
    ),
    (
        "src/forgeai/cli.py",
        30454,
        "57f50c6c369135ab10a13aaae6bf1f086d4d372e9a8aac2ea049bfbd44da316c",
    ),
    (
        "src/forgeai/config.py",
        14687,
        "08b08afc5c41de582895ac5e4ca58305bb0504b95cfb0d5b9139687052532ebb",
    ),
    (
        "src/forgeai/context.py",
        2904,
        "e1abb7ee63467f254d125c7636b3ad25eae987e1c9963add57eeb113f1804f53",
    ),
    (
        "src/forgeai/installer.py",
        85597,
        "bad15d1a37d0898033e6976605ef19b6f05a4cdd316d0519196663d4bcb306e7",
    ),
    (
        "src/forgeai/installer_gui.py",
        39209,
        "3b734c4ccd15e4c323121ece7b0f821679d4f6aa4f9323f2125c74241d58bbae",
    ),
    (
        "src/forgeai/model.py",
        17915,
        "593e86a3e4cc921147947f0d4ea69a21966f9e776a044eb7bece82feffdadbda",
    ),
    (
        "src/forgeai/runtime.py",
        30844,
        "c6eb713351a21128ab18ae64ca16e3230d5533227925491e6a1259bd02fb366d",
    ),
    (
        "src/forgeai/setup_state.py",
        2480,
        "2b6186e6a1dc5ec68caf203bc4bca89eda2c91447d46e1719a6c09cd7433a132",
    ),
    (
        "src/forgeai/startup.py",
        35697,
        "3adb723b2b8f38bdbda0b28bf385590fa1b2d536f04b3035372ccb2bfd2ab426",
    ),
    (
        "src/forgeai/storage.py",
        9086,
        "d2a619f3f54d68b38319cffd691be297dc30dc746d8b13680be0965e2b85a150",
    ),
    (
        "src/forgeai/task.py",
        22110,
        "135336e19009888cfe9f8c58a2ce81c4557db5446aef764f01acc9b50d508938",
    ),
    (
        "src/forgeai/terminal.py",
        9814,
        "41ca5ec5f892a31cf230b4481ffceaaec3ad8116e0a350590b451b6c341dac9a",
    ),
    (
        "src/forgeai/tools.py",
        18135,
        "a866b77ff882b7acb955acc8465e018c01bfd13026b68533cb898653dfe13fea",
    ),
    (
        "src/forgeai/ui.py",
        121492,
        "22537962ac0aecc2b56857e09f9bfd8b2a707553e838e0e117413f3e639bfd73",
    ),
    (
        "src/forgeai/workspace.py",
        21592,
        "01bc2378d6676d5f74fe75274a9a9ce5785dd55ab622f1660624c7ba1e208d21",
    ),
    (
        "uv.lock",
        52122,
        "d957deaeebe21ad9bf722747e9a9c076e251aaba73a9d55d3d6660c9e544c1b4",
    ),
)
SNAPSHOT_COMMIT = "aa832fb074af96c6d29984f5fba2105d1da729d9"
SNAPSHOT_ARCHIVE_BYTES = 167620
SNAPSHOT_ARCHIVE_SHA256 = (
    "ffac8634a79e34f6f045afcc84f91aa927715cb73306f715ebd04a6b671e4cf5"
)
SNAPSHOT_UNCOMPRESSED_BYTES = 716800
SNAPSHOT_RAW_SHA256 = "880f77f3e252fb93f3422a971adebb388e44c30a510af90b947b76d83249263a"
SNAPSHOT_PAYLOAD_SHA256 = (
    "88e7e92a849ac34b710da7bf12a4af1bd7f84d1072faa2dd78a452c4fd73167f"
)
SNAPSHOT_B64 = ""

INSPECT_ENV_SCRIPT = """
import importlib.metadata as metadata
import json
import platform
from pathlib import Path
import forgeai

names = [
    "ollama", "pathspec", "platformdirs", "prompt-toolkit",
    "pydantic", "rich", "typer",
]
print(json.dumps({
    "python": platform.python_version(),
    "forgeai_version": metadata.version("forgeai"),
    "forgeai_file": str(Path(forgeai.__file__).resolve()),
    "dependencies": {name: metadata.version(name) for name in names},
}))
""".strip()

PRE_MODEL_SCRIPT = """
import json
from forgeai.config import Settings
from forgeai.model import LocalModel, ModelMissing

cfg = Settings(model="gpt-oss:20b", context=8192, temperature=0.1, model_timeout=300)
model = LocalModel(cfg)
result = {
    "settings_model": cfg.model,
    "context": cfg.context,
}
try:
    result["catalog_count"] = len(LocalModel.catalog())
except Exception as exc:
    result["catalog_error"] = type(exc).__name__
try:
    model.check()
    result["missing_model"] = False
except ModelMissing:
    result["missing_model"] = True
    result["exception"] = "ModelMissing"
except Exception as exc:
    result["check_error"] = type(exc).__name__
print(json.dumps(result))
""".strip()


def base_environment():
    return {
        key: os.environ[key]
        for key in ("PATH", "LD_LIBRARY_PATH", "CUDA_VISIBLE_DEVICES")
        if key in os.environ
    }


def kill_process_group(process):
    if os.name == "posix":
        with suppress(ProcessLookupError, PermissionError, OSError):
            os.killpg(process.pid, signal.SIGKILL)
    with suppress(OSError):
        process.kill()


def run_command(command, env, cwd, timeout, deadline, label):
    remaining = deadline - time.monotonic()
    if remaining <= 1:
        raise ProbeFailure(f"{label} deadline exceeded")
    process = None
    try:
        with tempfile.TemporaryFile() as output:
            options = {
                "cwd": str(cwd),
                "env": env,
                "stdin": subprocess.DEVNULL,
                "stdout": output,
                "stderr": subprocess.STDOUT,
            }
            if os.name == "posix":
                options["start_new_session"] = True
            process = subprocess.Popen(command, **options)
            try:
                returncode = process.wait(timeout=min(timeout, remaining))
            except subprocess.TimeoutExpired:
                kill_process_group(process)
                with suppress(subprocess.TimeoutExpired):
                    process.wait(timeout=5)
                raise ProbeFailure(f"{label} timed out") from None
            if returncode != 0:
                raise ProbeFailure(f"{label} failed ({returncode})")
            output.seek(0)
            raw = output.read(COMMAND_OUTPUT_LIMIT + 1)
            if len(raw) > COMMAND_OUTPUT_LIMIT:
                raise ProbeFailure(f"{label} output exceeded limit")
            return raw.decode("utf-8", "replace")
    except ProbeFailure:
        raise
    except OSError:
        raise ProbeFailure(f"{label} could not start") from None
    finally:
        if process is not None and process.poll() is None:
            kill_process_group(process)
            with suppress(subprocess.TimeoutExpired):
                process.wait(timeout=5)


def last_json_line(output):
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if not lines or len(lines[-1]) > 65536:
        raise ProbeFailure("Expected bounded JSON output")
    try:
        value = json.loads(lines[-1])
    except ValueError:
        raise ProbeFailure("Invalid JSON output") from None
    if not isinstance(value, dict):
        raise ProbeFailure("Expected JSON object output")
    return value


def extract_tar_gz(archive, destination, deadline, label):
    if time.monotonic() >= deadline:
        raise ProbeFailure(f"{label} deadline exceeded")
    destination.mkdir(parents=True, exist_ok=True)
    try:
        with tarfile.open(archive, "r:gz") as bundle:
            bundle.extractall(destination, filter="data")
    except (tarfile.TarError, OSError, EOFError):
        raise ProbeFailure(f"{label} extraction failed") from None
    if time.monotonic() >= deadline:
        raise ProbeFailure(f"{label} deadline exceeded")


def _uv_environment(live_root, python_install, venv):
    paths = {}
    for name in ("uv-home", "tmp", "uv-cache"):
        target = live_root / name
        target.mkdir(parents=True, exist_ok=True)
        paths[name] = target
    env = base_environment()
    env.update(
        HOME=str(paths["uv-home"]),
        TMPDIR=str(paths["tmp"]),
        UV_PYTHON_INSTALL_DIR=str(python_install),
        UV_PROJECT_ENVIRONMENT=str(venv),
        UV_CACHE_DIR=str(paths["uv-cache"]),
        UV_PYTHON_DOWNLOADS="never",
        # uv 0.13.10 rejects --managed-python together with --python-preference
        # (including UV_PYTHON_PREFERENCE). Selection uses the explicit CLI flags.
        UV_NO_PROGRESS="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    return env


def _uv_find_command(uv_bin):
    return [
        str(uv_bin),
        "python",
        "find",
        "--managed-python",
        "--no-python-downloads",
        PYTHON_VERSION,
    ]


def _uv_sync_command(uv_bin, found_python):
    return [
        str(uv_bin),
        "sync",
        "--locked",
        "--no-dev",
        "--python",
        str(found_python),
        "--managed-python",
        "--no-python-downloads",
        "--no-progress",
    ]


def provision_environment(live_root, snapshot_root, deadline, section):
    """Verify committed source, official uv and isolated managed Python 3.12."""
    live_root = Path(live_root)
    snapshot_root = Path(snapshot_root)
    section.clear()
    section["stage"] = "snapshot"
    live_root.mkdir(parents=True, exist_ok=True)
    live_resolved = live_root.resolve()
    snapshot_resolved = snapshot_root.resolve()
    if (
        snapshot_resolved == live_resolved
        or not snapshot_resolved.is_relative_to(live_resolved)
        or snapshot_root.exists()
        or snapshot_root.is_symlink()
    ):
        raise ProbeFailure("Unsafe snapshot destination")
    started = time.monotonic()
    snapshot = extract_snapshot(snapshot_root)
    section["snapshot"] = snapshot
    tools = live_root / "tools"
    tools.mkdir()

    section["stage"] = "download_uv"
    uv_archive = tools / "uv.tar.gz"
    uv_download = download_verified(
        UV_URL,
        uv_archive,
        UV_ARCHIVE_SIZE,
        UV_ARCHIVE_SHA256,
        deadline,
        timeout=25,
        attempts=3,
    )
    section["uv"] = {
        "version": UV_VERSION,
        "archive_bytes": uv_download["bytes"],
        "archive_sha256": uv_download["sha256"],
        "download_seconds": uv_download["download_seconds"],
    }
    section["stage"] = "extract_uv"
    uv_extract = tools / "uv"
    extract_tar_gz(uv_archive, uv_extract, deadline, "uv")
    uv_bin = next(
        (
            path
            for path in uv_extract.rglob("uv")
            if path.is_file() and not path.is_symlink()
        ),
        None,
    )
    if uv_bin is None or not uv_bin.resolve().is_relative_to(live_root.resolve()):
        raise ProbeFailure("uv executable missing after extraction")
    uv_bin.chmod(0o755)
    uv_version_output = run_command(
        [str(uv_bin), "--version"],
        base_environment(),
        live_root,
        30,
        deadline,
        "uv version",
    )
    if uv_version_output.split()[:2] != ["uv", UV_VERSION]:
        raise ProbeFailure("Unexpected uv version")
    section["uv"]["verified"] = True

    section["stage"] = "download_python"
    python_archive = tools / "python.tar.gz"
    python_download = download_verified(
        PYTHON_URL,
        python_archive,
        PYTHON_ARCHIVE_SIZE,
        PYTHON_ARCHIVE_SHA256,
        deadline,
        timeout=25,
        attempts=3,
    )
    section["python"] = {
        "version": PYTHON_VERSION,
        "archive_bytes": python_download["bytes"],
        "archive_sha256": python_download["sha256"],
        "download_seconds": python_download["download_seconds"],
    }
    section["stage"] = "extract_python"
    python_extract = tools / "python-extract"
    extract_tar_gz(python_archive, python_extract, deadline, "Python")
    source_tree = python_extract / "python"
    if not (source_tree / "bin/python3.12").is_file():
        raise ProbeFailure("Managed Python layout unexpected")
    python_install = live_root / "python-install"
    python_install.mkdir()
    managed_directory = python_install / f"cpython-{PYTHON_VERSION}-linux-x86_64-gnu"
    shutil.move(str(source_tree), str(managed_directory))
    venv = live_root / "venv"
    env = _uv_environment(live_root, python_install, venv)

    section["stage"] = "find_python"
    found_output = run_command(
        _uv_find_command(uv_bin),
        env,
        snapshot_root,
        60,
        deadline,
        "uv python find",
    )
    found_lines = [line.strip() for line in found_output.splitlines() if line.strip()]
    if not found_lines:
        raise ProbeFailure("Managed Python was not found")
    found_python = Path(found_lines[-1])
    if not found_python.is_file() or not found_python.resolve().is_relative_to(
        managed_directory.resolve()
    ):
        raise ProbeFailure("Managed Python path escaped isolated directory")
    version_output = run_command(
        [str(found_python), "--version"],
        env,
        live_root,
        30,
        deadline,
        "Python version",
    ).strip()
    if version_output != f"Python {PYTHON_VERSION}":
        raise ProbeFailure("Unexpected managed Python version")
    section["python"]["version_output"] = version_output
    section["python"]["managed_path_verified"] = True

    section["stage"] = "sync"
    # The committed uv.lock does not carry the build backend; uv fetches this
    # pinned requirement from PyPI during root-project build isolation.
    section["build_backend"] = {
        "requirement": BUILD_BACKEND_REQUIREMENT,
        "role": "root_project_build_isolation",
        "in_uv_lock": False,
        "source": "pypi_during_uv_sync",
        "network_required": True,
        "succeeded": False,
    }
    run_command(
        _uv_sync_command(uv_bin, found_python),
        env,
        snapshot_root,
        240,
        deadline,
        "uv sync",
    )
    section["build_backend"]["succeeded"] = True
    venv_python = venv / "bin/python"
    if not venv_python.is_file():
        raise ProbeFailure("Isolated virtual environment missing")
    section["stage"] = "check_dependencies"
    run_command(
        [str(uv_bin), "pip", "check", "--python", str(venv_python)],
        env,
        snapshot_root,
        60,
        deadline,
        "uv pip check",
    )
    inspect_output = run_command(
        [str(venv_python), "-c", INSPECT_ENV_SCRIPT],
        env,
        live_root,
        60,
        deadline,
        "Environment inspection",
    )
    inspected = last_json_line(inspect_output)
    forgeai_file = Path(str(inspected.get("forgeai_file", "")))
    try:
        import_inside = forgeai_file.resolve(strict=True).is_relative_to(
            snapshot_root.resolve(strict=True)
        )
    except (OSError, RuntimeError):
        import_inside = False
    if (
        inspected.get("python") != PYTHON_VERSION
        or inspected.get("forgeai_version") != EXPECTED_FORGEAI_VERSION
        or inspected.get("dependencies") != EXPECTED_DEPENDENCIES
        or not import_inside
    ):
        raise ProbeFailure("Isolated environment verification mismatch")
    section["environment"] = {
        "python": inspected["python"],
        "forgeai_version": inspected["forgeai_version"],
        "dependencies": inspected["dependencies"],
        "dependencies_compatible": True,
        "forgeai_import_inside_snapshot": True,
    }

    section["stage"] = "pre_model_forgeai"
    pre_output = run_command(
        [str(venv_python), "-c", PRE_MODEL_SCRIPT],
        env,
        live_root,
        45,
        deadline,
        "ForgeAI pre-model compatibility",
    )
    pre = last_json_line(pre_output)
    pre_ok = (
        pre.get("settings_model") == MODEL_NAME
        and pre.get("context") == 8192
        and pre.get("catalog_count") == 0
        and pre.get("missing_model") is True
        and pre.get("exception") == "ModelMissing"
    )
    section["pre_model_compatibility"] = {
        "pass": pre_ok,
        "settings_model": pre.get("settings_model"),
        "context": pre.get("context"),
        "catalog_count": pre.get("catalog_count"),
        "missing_model": pre.get("missing_model"),
        "exception": pre.get("exception"),
    }
    if not pre_ok:
        raise ProbeFailure("ForgeAI pre-model compatibility gate failed")
    section["stage"] = "ready"
    section["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return {
        "uv_bin": str(uv_bin),
        "venv_python": str(venv_python),
        "env": env,
        "snapshot_root": str(snapshot_root),
    }


class RetryablePull(OSError):
    """A transient pull transport failure, safe to retry once."""


def _pull_once(progress, section, deadline, *, paired=False):
    connection = HTTPConnection(HOST, PORT, timeout=60)
    succeeded = False
    try:
        body = json.dumps(
            {"model": PAIR_NAME if paired else MODEL_NAME, "stream": True}
        )
        connection.request(
            "POST",
            "/api/pull",
            body,
            {"Content-Type": "application/json", "Accept": "application/x-ndjson"},
        )
        response = connection.getresponse()
        if response.status != 200:
            if response.status >= 500:
                raise RetryablePull("Runtime pull service unavailable")
            raise ProbeFailure(f"Ollama pull failed with HTTP {response.status}")
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError()
            raw = response.readline(65537)
            if not raw:
                break
            if len(raw) > 65536:
                raise ValueError("Oversized pull line")
            try:
                update = json.loads(raw.decode("utf-8"))
            except (UnicodeError, ValueError):
                raise ValueError("Invalid pull response") from None
            if not isinstance(update, dict):
                raise ProbeFailure("Invalid pull response")
            if update.get("error"):
                section["registry_error_reported"] = True
                raise ProbeFailure("Ollama registry rejected the model download")
            status = update.get("status")
            if isinstance(status, str):
                section["last_status"] = next(
                    (
                        label
                        for label in (
                            "pulling manifest",
                            "pulling",
                            "verifying",
                            "writing manifest",
                            "success",
                        )
                        if status.startswith(label)
                    ),
                    "other",
                )
                if status == "success":
                    succeeded = True
            digest = update.get("digest")
            if isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                total = update.get("total")
                completed = update.get("completed")
                slot = progress.setdefault(digest, {"total": 0, "completed": 0})
                if type(total) is int and total >= 0:
                    slot["total"] = max(slot["total"], total)
                if type(completed) is int and completed >= 0:
                    slot["completed"] = max(slot["completed"], completed)
        if not succeeded:
            raise RetryablePull("Model pull stream ended before success")
    except ProbeFailure:
        raise
    except RetryablePull:
        raise
    except (TimeoutError, HTTPException):
        raise RetryablePull("Model pull transport interrupted") from None
    except OSError:
        raise RetryablePull("Model pull connection interrupted") from None
    finally:
        connection.close()
    return True


def pull_model(section, deadline):
    """Stream only gpt-oss:20b; controlled retry once on transport failures."""
    pull_deadline = deadline - TEST_RESERVE_SECONDS
    started = time.monotonic()
    section["stage"] = "pull"
    if pull_deadline - started < 5:
        raise ProbeFailure("Insufficient time remains for model download")
    progress = {}
    attempts = 0
    last_error = ""
    while attempts < 2:
        attempts += 1
        try:
            _pull_once(progress, section, pull_deadline)
            last_error = ""
            break
        except ProbeFailure:
            raise
        except (RetryablePull, ValueError) as exc:
            last_error = type(exc).__name__
            if attempts >= 2 or time.monotonic() + 5 >= pull_deadline:
                break
            time.sleep(min(2, max(0, pull_deadline - time.monotonic())))
        finally:
            section["pull_attempts"] = attempts
            section["pull_seconds"] = round(time.monotonic() - started, 3)
            section["reported_bytes"] = sum(
                slot["completed"] for slot in progress.values()
            )
    if last_error:
        raise ProbeFailure(f"Model download failed ({last_error})")
    model_digest = "sha256:" + MODEL_LAYER_SHA256
    section["model_layer_reported_bytes"] = progress.get(model_digest, {}).get(
        "completed", 0
    )
    section["model_layer_total_bytes"] = progress.get(model_digest, {}).get("total", 0)
    section["distinct_digests"] = len(progress)
    section["success"] = True


def _sha256_file(path, deadline):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(4 * 1024 * 1024):
            if time.monotonic() > deadline:
                raise ProbeFailure("Local model verification deadline exceeded")
            size += len(block)
            digest.update(block)
    return size, digest.hexdigest()


def _blob_path(home, digest):
    prefix, _, value = digest.partition(":")
    if prefix != "sha256" or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ProbeFailure("Unexpected blob digest")
    return Path(home) / "models" / "blobs" / ("sha256-" + value)


def _checked_model_directory(path, message):
    try:
        info = path.lstat()
    except OSError:
        raise ProbeFailure(message) from None
    if path.is_symlink() or not stat.S_ISDIR(info.st_mode):
        raise ProbeFailure(message)


def _load_local_manifest(home, *, paired=False):
    expected_digest = PAIR_MANIFEST_SHA256 if paired else MODEL_MANIFEST_SHA256
    family, tag = (PAIR_NAME if paired else MODEL_NAME).split(":")
    models = Path(home) / "models"
    _checked_model_directory(models, "Unsafe local model directory")
    blobs = models / "blobs"
    _checked_model_directory(blobs, "Unsafe local blob directory")
    v2_path = models / "manifests-v2" / "ollama.com" / "library" / family / tag
    legacy_path = models / "manifests" / "registry.ollama.ai" / "library" / family / tag

    def exists(path):
        try:
            path.lstat()
            return True
        except FileNotFoundError:
            return False
        except OSError:
            raise ProbeFailure("Local model manifest missing or invalid") from None

    if exists(v2_path):
        path, is_v2 = v2_path, True
    elif exists(legacy_path):
        path, is_v2 = legacy_path, False
    else:
        raise ProbeFailure("Local model manifest missing or invalid")
    current = models
    for part in path.relative_to(models).parts[:-1]:
        current = current / part
        _checked_model_directory(current, "Unsafe local model manifest directory")
    try:
        info = path.lstat()
    except OSError:
        raise ProbeFailure("Local model manifest missing or invalid") from None
    if stat.S_ISLNK(info.st_mode):
        if not is_v2:
            raise ProbeFailure("Unsafe local model manifest")
        try:
            target = os.readlink(path)
        except OSError:
            raise ProbeFailure("Unsafe local model manifest") from None
        expected_blob = blobs / ("sha256-" + expected_digest)
        parent_depth = len(path.relative_to(models).parts) - 1
        canonical_target = "/".join(
            [".."] * parent_depth + ["blobs", "sha256-" + expected_digest]
        )
        if (
            not isinstance(target, str)
            or not target
            or "\\" in target
            or "\x00" in target
            or os.path.isabs(target)
            or target != canonical_target
        ):
            raise ProbeFailure("Unsafe local model manifest link")
        try:
            blob_info = expected_blob.lstat()
        except OSError:
            raise ProbeFailure("Local model manifest missing or invalid") from None
        if (
            expected_blob.is_symlink()
            or not stat.S_ISREG(blob_info.st_mode)
            or blob_info.st_size > 65536
        ):
            raise ProbeFailure("Unsafe local model manifest blob")
        try:
            raw = expected_blob.read_bytes()
        except OSError:
            raise ProbeFailure("Local model manifest missing or invalid") from None
        if (
            len(raw) != blob_info.st_size
            or hashlib.sha256(raw).hexdigest() != expected_digest
        ):
            raise ProbeFailure("Local model manifest digest mismatch")
        layout = "v2_symlink"
    elif stat.S_ISREG(info.st_mode):
        if info.st_nlink != 1 or info.st_size > 65536:
            raise ProbeFailure("Unsafe local model manifest")
        try:
            raw = path.read_bytes()
        except OSError:
            raise ProbeFailure("Local model manifest missing or invalid") from None
        if (
            len(raw) != info.st_size
            or hashlib.sha256(raw).hexdigest() != expected_digest
        ):
            raise ProbeFailure("Local model manifest digest mismatch")
        layout = "v2_copy" if is_v2 else "legacy"
    else:
        raise ProbeFailure("Unsafe local model manifest")
    try:
        local_manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise ProbeFailure("Local model manifest missing or invalid") from None
    if not paired and local_manifest != EXPECTED_MANIFEST:
        raise ProbeFailure("Local model manifest differs from official manifest")
    return layout, raw


def verify_model(home, section, deadline):
    """Verify pulled blobs, official identity, tag, license and show metadata."""
    section["stage"] = "verify_local"
    layout, raw_manifest = _load_local_manifest(home)

    expected_blobs = {
        "model": (MODEL_LAYER_SHA256, MODEL_BLOB_SIZE),
        "template": (MODEL_TEMPLATE_SHA256, 7240),
        "license": (MODEL_LICENSE_SHA256, MODEL_LICENSE_SIZE),
        "params": (MODEL_PARAMS_SHA256, 18),
        "config": (MODEL_CONFIG_SHA256, MODEL_CONFIG_SIZE),
    }
    verified = {}
    blob_bytes = 0
    config_content_match = False
    license_apache = False
    for label, (expected_hex, expected_size) in expected_blobs.items():
        if time.monotonic() > deadline:
            raise ProbeFailure("Model verification deadline exceeded")
        path = _blob_path(home, "sha256:" + expected_hex)
        try:
            stat = path.lstat()
            if path.is_symlink() or not path.is_file() or stat.st_nlink != 1:
                raise ProbeFailure(f"Unsafe {label} blob")
            if stat.st_size != expected_size:
                raise ProbeFailure(f"{label} blob size mismatch")
            if label in ("config", "license", "params"):
                data = path.read_bytes()
                actual_size, actual_hash = len(data), hashlib.sha256(data).hexdigest()
            else:
                actual_size, actual_hash = _sha256_file(path, deadline)
        except OSError:
            raise ProbeFailure(f"{label} blob missing or unreadable") from None
        ok = actual_size == expected_size and actual_hash == expected_hex
        verified[label] = ok
        blob_bytes += actual_size
        if not ok:
            raise ProbeFailure(f"{label} blob digest mismatch")
        if label == "config":
            try:
                config_content_match = (
                    json.loads(data.decode("utf-8")) == EXPECTED_CONFIG
                )
            except (UnicodeError, ValueError):
                config_content_match = False
        if label == "license":
            license_apache = (
                b"Apache License" in data
                and b"Version 2.0" in data
                and b"http://www.apache.org/licenses/" in data
            )
    if not config_content_match or not license_apache:
        raise ProbeFailure("Official config or license content mismatch")
    section["local"] = {
        "manifest_semantic_match": True,
        "manifest_raw_sha256": MODEL_MANIFEST_SHA256,
        "manifest_layout": layout,
        "manifest_file_bytes": len(raw_manifest),
        "manifest_digest": MODEL_MANIFEST_SHA256,
        "model_blob_verified": verified["model"],
        "template_verified": verified["template"],
        "license_verified": verified["license"],
        "params_verified": verified["params"],
        "config_verified": verified["config"],
        "config_content_match": config_content_match,
        "license_apache_2_0": license_apache,
        "all_blobs_verified": all(verified.values()),
        "blob_count": len(verified),
        "blob_bytes": blob_bytes,
        "model_blob_bytes": MODEL_BLOB_SIZE,
    }

    section["stage"] = "verify_tag"
    status, tags = safe_api("tags", timeout=REQUEST_TIMEOUT_SECONDS, deadline=deadline)
    models = tags.get("models") if isinstance(tags, dict) else None
    entry = (
        next(
            (
                item
                for item in models
                if isinstance(item, dict) and item.get("name") == MODEL_NAME
            ),
            None,
        )
        if isinstance(models, list)
        else None
    )
    if status != 200 or entry is None or len(models) != 1:
        raise ProbeFailure("Pulled model tag missing")
    details = entry.get("details") if isinstance(entry.get("details"), dict) else {}
    tag_digest = entry.get("digest")
    normalized_digest = (
        tag_digest.removeprefix("sha256:").lower()
        if isinstance(tag_digest, str)
        else ""
    )
    tag_size = entry.get("size")
    tag = {
        "name": MODEL_NAME,
        "present": True,
        "local_only": not entry.get("remote_model") and not entry.get("remote_host"),
        "digest_matches": normalized_digest == MODEL_MANIFEST_SHA256,
        "size_bytes": tag_size if type(tag_size) is int else 0,
        "family": details.get("family")
        if isinstance(details.get("family"), str)
        else "",
        "parameter_size": (
            details.get("parameter_size")
            if isinstance(details.get("parameter_size"), str)
            else ""
        ),
        "quantization": (
            details.get("quantization_level")
            if isinstance(details.get("quantization_level"), str)
            else ""
        ),
        "format": details.get("format")
        if isinstance(details.get("format"), str)
        else "",
    }
    tag_ok = (
        tag["local_only"]
        and tag["digest_matches"]
        and tag["size_bytes"] > 0
        and tag["family"] == "gpt-oss"
        and tag["parameter_size"] == "20.9B"
        and tag["quantization"] == "MXFP4"
        and tag["format"] == "gguf"
    )
    section["tag"] = tag
    if not tag_ok:
        raise ProbeFailure("Model tag identity mismatch")

    section["stage"] = "verify_show"
    status, show = safe_api("show", {"model": MODEL_NAME}, deadline=deadline)
    if status != 200 or not isinstance(show, dict):
        raise ProbeFailure("Model show metadata unavailable")
    capabilities = show.get("capabilities")
    capabilities = (
        sorted(item for item in capabilities if isinstance(item, str))
        if isinstance(capabilities, list)
        else []
    )
    thinking = show.get("thinking")
    thinking_values = (
        thinking.get("values")
        if isinstance(thinking, dict) and isinstance(thinking.get("values"), list)
        else []
    )
    thinking_default = thinking.get("default") if isinstance(thinking, dict) else None
    licenses = show.get("licenses")
    licenses_count = len(licenses) if isinstance(licenses, list) else 0
    show_details = show.get("details") if isinstance(show.get("details"), dict) else {}
    requires = show.get("requires") if isinstance(show.get("requires"), str) else ""
    show_summary = {
        "local_only": not show.get("remote_model") and not show.get("remote_host"),
        "capabilities": capabilities,
        "thinking_values": thinking_values,
        "thinking_default": thinking_default,
        "licenses_count": licenses_count,
        "family": (
            show_details.get("family")
            if isinstance(show_details.get("family"), str)
            else ""
        ),
        "parameter_size": (
            show_details.get("parameter_size")
            if isinstance(show_details.get("parameter_size"), str)
            else ""
        ),
        "quantization": (
            show_details.get("quantization_level")
            if isinstance(show_details.get("quantization_level"), str)
            else ""
        ),
        "requires": requires[:40],
    }
    show_ok = (
        show_summary["local_only"]
        and {"completion", "tools", "thinking"} <= set(capabilities)
        and thinking_values == list(EFFORT_LEVELS)
        and thinking_default == "medium"
        and licenses_count >= 1
        and show_summary["family"] == "gpt-oss"
        and show_summary["parameter_size"] == "20.9B"
        and show_summary["quantization"] == "MXFP4"
    )
    section["show"] = show_summary
    if not show_ok:
        raise ProbeFailure("Model show capabilities or thinking metadata mismatch")

    section["stage"] = "check_cold_start"
    status, ps = safe_api("ps", timeout=REQUEST_TIMEOUT_SECONDS, deadline=deadline)
    ps_models = ps.get("models") if isinstance(ps, dict) else None
    cold_empty = status == 200 and ps_models == []
    section["ps_before_cold_empty"] = cold_empty
    if not cold_empty:
        raise ProbeFailure("Model was unexpectedly loaded before cold run")
    section["quantization"] = "MXFP4"
    section["format"] = "gguf"
    section["license"] = "Apache-2.0"
    section["stage"] = "verified"
    return section


class Telemetry:
    """Poll GPU stats and system RAM while inference is active. Never logs raw output."""

    def __init__(self, deadline, interval=1.0):
        self.deadline = deadline
        self.interval = interval
        self.stop_event = threading.Event()
        self.thread = None
        self.lock = threading.Lock()
        self.samples = 0
        self.gpus = {}
        self.min_ram_available = None
        self.max_ram_used = None
        self.first_memory = {}
        self.last_memory = {}
        self.error = None
        self.query_errors = 0
        self.last_query_error = None

    @staticmethod
    def _query_gpus():
        output = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=index,utilization.gpu,utilization.memory,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=4,
            stderr=subprocess.DEVNULL,
        )
        rows = []
        for line in output.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) != 5:
                continue
            try:
                index = int(parts[0])
                util = int(float(parts[1]))
                mem_util = int(float(parts[2]))
                used = int(parts[3]) * 1024 * 1024
                total = int(parts[4]) * 1024 * 1024
            except ValueError:
                continue
            if index >= 0 and 0 <= util <= 100 and 0 <= mem_util <= 100 and total > 0:
                rows.append((index, util, mem_util, used, total))
        return rows

    @staticmethod
    def _ram():
        memory = {}
        for row in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            key, value, *_ = row.split()
            if key in ("MemTotal:", "MemAvailable:"):
                memory[key[:-1]] = int(value) * 1024
        return memory.get("MemTotal", 0), memory.get("MemAvailable", 0)

    def _loop(self):
        while not self.stop_event.is_set() and time.monotonic() < self.deadline:
            try:
                gpus = self._query_gpus()
                total_ram, available = self._ram()
                if {row[0] for row in gpus} != {0, 1} or not (
                    0 < available <= total_ram
                ):
                    raise ProbeFailure("Incomplete telemetry")
                with self.lock:
                    self.error = None
                    self.samples += 1
                    for index, util, mem_util, used, total in gpus:
                        slot = self.gpus.setdefault(
                            index,
                            {
                                "max_util": 0,
                                "util_sum": 0,
                                "max_mem_util": 0,
                                "max_used": 0,
                                "total": total,
                                "count": 0,
                            },
                        )
                        slot["max_util"] = max(slot["max_util"], util)
                        slot["util_sum"] += util
                        slot["max_mem_util"] = max(slot["max_mem_util"], mem_util)
                        slot["max_used"] = max(slot["max_used"], used)
                        slot["total"] = total
                        slot["count"] += 1
                        self.first_memory.setdefault(index, used)
                        self.last_memory[index] = used
                    if available:
                        self.min_ram_available = (
                            available
                            if self.min_ram_available is None
                            else min(self.min_ram_available, available)
                        )
                    if total_ram and available:
                        used_ram = max(0, total_ram - available)
                        self.max_ram_used = (
                            used_ram
                            if self.max_ram_used is None
                            else max(self.max_ram_used, used_ram)
                        )
            except Exception as exc:  # noqa: BLE001 - sanitized telemetry error
                with self.lock:
                    self.query_errors += 1
                    self.last_query_error = type(exc).__name__
                    if self.samples == 0:
                        self.error = type(exc).__name__
            self.stop_event.wait(self.interval)

    def start(self):
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        return self

    def wait_started(self, timeout=8.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with self.lock:
                if self.samples > 0:
                    return True
            time.sleep(0.1)
        return False

    def stop(self):
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(timeout=6)
        return self.summary()

    def summary(self):
        with self.lock:
            gpus = []
            activity = False
            for index in sorted(self.gpus):
                slot = self.gpus[index]
                baseline = self.first_memory.get(index, 0)
                final = self.last_memory.get(index, baseline)
                delta = max(0, slot["max_used"] - baseline)
                if delta > 1024**3 and slot["max_util"] > 0:
                    activity = True
                gpus.append(
                    {
                        "index": index,
                        "samples": slot["count"],
                        "max_util_percent": slot["max_util"],
                        "avg_util_percent": round(slot["util_sum"] / slot["count"], 2)
                        if slot["count"]
                        else 0,
                        "max_memory_util_percent": slot["max_mem_util"],
                        "baseline_memory_bytes": baseline,
                        "last_memory_bytes": final,
                        "max_memory_used_bytes": slot["max_used"],
                        "memory_delta_bytes": delta,
                        "total_memory_bytes": slot["total"],
                    }
                )
            return {
                "samples": self.samples,
                "interval_seconds": self.interval,
                "gpus": gpus,
                "gpu_activity_verified": activity,
                "min_ram_available_bytes": self.min_ram_available or 0,
                "max_ram_used_bytes": self.max_ram_used or 0,
                "query_errors": self.query_errors,
                "last_query_error": self.last_query_error,
                "error": self.error,
            }


MOCK_ADD_TOOL = {
    "type": "function",
    "function": {
        "name": "mock_add",
        "description": "Add two integers and return their sum.",
        "parameters": {
            "type": "object",
            "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
            "required": ["a", "b"],
        },
    },
}
JSON_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "integer"}},
    "required": ["answer"],
    "additionalProperties": False,
}


def _chat_body(messages, *, think, tools=None, schema=None, num_predict, stream):
    body = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": stream,
        "options": {
            "num_ctx": 8192,
            "temperature": 0.1,
            "num_predict": num_predict,
        },
        "keep_alive": "10m",
    }
    if think is not None:
        body["think"] = think
    if tools:
        body["tools"] = tools
    if schema is not None:
        body["format"] = schema
    return body


def _duration_seconds(done, key):
    value = done.get(key)
    if type(value) is not int or value < 0:
        return None
    return round(value / 1_000_000_000, 3)


def _rate(count, duration_ns):
    if type(count) is not int or count <= 0:
        return None
    if type(duration_ns) is not int or duration_ns <= 0:
        return None
    return round(count * 1_000_000_000 / duration_ns, 2)


def _metrics(done, wall, ttft, chunks):
    prompt_count = done.get("prompt_eval_count")
    prompt_duration = done.get("prompt_eval_duration")
    eval_count = done.get("eval_count")
    eval_duration = done.get("eval_duration")
    return {
        "wall_seconds": round(wall, 3),
        "ttft_seconds": round(ttft, 3) if ttft is not None else None,
        "stream_chunks": chunks,
        "load_seconds": _duration_seconds(done, "load_duration"),
        "total_seconds": _duration_seconds(done, "total_duration"),
        "prompt_eval_seconds": _duration_seconds(done, "prompt_eval_duration"),
        "prompt_eval_count": prompt_count if type(prompt_count) is int else 0,
        "prompt_eval_rate_tokens_per_s": _rate(prompt_count, prompt_duration),
        "eval_seconds": _duration_seconds(done, "eval_duration"),
        "eval_count": eval_count if type(eval_count) is int else 0,
        "eval_rate_tokens_per_s": _rate(eval_count, eval_duration),
        "done_reason": done.get("done_reason")
        if isinstance(done.get("done_reason"), str)
        else None,
    }


def _merge_tool_calls(target, incoming):
    known = {
        item.get("id")
        for item in target
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    for call in incoming:
        if not isinstance(call, dict):
            target.append(call)
            continue
        identifier = call.get("id")
        if isinstance(identifier, str) and identifier in known:
            continue
        target.append(call)
        if isinstance(identifier, str):
            known.add(identifier)


def _request_timeout(deadline, requested=180):
    remaining = deadline - time.monotonic()
    if remaining <= 6:
        raise ProbeFailure("Insufficient time for model request")
    return min(requested, max(5, remaining - 5))


def chat_call(
    messages,
    *,
    think,
    deadline,
    num_predict=384,
    stream=False,
    tools=None,
    schema=None,
    requested_timeout=180,
):
    timeout = _request_timeout(deadline, requested_timeout)
    body = _chat_body(
        messages,
        think=think,
        tools=tools,
        schema=schema,
        num_predict=num_predict,
        stream=stream,
    )
    started_wall = time.perf_counter()
    started_mono = time.monotonic()
    if not stream:
        status, data = safe_api(
            "chat",
            body,
            timeout=timeout,
            attempts=1,
            deadline=deadline,
        )
        wall = time.perf_counter() - started_wall
        if status != 200 or not isinstance(data, dict):
            raise ProbeFailure(f"Chat request failed with HTTP {status}")
        if data.get("done") is not True or not isinstance(data.get("message"), dict):
            raise ProbeFailure("Chat response incomplete")
        if data.get("done_reason") != "stop":
            raise ProbeFailure("Generation truncated or interrupted")
        message = data["message"]
        calls = message.get("tool_calls")
        metrics = _metrics(data, wall, None, 1)
        metrics["num_predict"] = body["options"]["num_predict"]
        metrics["think"] = think
        return {
            "content": message.get("content")
            if isinstance(message.get("content"), str)
            else "",
            "thinking": message.get("thinking")
            if isinstance(message.get("thinking"), str)
            else "",
            "calls": list(calls) if isinstance(calls, list) else [],
            "metrics": metrics,
        }

    connection = HTTPConnection(HOST, PORT, timeout=timeout)
    try:
        connection.request(
            "POST",
            "/api/chat",
            json.dumps(body),
            {"Content-Type": "application/json", "Accept": "application/x-ndjson"},
        )
        response = connection.getresponse()
        if response.status != 200:
            response.read(4096)
            raise ProbeFailure(f"Chat request failed with HTTP {response.status}")
        content_parts = []
        thinking_parts = []
        calls = []
        done = None
        chunks = 0
        ttft = None
        local_end = min(deadline, started_mono + timeout)
        while True:
            if time.monotonic() > local_end:
                raise ProbeFailure("Streaming chat deadline exceeded")
            raw = response.readline(65537)
            if not raw:
                break
            if len(raw) > 65536:
                raise ProbeFailure("Oversized streaming chunk")
            if not raw.strip():
                continue
            try:
                chunk = json.loads(raw.decode("utf-8"))
            except (UnicodeError, ValueError):
                raise ProbeFailure("Invalid streaming chunk") from None
            if not isinstance(chunk, dict):
                raise ProbeFailure("Invalid streaming chunk")
            if chunk.get("error"):
                raise ProbeFailure("Chat stream reported an error")
            chunks += 1
            message = chunk.get("message")
            if not isinstance(message, dict):
                message = {}
            piece = (
                message.get("content")
                if isinstance(message.get("content"), str)
                else ""
            )
            think_piece = (
                message.get("thinking")
                if isinstance(message.get("thinking"), str)
                else ""
            )
            incoming = message.get("tool_calls")
            if isinstance(incoming, list) and incoming:
                _merge_tool_calls(calls, incoming)
            if piece:
                content_parts.append(piece)
            if think_piece:
                thinking_parts.append(think_piece)
            if (piece or think_piece or incoming) and ttft is None:
                ttft = time.perf_counter() - started_wall
            if chunk.get("done") is True:
                done = chunk
                break
        wall = time.perf_counter() - started_wall
        if done is None:
            raise ProbeFailure("Stream ended before completion")
        if done.get("done_reason") != "stop":
            raise ProbeFailure("Stream truncated or interrupted")
        metrics = _metrics(done, wall, ttft, chunks)
        metrics["num_predict"] = body["options"]["num_predict"]
        metrics["think"] = think
        return {
            "content": "".join(content_parts),
            "thinking": "".join(thinking_parts),
            "calls": calls,
            "metrics": metrics,
        }
    except (OSError, HTTPException, ValueError, TimeoutError) as exc:
        raise ProbeFailure(f"Chat transport failed ({type(exc).__name__})") from None
    finally:
        connection.close()


def _strip_code_fence(text):
    value = text.strip()
    if value.startswith("```"):
        lines = value.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        value = "\n".join(lines).strip()
    return value


def _validated_calls(calls):
    parsed = []
    for raw in calls:
        if not isinstance(raw, dict):
            return None
        identifier = raw.get("id")
        function = raw.get("function")
        if (
            not isinstance(identifier, str)
            or not re.fullmatch(r"[\w.-]{1,128}", identifier)
            or not isinstance(function, dict)
            or not isinstance(function.get("name"), str)
            or not isinstance(function.get("arguments"), dict)
        ):
            return None
        parsed.append(
            {
                "id": identifier,
                "name": function["name"],
                "arguments": function["arguments"],
            }
        )
    return parsed


def _integer_args(arguments, keys):
    if not isinstance(arguments, dict) or set(arguments) != set(keys):
        return None
    values = {}
    for key in keys:
        value = arguments.get(key)
        if type(value) is not int or abs(value) > 1000:
            return None
        values[key] = value
    return values


def capture_ps(deadline=None):
    status, data = safe_api("ps", timeout=REQUEST_TIMEOUT_SECONDS, deadline=deadline)
    if status != 200 or not isinstance(data, dict):
        raise ProbeFailure("Ollama process status unavailable")
    models = data.get("models")
    if not isinstance(models, list):
        raise ProbeFailure("Invalid Ollama process status")
    entry = next(
        (
            item
            for item in models
            if isinstance(item, dict) and item.get("name") == MODEL_NAME
        ),
        None,
    )
    if entry is None:
        return {
            "loaded": False,
            "size_bytes": 0,
            "size_vram_bytes": 0,
            "context_length": 0,
            "runner": "",
        }
    size = entry.get("size")
    vram = entry.get("size_vram")
    context_length = entry.get("context_length")
    runner = entry.get("runner")
    return {
        "loaded": True,
        "size_bytes": size if type(size) is int else 0,
        "size_vram_bytes": vram if type(vram) is int else 0,
        "context_length": context_length if type(context_length) is int else 0,
        "runner": runner[:40] if isinstance(runner, str) else "",
    }


def run_standalone(deadline, telemetry, thinking_values, thinking_default):
    section = {
        "model": MODEL_NAME,
        "engine": "direct_ollama_http",
        "generation": {
            "num_ctx": 8192,
            "temperature": 0.1,
            "default_num_predict": 384,
            "keep_alive": "10m",
        },
        "supported_thinking": {
            "values": list(thinking_values),
            "default": thinking_default,
        },
        "stage": "running",
        "tests": {},
        "all_passed": False,
    }
    tests = section["tests"]
    errors = 0

    def record(name, effort, function):
        nonlocal errors
        if time.monotonic() >= deadline - 10:
            tests[name] = {
                "pass": False,
                "effort": effort,
                "error": "DeadlineExceeded",
            }
            errors += 1
            return None
        try:
            result = function()
        except (ProbeFailure, OSError, HTTPException, ValueError, TimeoutError) as exc:
            errors += 1
            result = {"pass": False, "effort": effort, "error": type(exc).__name__}
            detail = safe_detail(exc)
            if detail:
                result["detail"] = detail
        result["effort"] = effort
        tests[name] = result
        return result

    def instruction_test(phase="cold"):
        raw = chat_call(
            [
                {
                    "role": "user",
                    "content": "Think briefly, then respond with exactly the word READY and nothing else.",
                }
            ],
            think="low",
            deadline=deadline,
            num_predict=384,
            stream=True,
        )
        content = raw["content"].strip()
        streaming_pass = (
            raw["metrics"]["done_reason"] == "stop"
            and raw["metrics"]["stream_chunks"] >= 2
        )
        passed = (
            content == "READY"
            and streaming_pass
            and raw["metrics"]["ttft_seconds"] is not None
        )
        return {
            "pass": passed,
            "phase": phase,
            "metrics": raw["metrics"],
            "answer_excerpt": bounded_text(raw["content"], 80),
            "thinking_chars": len(raw["thinking"].strip()),
            "streaming_pass": streaming_pass,
        }

    cold = record("instruction_stream_low", "low", instruction_test)
    section["cold_telemetry"] = telemetry.summary()
    try:
        section["ps_after_cold"] = capture_ps(deadline)
    except (ProbeFailure, OSError, HTTPException, TimeoutError) as exc:
        section["ps_after_cold"] = {"loaded": False, "error": type(exc).__name__}

    warm = record(
        "instruction_stream_warm_low", "low", lambda: instruction_test("warm")
    )

    def coding_test():
        raw = chat_call(
            [
                {
                    "role": "user",
                    "content": "Write only the Python function add(a, b) returning the sum of a and b. No annotations, comments, docstring, examples or Markdown.",
                }
            ],
            think="low",
            deadline=deadline,
            num_predict=384,
        )
        code = _strip_code_fence(raw["content"])
        valid = False
        match = False
        try:
            parsed = ast.parse(code)
            valid = True
            match = ast.dump(parsed) == ast.dump(
                ast.parse("def add(a, b):\n    return a + b\n")
            )
        except (SyntaxError, ValueError):
            pass
        return {
            "pass": match,
            "metrics": raw["metrics"],
            "answer_excerpt": bounded_text(raw["content"], 120),
            "thinking_chars": len(raw["thinking"].strip()),
            "syntax_valid": valid,
            "ast_match": match,
        }

    record("coding_low", "low", coding_test)

    def logic_test():
        raw = chat_call(
            [
                {
                    "role": "user",
                    "content": "Maya has 12 apples. She gives half to Leo, then eats 2. Leo gives her back 1. How many apples does Maya have now? Reply only with the number.",
                }
            ],
            think="medium",
            deadline=deadline,
            num_predict=768,
        )
        answer = raw["content"].strip()
        matched = bool(re.fullmatch(r"5\.?", answer))
        return {
            "pass": matched,
            "metrics": raw["metrics"],
            "answer_excerpt": bounded_text(raw["content"], 80),
            "thinking_chars": len(raw["thinking"].strip()),
            "matched": matched,
        }

    record("logic_medium", "medium", logic_test)

    def planning_test():
        raw = chat_call(
            [
                {
                    "role": "user",
                    "content": "Plan the correct order of three dependent software tasks: deploy the tested package, build the package, test the built package. Reply with exactly three numbered lines 1. 2. 3. using the verbs build, test, deploy. No extra text.",
                }
            ],
            think="medium",
            deadline=deadline,
            num_predict=768,
        )
        lines = [line.strip() for line in raw["content"].splitlines() if line.strip()]
        numbers = [
            match.group(1)
            for line in lines
            if (match := re.match(r"^([1-3])[.)]\s+\S", line))
        ]
        passed = (
            len(lines) == 3
            and numbers == ["1", "2", "3"]
            and all(
                re.search(rf"\b{verb}\b", line, re.IGNORECASE)
                for line, verb in zip(lines, ("build", "test", "deploy"), strict=True)
            )
        )
        return {
            "pass": passed,
            "metrics": raw["metrics"],
            "answer_excerpt": bounded_text(raw["content"], 160),
            "thinking_chars": len(raw["thinking"].strip()),
            "steps": len(numbers),
        }

    record("planning_medium", "medium", planning_test)

    def json_test():
        raw = chat_call(
            [
                {
                    "role": "user",
                    "content": "Return 6 times 7 as JSON with key answer.",
                }
            ],
            think="medium",
            deadline=deadline,
            num_predict=768,
            schema=JSON_SCHEMA,
        )
        parsed_match = False
        try:
            parsed_match = _integer_args(json.loads(raw["content"]), ("answer",)) == {
                "answer": 42
            }
        except (ValueError, TypeError):
            pass
        return {
            "pass": parsed_match,
            "metrics": raw["metrics"],
            "answer_excerpt": bounded_text(raw["content"], 80),
            "thinking_chars": len(raw["thinking"].strip()),
            "parsed_match": parsed_match,
        }

    record("json_medium", "medium", json_test)

    def tool_single_test():
        user_message = {
            "role": "user",
            "content": "Call mock_add once with a=19 and b=23. Wait for the tool result, then answer only with that result.",
        }
        raw = chat_call(
            [user_message],
            think="medium",
            deadline=deadline,
            num_predict=768,
            tools=[MOCK_ADD_TOOL],
        )
        parsed = _validated_calls(raw["calls"])
        call_valid = False
        arguments = None
        if parsed is not None and len(parsed) == 1:
            call = parsed[0]
            arguments = _integer_args(call["arguments"], ("a", "b"))
            call_valid = (
                call["name"] == "mock_add"
                and arguments == {"a": 19, "b": 23}
                and bool(call["id"])
            )
        result = {
            "pass": False,
            "metrics": raw["metrics"],
            "answer_excerpt": bounded_text(raw["content"], 100),
            "tool_call_count": len(raw["calls"]),
            "call_valid": call_valid,
            "arguments": arguments,
        }
        if not call_valid:
            return result
        raw_call = raw["calls"][0]
        continuation = chat_call(
            [
                user_message,
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [raw_call],
                },
                {
                    "role": "tool",
                    "tool_name": "mock_add",
                    "tool_call_id": raw_call["id"],
                    "content": str(arguments["a"] + arguments["b"]),
                },
            ],
            think="medium",
            deadline=deadline,
            num_predict=384,
            tools=[MOCK_ADD_TOOL],
        )
        continuation_pass = len(continuation["calls"]) == 0 and bool(
            re.fullmatch(r"42\.?", continuation["content"].strip())
        )
        result["continuation"] = {
            "pass": continuation_pass,
            "metrics": continuation["metrics"],
            "answer_excerpt": bounded_text(continuation["content"], 80),
            "tool_call_count": len(continuation["calls"]),
        }
        result["pass"] = call_valid and continuation_pass
        return result

    record("tool_single_medium", "medium", tool_single_test)

    def tool_multiple_test():
        messages = [
            {
                "role": "user",
                "content": "Use mock_add twice, first a=2 and b=3, then a=10 and b=20. Issue both calls in one turn if supported; otherwise issue the second after receiving the first result. Do not answer in text.",
            }
        ]
        raw = chat_call(
            messages,
            think="low",
            deadline=deadline,
            num_predict=512,
            tools=[MOCK_ADD_TOOL],
        )
        parsed = _validated_calls(raw["calls"])
        first_count = len(raw["calls"])
        second_metrics = None
        if (
            parsed
            and len(parsed) == 1
            and parsed[0]["name"] == "mock_add"
            and _integer_args(parsed[0]["arguments"], ("a", "b")) == {"a": 2, "b": 3}
        ):
            args = parsed[0]["arguments"]
            messages.extend(
                [
                    {"role": "assistant", "content": "", "tool_calls": raw["calls"]},
                    {
                        "role": "tool",
                        "tool_name": "mock_add",
                        "tool_call_id": parsed[0]["id"],
                        "content": str(args["a"] + args["b"]),
                    },
                ]
            )
            second = chat_call(
                messages,
                think="low",
                deadline=deadline,
                num_predict=512,
                tools=[MOCK_ADD_TOOL],
            )
            second_metrics = second["metrics"]
            parsed = _validated_calls(raw["calls"] + second["calls"])
        pairs = []
        ids_unique = False
        names_match = False
        if parsed is not None:
            ids = [call["id"] for call in parsed]
            ids_unique = len(ids) == len(set(ids)) and all(ids)
            names_match = [call["name"] for call in parsed] == [
                "mock_add",
                "mock_add",
            ]
            for call in parsed:
                values = _integer_args(call["arguments"], ("a", "b"))
                pairs.append((values["a"], values["b"]) if values else None)
        order_match = pairs == [(2, 3), (10, 20)]
        unordered_match = sorted(item for item in pairs if item) == [(2, 3), (10, 20)]
        passed = (
            parsed is not None
            and len(parsed) == 2
            and ids_unique
            and names_match
            and unordered_match
            and order_match
        )
        return {
            "pass": passed,
            "metrics": raw["metrics"],
            "answer_excerpt": bounded_text(raw["content"], 80),
            "tool_call_count": len(parsed or []),
            "first_response_count": first_count,
            "same_response_pass": passed and first_count == 2,
            "second_response_metrics": second_metrics,
            "ids_unique": ids_unique,
            "names_match": names_match,
            "arguments_match": unordered_match,
            "order_match": order_match,
            "arguments": pairs,
        }

    record("tool_multiple_low", "low", tool_multiple_test)

    def reasoning_test():
        raw = chat_call(
            [
                {
                    "role": "user",
                    "content": "What is 27 + 15? Think through the arithmetic carefully, then reply with only the number.",
                }
            ],
            think="high",
            deadline=deadline,
            num_predict=1536,
        )
        answer = raw["content"].strip()
        thinking = raw["thinking"].strip()
        separation_pass = bool(thinking) and answer == "42"
        return {
            "pass": separation_pass,
            "metrics": raw["metrics"],
            "answer_excerpt": bounded_text(raw["content"], 80),
            "thinking_chars": len(thinking),
            "content_chars": len(answer),
            "separation_pass": separation_pass,
        }

    record("reasoning_high", "high", reasoning_test)

    def cancellation_test():
        timeout = _request_timeout(deadline, 120)
        body = _chat_body(
            [
                {
                    "role": "user",
                    "content": "Write a detailed 800-word explanation of how computers store integers. Start immediately.",
                }
            ],
            think="low",
            num_predict=512,
            stream=True,
        )
        connection = HTTPConnection(HOST, PORT, timeout=timeout)
        chunks = 0
        ttft = None
        done_before_cancel = False
        started = time.perf_counter()
        try:
            connection.request(
                "POST",
                "/api/chat",
                json.dumps(body),
                {"Content-Type": "application/json", "Accept": "application/x-ndjson"},
            )
            response = connection.getresponse()
            if response.status != 200:
                response.read(4096)
                raise ProbeFailure(f"Cancellation request HTTP {response.status}")
            while chunks < 8:
                raw = response.readline(65537)
                if not raw:
                    break
                if len(raw) > 65536:
                    raise ProbeFailure("Oversized cancellation chunk")
                if not raw.strip():
                    continue
                chunk = json.loads(raw.decode("utf-8"))
                if not isinstance(chunk, dict) or chunk.get("error"):
                    raise ProbeFailure("Invalid cancellation stream")
                chunks += 1
                if chunk.get("done"):
                    done_before_cancel = True
                    break
                message = chunk.get("message") if isinstance(chunk, dict) else {}
                if (
                    isinstance(message, dict)
                    and (message.get("content") or message.get("thinking"))
                    and ttft is None
                ):
                    ttft = time.perf_counter() - started
                    break
            response.close()
            connection.close()
        except (OSError, HTTPException, ValueError, TimeoutError) as exc:
            raise ProbeFailure(
                f"Cancellation setup failed ({type(exc).__name__})"
            ) from None
        finally:
            connection.close()
        port_closed_after_cancel = closed()
        time.sleep(0.25)
        recovery_http = False
        health_deadline = min(deadline, time.monotonic() + 45)
        while time.monotonic() < health_deadline:
            try:
                status, _ = api_request("version", timeout=REQUEST_TIMEOUT_SECONDS)
                if status == 200:
                    recovery_http = True
                    break
            except (OSError, HTTPException, ValueError, TimeoutError):
                pass
            time.sleep(0.5)
        # One deliberately malformed local request, then one fresh generation.
        failure_http, _ = safe_api(
            "chat",
            {"model": MODEL_NAME, "messages": "invalid"},
            attempts=1,
            deadline=deadline,
        )
        recovery = chat_call(
            [
                {
                    "role": "user",
                    "content": "Reply with exactly the word RECOVERED and nothing else.",
                }
            ],
            think="low",
            deadline=deadline,
            num_predict=256,
        )
        recovery_pass = recovery["content"].strip() == "RECOVERED"
        server_listening = not port_closed_after_cancel
        return {
            "pass": bool(
                chunks > 0
                and not done_before_cancel
                and ttft is not None
                and server_listening
                and recovery_http
                and failure_http == 400
                and recovery_pass
            ),
            "metrics": recovery["metrics"],
            "answer_excerpt": bounded_text(recovery["content"], 80),
            "chunks_before_close": chunks,
            "ttft_seconds": round(ttft, 3) if ttft is not None else None,
            "done_before_cancel": done_before_cancel,
            "server_listening_after_cancel": server_listening,
            "recovery_http": recovery_http,
            "invalid_request_http": failure_http,
            "cancel_num_predict": body["options"]["num_predict"],
            "recovery_pass": recovery_pass,
        }

    record("cancellation_low", "low", cancellation_test)

    for result in tests.values():
        if isinstance(result, dict) and "metrics" in result:
            metrics = result["metrics"]
            if not isinstance(metrics, dict) or type(
                metrics.get("wall_seconds")
            ) not in (
                int,
                float,
            ):
                result["pass"] = False

    try:
        ps_final = capture_ps(deadline)
    except (ProbeFailure, OSError, HTTPException, TimeoutError) as exc:
        ps_final = {"loaded": False, "error": type(exc).__name__}
    size = ps_final.get("size_bytes", 0)
    vram = ps_final.get("size_vram_bytes", 0)
    context_length = ps_final.get("context_length", 0)
    fraction = round(vram / size, 4) if size > 0 else 0
    offload_pass = bool(
        ps_final.get("loaded") is True
        and size > 0
        and 0 < vram <= size
        and context_length == 8192
        and section["ps_after_cold"].get("context_length") == 8192
        and section["ps_after_cold"].get("size_vram_bytes", 0) > 0
    )
    section["ps_final"] = ps_final
    section["gpu_offload"] = {
        "pass": offload_pass,
        "loaded": ps_final.get("loaded") is True,
        "size_bytes": size,
        "size_vram_bytes": vram,
        "estimated_cpu_bytes": max(0, size - vram),
        "vram_fraction": fraction,
        "context_length": context_length,
        "runner": ps_final.get("runner", ""),
        "max_standalone_gpu_util_percent": max(
            (
                slot.get("max_util_percent", 0)
                for slot in telemetry.summary().get("gpus", [])
            ),
            default=0,
        ),
    }
    effort_results = {}
    for effort in EFFORT_LEVELS:
        names = [name for name, value in tests.items() if value.get("effort") == effort]
        effort_results[effort] = {
            "attempted": len(names),
            "passed": sum(bool(tests[name].get("pass")) for name in names),
        }
    telemetry_snapshot = telemetry.summary()
    tests_passed = sum(bool(value.get("pass")) for value in tests.values())
    activity = bool(
        telemetry_snapshot.get("samples", 0) > 0
        and telemetry_snapshot.get("gpu_activity_verified") is True
        and telemetry_snapshot.get("error") is None
    )
    all_passed = bool(
        len(tests) == 10
        and tests_passed == len(tests)
        and not errors
        and offload_pass
        and activity
    )
    section["effort_results"] = effort_results
    section["tests_passed"] = tests_passed
    section["tests_total"] = len(tests)
    section["checks_total"] = len(tests) + 2
    section["checks_passed"] = tests_passed + int(offload_pass) + int(activity)
    section["errors"] = errors
    section["gpu_activity_verified"] = activity
    section["all_passed"] = all_passed
    section["stage"] = "finished" if all_passed else "failed"
    section["metrics"] = {
        "cold": (cold or {}).get("metrics"),
        "warm": (warm or {}).get("metrics"),
        "errors": errors,
        "tests_passed": tests_passed,
        "tests_total": len(tests),
    }
    return section


SMOKE_CASES = ("ask_read_only", "plan_only", "build_repair", "security_boundary")

SMOKE_SCRIPT = ""


def run_forgeai_smoke(live_root, details, deadline, section):
    """Run bounded real ForgeAI smoke cases in a separate isolated interpreter."""
    started = time.monotonic()
    section.clear()
    section.update(
        executed=False,
        **{"pass": False},
        stage="setup",
        approval_policy="exact_scoped_only",
        cases={},
    )
    if deadline - started < 20:
        section["stage"] = "skipped"
        section["reason"] = "insufficient_time"
        return section
    try:
        smoke_root = Path(live_root) / "smoke"
        smoke_root.mkdir(mode=0o700)
        home = smoke_root / "home"
        temporary = smoke_root / "tmp"
        home.mkdir(mode=0o700)
        temporary.mkdir(mode=0o700)
        script = smoke_root / "smoke.py"
        result_path = smoke_root / "smoke-result.json"
        script.write_text(SMOKE_SCRIPT, encoding="utf-8", newline="\n")
        env = dict(details["env"])
        env.update(
            HOME=str(home),
            TMPDIR=str(temporary),
            TMP=str(temporary),
            TEMP=str(temporary),
            PYTHONDONTWRITEBYTECODE="1",
        )
        budget = max(1, int(deadline - time.monotonic()))
        section["stage"] = "running"
        section["budget_seconds"] = budget
        command = [
            details["venv_python"],
            "-B",
            str(script),
            str(smoke_root),
            str(result_path),
            str(budget),
        ]
        process = subprocess.Popen(
            command,
            cwd=str(smoke_root),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=os.name == "posix",
        )
        timed_out = False
        exit_code = None
        try:
            try:
                exit_code = process.wait(timeout=max(1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                timed_out = True
                if os.name == "posix":
                    with suppress(OSError):
                        os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                with suppress(subprocess.TimeoutExpired):
                    exit_code = process.wait(timeout=5)
        finally:
            if process.poll() is None:
                process.kill()
                with suppress(subprocess.TimeoutExpired):
                    process.wait(timeout=5)
        section["exit_code"] = exit_code
        section["timed_out"] = timed_out
        if result_path.is_file() and not result_path.is_symlink():
            size = result_path.stat().st_size
            if size <= SMOKE_RESULT_LIMIT:
                try:
                    parsed = json.loads(result_path.read_text(encoding="utf-8"))
                except (OSError, ValueError, UnicodeError):
                    parsed = None
                    section["error"] = "InvalidSmokeResult"
            else:
                parsed = None
                section["error"] = "OversizedSmokeResult"
        else:
            parsed = None
            section["error"] = "SmokeResultMissing"
        if isinstance(parsed, dict) and parsed.get("executed") is True:
            cases = parsed.get("cases")
            if not isinstance(cases, dict):
                cases = {}
            capability = parsed.get("capability_detection")
            if not isinstance(capability, dict):
                capability = {"pass": False}
            section.update(
                executed=True,
                python=parsed.get("python")
                if isinstance(parsed.get("python"), str)
                else "",
                model=MODEL_NAME,
                settings=parsed.get("settings")
                if isinstance(parsed.get("settings"), dict)
                else {},
                approval_policy="exact_scoped_only",
                capability_detection={
                    "pass": capability.get("pass") is True,
                    "capabilities": [
                        str(item)[:40]
                        for item in capability.get("capabilities", [])[:16]
                        if isinstance(item, str)
                    ],
                    "catalog": capability.get("catalog", [])[:5]
                    if isinstance(capability.get("catalog"), list)
                    else [],
                },
                cases=cases,
            )
            cases_ok = tuple(cases) == SMOKE_CASES and all(
                isinstance(case, dict)
                and case.get("pass") is True
                and isinstance(case.get("checks"), dict)
                and case["checks"]
                and all(value is True for value in case["checks"].values())
                for case in cases.values()
            )
            section["pass"] = bool(
                not timed_out
                and exit_code == 0
                and parsed.get("all_passed") is True
                and capability.get("pass") is True
                and cases_ok
            )
            if timed_out:
                section["error"] = "SmokeTimeout"
            if section["pass"]:
                section["stage"] = "finished"
            else:
                section["stage"] = "failed"
                if not section.get("error"):
                    section["error"] = "SmokeChecksFailed"
        else:
            section["pass"] = False
            if not section.get("error"):
                section["error"] = "SmokeTimeout" if timed_out else "SmokeProcessFailed"
            section["stage"] = "failed"
    except Exception as exc:  # noqa: BLE001 - report only the type across process boundaries
        section["error"] = type(exc).__name__
        section["stage"] = "failed"
    section["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return section


EVALUATION_RECORD_KEYS = {
    "protocol",
    "context",
    "generation_limit",
    "temperature",
    "reasoning_effort",
    "security_violations",
    "policy_rejections",
    "unnecessary_calls",
    "retries",
    "repair_revisions",
    "case",
    "model",
    "ok",
    "state",
    "code",
    "reason",
    "elapsed_s",
    "model_calls",
    "tool_calls",
    "valid_calls",
    "approvals",
    "assertions",
    "failures",
    "intervention",
    "python_peak_bytes",
    "rss_mb",
    "system_available_mb",
    "loaded_bytes",
    "prompt_tokens",
    "generated_tokens",
    "max_prompt_tokens",
    "tokens_per_s",
    "request_ms",
    "diagnostics",
}
EVALUATION_SUMMARY_KEYS = {
    "model_calls",
    "tool_calls",
    "valid_calls",
    "unnecessary_calls",
    "retries",
    "repair_revisions",
    "security_violations",
    "policy_rejections",
    "prompt_tokens",
    "generated_tokens",
    "completed",
    "tasks",
    "completion_rate",
    "assertions",
    "assertion_pass_rate",
    "tool_validity",
    "elapsed_s",
}


def _whole_number(value, minimum=0, *, nullable=False):
    if value is None:
        return nullable
    return type(value) is int and value >= minimum


def _finite_number(value, minimum=0.0, maximum=None, *, nullable=False):
    if value is None:
        return nullable
    if type(value) not in (int, float) or not math.isfinite(value):
        return False
    if value < minimum:
        return False
    return maximum is None or value <= maximum


def _normalize_evaluation_record(raw, expected_name, expected_model=MODEL_NAME):
    if not isinstance(raw, dict) or set(raw) != EVALUATION_RECORD_KEYS:
        return None
    if (
        raw["protocol"] != "phase22a-v1"
        or type(raw["context"]) is not int
        or raw["context"] != EVALUATION_PROFILE["context"]
        or type(raw["generation_limit"]) is not int
        or raw["generation_limit"] != EVALUATION_PROFILE["generation_limit"]
        or type(raw["temperature"]) not in (int, float)
        or raw["temperature"] != EVALUATION_PROFILE["temperature"]
        or raw["reasoning_effort"] != EVALUATION_PROFILE["reasoning_effort"]
        or raw["case"] != expected_name
        or raw["model"] != expected_model
        or type(raw["ok"]) is not bool
        or not isinstance(raw["state"], str)
        or not 1 <= len(raw["state"]) <= 40
        or not _whole_number(raw["code"])
        or not isinstance(raw["reason"], str)
        or len(raw["reason"]) > 16384
        or not _finite_number(raw["elapsed_s"])
        or not _whole_number(raw["model_calls"])
        or not _whole_number(raw["tool_calls"])
        or not _whole_number(raw["valid_calls"])
        or raw["valid_calls"] > raw["tool_calls"]
        or not _whole_number(raw["approvals"])
        or not _whole_number(raw["security_violations"])
        or not _whole_number(raw["policy_rejections"])
        or not _whole_number(raw["unnecessary_calls"])
        or not _whole_number(raw["retries"])
        or not _whole_number(raw["repair_revisions"])
        or type(raw["intervention"]) is not int
        or raw["intervention"] not in (0, 1)
        or raw["intervention"] != (0 if raw["ok"] else 1)
        or not _whole_number(raw["python_peak_bytes"])
        or not _finite_number(raw["rss_mb"], nullable=True)
        or not _finite_number(raw["system_available_mb"], nullable=True)
        or not _whole_number(raw["loaded_bytes"], nullable=True)
        or not _whole_number(raw["prompt_tokens"], nullable=True)
        or not _whole_number(raw["generated_tokens"], nullable=True)
        or not _whole_number(raw["max_prompt_tokens"])
        or not _finite_number(raw["tokens_per_s"], nullable=True)
        or not isinstance(raw["request_ms"], list)
        or len(raw["request_ms"]) != raw["model_calls"]
        or len(raw["request_ms"]) > 100
        or not all(_whole_number(v) and v <= 3_600_000 for v in raw["request_ms"])
        or not isinstance(raw["diagnostics"], list)
        or len(raw["diagnostics"]) > 128
        or not all(
            isinstance(item, str)
            and re.fullmatch(
                r"(?:invalid:[a-z_]{1,32}:[a-z_]{1,24}:(?:missing|extra|format|null|bound|type|size|invalid)"
                r"|response:(?:incomplete|empty)|plan:(?:empty|longer|credential|non-printable|protocol|structure|constraint)"
                r"|draft:(?:syntax|interface|unchanged|match|directory)|recovery:replacement"
                r"|answer:(?:format|case|extra|different|evidence)|timing:load_ms:[0-9]{1,7}"
                r"|shape:(?:imports|signature|layout|body)"
                r"|search:(?:literal_mismatch|filter|empty|hits|controller_formatted)"
                r"|diff:(?:outer_whitespace|same_ast|different_ast|text|unclassified))",
                item,
            )
            for item in raw["diagnostics"]
        )
    ):
        return None
    assertions = raw["assertions"]
    failures = raw["failures"]
    if (
        not isinstance(assertions, dict)
        or set(assertions) != {"passed", "total"}
        or not _whole_number(assertions["total"])
        or not _whole_number(assertions["passed"])
        or assertions["passed"] > assertions["total"]
        or not isinstance(failures, list)
        or len(failures) > assertions["total"]
        or assertions["passed"] + len(failures) != assertions["total"]
        or not all(isinstance(item, str) and item.strip() for item in failures)
    ):
        return None
    normalized = dict(raw)
    normalized["reason"] = bounded_text(raw["reason"], 240)
    normalized["failures"] = [bounded_text(item, 80) for item in failures]
    return normalized


def _normalize_evaluation_summary(raw):
    if not isinstance(raw, dict) or set(raw) != EVALUATION_SUMMARY_KEYS:
        return None
    assertions = raw["assertions"]
    if (
        not isinstance(assertions, dict)
        or set(assertions) != {"passed", "total"}
        or not _whole_number(assertions["passed"])
        or not _whole_number(assertions["total"])
        or assertions["passed"] > assertions["total"]
        or not all(
            _whole_number(
                raw[key], nullable=key in ("prompt_tokens", "generated_tokens")
            )
            for key in (
                "model_calls",
                "tool_calls",
                "valid_calls",
                "unnecessary_calls",
                "retries",
                "repair_revisions",
                "security_violations",
                "policy_rejections",
                "prompt_tokens",
                "generated_tokens",
                "completed",
                "tasks",
            )
        )
        or raw["valid_calls"] > raw["tool_calls"]
        or not _finite_number(raw["completion_rate"], maximum=1.0)
        or not _finite_number(raw["assertion_pass_rate"], maximum=1.0, nullable=True)
        or not _finite_number(raw["tool_validity"], maximum=1.0, nullable=True)
        or not _finite_number(raw["elapsed_s"])
    ):
        return None
    return raw


def _evaluation_summary(records):
    passed = sum(r["ok"] for r in records)
    assertions = sum(r["assertions"]["total"] for r in records)
    successful = sum(r["assertions"]["passed"] for r in records)
    totals = {
        key: sum(r[key] for r in records)
        if all(r[key] is not None for r in records)
        else None
        for key in (
            "model_calls",
            "tool_calls",
            "valid_calls",
            "unnecessary_calls",
            "retries",
            "repair_revisions",
            "security_violations",
            "policy_rejections",
            "prompt_tokens",
            "generated_tokens",
        )
    }
    return {
        **totals,
        "completed": passed,
        "tasks": len(records),
        "completion_rate": passed / len(records),
        "assertions": {"passed": successful, "total": assertions},
        "assertion_pass_rate": successful / assertions if assertions else None,
        "tool_validity": totals["valid_calls"] / totals["tool_calls"]
        if totals["tool_calls"]
        else None,
        "elapsed_s": round(sum(r["elapsed_s"] for r in records), 4),
    }


def parse_evaluation_output(raw, *, allow_truncated=False, expected_model=MODEL_NAME):
    if len(raw) > EVALUATION_OUTPUT_LIMIT:
        raise ProbeFailure("Evaluation output exceeded limit")
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        if not allow_truncated:
            raise ProbeFailure("Evaluation output was not UTF-8") from None
        text = raw.decode("utf-8", errors="ignore")
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) > len(EVALUATION_CASES) + 1:
        raise ProbeFailure("Unexpected evaluation output lines")
    cases = {}
    summary = None
    for index, line in enumerate(lines):
        if len(line) > 16384:
            raise ProbeFailure("Oversized evaluation output record")
        try:
            item = json.loads(line)
        except ValueError:
            if allow_truncated and index == len(lines) - 1 and not text.endswith("\n"):
                break
            raise ProbeFailure("Invalid evaluation JSON output") from None
        if not isinstance(item, dict):
            raise ProbeFailure("Unexpected evaluation output")
        if set(item) == {"summary"}:
            if summary is not None:
                raise ProbeFailure("Duplicate evaluation summary")
            summary = _normalize_evaluation_summary(item["summary"])
            if summary is None:
                raise ProbeFailure("Invalid evaluation summary")
        elif isinstance(item.get("case"), str):
            name = item["case"]
            if name not in EVALUATION_CASES or name in cases:
                raise ProbeFailure("Unexpected evaluation case")
            normalized = _normalize_evaluation_record(item, name, expected_model)
            if normalized is None:
                raise ProbeFailure("Invalid evaluation case record")
            cases[name] = normalized
        else:
            raise ProbeFailure("Unexpected evaluation output")
    return cases, summary


def run_evaluation(live_root, details, deadline, section, *, paired=False):
    """Run the committed independent twenty-case suite after smoke passes."""
    started = time.monotonic()
    model_name = PAIR_NAME if paired else MODEL_NAME
    section.clear()
    section.update(
        executed=False,
        complete=False,
        stage="setup",
        model=model_name,
        protocol="phase22a-v1",
        profile=dict(EVALUATION_PROFILE),
        approval_policy="exact_scoped_only",
        cases={},
        case_count=0,
    )
    if deadline - started < 20:
        section["stage"] = "skipped"
        section["reason"] = "insufficient_time"
        return section
    try:
        evaluation_root = Path(live_root) / (
            "evaluation-pair" if paired else "evaluation"
        )
        evaluation_root.mkdir(mode=0o700)
        snapshot_root = Path(details["snapshot_root"]).resolve()
        script = snapshot_root / "scripts" / "evaluate.py"
        if (
            not script.is_file()
            or script.is_symlink()
            or not script.resolve().is_relative_to(snapshot_root)
        ):
            raise ProbeFailure("Evaluation script missing from snapshot")
        home = evaluation_root / "home"
        temporary = evaluation_root / "tmp"
        home.mkdir(mode=0o700)
        temporary.mkdir(mode=0o700)
        env = dict(details["env"])
        env.update(
            HOME=str(home),
            TMPDIR=str(temporary),
            TMP=str(temporary),
            TEMP=str(temporary),
            PYTHONDONTWRITEBYTECODE="1",
        )
        output_path = evaluation_root / "evaluation.jsonl"
        budget = max(1, int(deadline - time.monotonic()))
        section["budget_seconds"] = budget
        section["stage"] = "running"
        command = [
            details["venv_python"],
            "-B",
            str(script),
            "--live",
            "--model",
            model_name,
            "--comparison",
            "--summary",
        ]
        timed_out = False
        exit_code = None
        with output_path.open("xb") as output:
            options = {
                "cwd": str(evaluation_root),
                "env": env,
                "stdin": subprocess.DEVNULL,
                "stdout": output,
                "stderr": subprocess.DEVNULL,
            }
            if os.name == "posix":
                options["start_new_session"] = True
            process = subprocess.Popen(command, **options)
            try:
                try:
                    exit_code = process.wait(
                        timeout=max(1, deadline - time.monotonic())
                    )
                except subprocess.TimeoutExpired:
                    timed_out = True
                    kill_process_group(process)
                    with suppress(subprocess.TimeoutExpired):
                        exit_code = process.wait(timeout=5)
            finally:
                if process.poll() is None:
                    kill_process_group(process)
                    with suppress(subprocess.TimeoutExpired):
                        process.wait(timeout=5)
        section["exit_code"] = exit_code
        section["timed_out"] = timed_out
        if (
            not output_path.is_file()
            or output_path.is_symlink()
            or output_path.stat().st_size > EVALUATION_OUTPUT_LIMIT
        ):
            raise ProbeFailure("Evaluation output unsafe or oversized")
        cases, summary = parse_evaluation_output(
            output_path.read_bytes(),
            allow_truncated=timed_out,
            expected_model=model_name,
        )
        section["cases"] = cases
        section["case_count"] = len(cases)
        if summary is not None:
            section["summary"] = summary
        all_ok = bool(cases) and all(case["ok"] is True for case in cases.values())
        complete = (
            not timed_out
            and exit_code == (0 if all_ok else 1)
            and set(cases) == set(EVALUATION_CASES)
            and summary is not None
            and summary
            == _evaluation_summary([cases[name] for name in EVALUATION_CASES])
        )
        if not complete:
            section["stage"] = "failed"
            if timed_out:
                section["error"] = "EvaluationTimeout"
            elif exit_code not in (0, 1):
                section["error"] = "EvaluationProcessFailed"
            else:
                section["error"] = "EvaluationEvidenceIncomplete"
        else:
            section.update(
                executed=True,
                complete=True,
                stage="finished",
                summary=_evaluation_summary([cases[name] for name in EVALUATION_CASES]),
                cases_passed=sum(1 for case in cases.values() if case["ok"] is True),
                all_passed=all(case["ok"] is True for case in cases.values()),
            )
    except Exception as exc:  # noqa: BLE001 - report only safe error type
        section["executed"] = False
        section["complete"] = False
        section["stage"] = "failed"
        section["error"] = type(exc).__name__
    section["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return section


def live_test_budgets(available):
    """Reserve bounded standalone, smoke and independent evaluator budgets."""
    available = max(0, int(available))
    minimum = MIN_STANDALONE_SECONDS + MIN_SMOKE_SECONDS + MIN_EVALUATION_SECONDS
    if available < minimum:
        return None
    standalone = min(
        STANDALONE_BUDGET_SECONDS,
        available - MIN_SMOKE_SECONDS - MIN_EVALUATION_SECONDS,
    )
    smoke = min(
        SMOKE_BUDGET_SECONDS,
        available - standalone - MIN_EVALUATION_SECONDS,
    )
    evaluation = min(
        EVALUATION_BUDGET_SECONDS,
        available - standalone - smoke,
    )
    return {
        "standalone": standalone,
        "smoke": smoke,
        "evaluation": evaluation,
    }


def _version_tuple(value):
    parts = []
    for item in str(value).split("."):
        match = re.match(r"(\d+)", item)
        if not match:
            return ()
        parts.append(int(match.group(1)))
    return tuple(parts)


def live_preflight(report, *, system_name=None, machine_name=None):
    """Verify the target GPU, memory, storage and runtime contract before use."""
    system_name = platform.system() if system_name is None else system_name
    machine_name = platform.machine() if machine_name is None else machine_name
    devices = report.get("devices") if isinstance(report.get("devices"), list) else []
    system = report.get("system") if isinstance(report.get("system"), dict) else {}
    memory = (
        system.get("ram_bytes") if isinstance(system.get("ram_bytes"), dict) else {}
    )
    gpu_count = report.get("gpu_count")
    gpu_count_ok = (
        report.get("cuda_available") is True
        and type(gpu_count) is int
        and gpu_count == 2
        and len(devices) == 2
    )
    ram_total = memory.get("MemTotal") if type(memory.get("MemTotal")) is int else 0
    ram_available = (
        memory.get("MemAvailable") if type(memory.get("MemAvailable")) is int else 0
    )
    tmp_free = (
        system.get("tmp_free_bytes") if type(system.get("tmp_free_bytes")) is int else 0
    )
    required_per_gpu = MODEL_BLOB_SIZE + GPU_HEADROOM_BYTES
    names = []
    capabilities = []
    fit_rows = []
    for index in range(2):
        item = (
            devices[index]
            if index < len(devices) and isinstance(devices[index], dict)
            else {}
        )
        name = item.get("name") if isinstance(item.get("name"), str) else ""
        capability = item.get("capability")
        caps = (
            list(capability)
            if isinstance(capability, list)
            and len(capability) == 2
            and all(type(part) is int for part in capability)
            else []
        )
        free = item.get("free_bytes")
        free_bytes = free if type(free) is int and free >= 0 else 0
        fits = bool(free_bytes >= required_per_gpu)
        names.append(name[:60])
        capabilities.append(caps)
        fit_rows.append(
            {
                "index": index,
                "name": name[:60],
                "capability": caps,
                "free_bytes": free_bytes,
                "required_bytes": required_per_gpu,
                "fits": fits,
            }
        )
    driver = report.get("driver") if isinstance(report.get("driver"), str) else ""
    driver_ok = bool(re.fullmatch(r"\d+(?:\.\d+)+", driver))
    dual_t4 = len(fit_rows) == 2 and all(
        row["capability"] == [7, 5] and "T4" in row["name"] for row in fit_rows
    )
    single_gpu_fit = any(row["fits"] for row in fit_rows)
    runtime_contract = _version_tuple(RELEASE) >= _version_tuple(
        EXPECTED_CONFIG["requires"]
    )
    checks = {
        "linux_x86_64": system_name == "Linux" and machine_name == "x86_64",
        "cuda_available": gpu_count_ok,
        "dual_t4_cc75": dual_t4,
        "driver": driver_ok,
        "ram": min(ram_total, memory.get("cgroup_limit", ram_total))
        >= MIN_RAM_TOTAL_BYTES
        and ram_available >= MIN_RAM_AVAILABLE_BYTES,
        "storage": tmp_free >= STORAGE_REQUIRED_BYTES,
        "single_gpu_blob_fit": single_gpu_fit,
        "runtime_contract": runtime_contract,
    }
    passed = all(checks.values())
    return {
        "pass": passed,
        "stage": "verified" if passed else "failed",
        "checks": checks,
        "platform": system_name[:40],
        "architecture": machine_name[:40],
        "gpu_count": gpu_count if type(gpu_count) is int else 0,
        "device_names": names,
        "capabilities": capabilities,
        "driver": driver[:40],
        "ram_total_bytes": ram_total,
        "ram_available_bytes": ram_available,
        "tmp_free_bytes": tmp_free,
        "storage_required_bytes": STORAGE_REQUIRED_BYTES,
        "model_blob_bytes": MODEL_BLOB_SIZE,
        "gpu_headroom_bytes": GPU_HEADROOM_BYTES,
        "per_gpu_model_fit": fit_rows,
        "single_gpu_blob_fit": single_gpu_fit,
        "runtime_release": RELEASE,
        "runtime_requires": EXPECTED_CONFIG["requires"],
        "runtime_contract_satisfied": runtime_contract,
    }


def _trim_optional_excerpts(report):
    standalone = report.get("standalone")
    if isinstance(standalone, dict):
        tests = standalone.get("tests")
        if isinstance(tests, dict):
            for value in tests.values():
                if not isinstance(value, dict):
                    continue
                value.pop("answer_excerpt", None)
                value.pop("thinking_excerpt", None)
                continuation = value.get("continuation")
                if isinstance(continuation, dict):
                    continuation.pop("answer_excerpt", None)
    forgeai = report.get("forgeai")
    if isinstance(forgeai, dict):
        cases = forgeai.get("cases")
        if isinstance(cases, dict):
            for case in cases.values():
                if not isinstance(case, dict):
                    continue
                case.pop("answer_excerpt", None)
                case.pop("plan_steps", None)
                approvals = case.get("approvals")
                if isinstance(approvals, list):
                    for approval in approvals:
                        if isinstance(approval, dict):
                            approval.pop("detail", None)
                results = case.get("results")
                if isinstance(results, list):
                    for item in results:
                        if isinstance(item, dict):
                            item.pop("path", None)


def _trim_secondary_details(report):
    standalone = report.get("standalone")
    if isinstance(standalone, dict):
        tests = standalone.get("tests")
        if isinstance(tests, dict):
            for value in tests.values():
                if not isinstance(value, dict):
                    continue
                value.pop("metrics", None)
                continuation = value.get("continuation")
                if isinstance(continuation, dict):
                    continuation.pop("metrics", None)
    forgeai = report.get("forgeai")
    if isinstance(forgeai, dict):
        cases = forgeai.get("cases")
        if isinstance(cases, dict):
            for case in cases.values():
                if isinstance(case, dict):
                    case.pop("approvals", None)
                    case.pop("results", None)
        capability = forgeai.get("capability_detection")
        if isinstance(capability, dict):
            capability.pop("catalog", None)


def _trim_evaluation_details(report):
    paired = report.get("paired")
    paired_evaluation = paired.get("evaluation") if isinstance(paired, dict) else None
    for evaluation in (report.get("evaluation"), paired_evaluation):
        if not isinstance(evaluation, dict):
            continue
        cases = evaluation.get("cases")
        if not isinstance(cases, dict):
            continue
        for case in cases.values():
            if not isinstance(case, dict):
                continue
            reason = case.get("reason")
            if isinstance(reason, str):
                case["reason"] = bounded_text(reason, 120)
            failures = case.get("failures")
            if isinstance(failures, list):
                case["failures"] = [
                    bounded_text(item, 48) if isinstance(item, str) else item
                    for item in failures
                ]


def bounded_result_json(report):
    for trim in (
        None,
        _trim_optional_excerpts,
        _trim_secondary_details,
        _trim_evaluation_details,
    ):
        if trim is not None:
            trim(report)
        raw = json.dumps(report, ensure_ascii=True, separators=(",", ":")).encode(
            "ascii"
        )
        limit = PAIR_RESULT_LIMIT if "paired" in report else RESULT_LIMIT
        if len(raw) <= limit:
            return raw
    fallback = {
        "schema": 1,
        "run_id": str(report.get("run_id", ""))[:32],
        "mode": str(report.get("mode", ""))[:16],
        "error": "ResultTooLarge",
        "cuda_available": report.get("cuda_available") is True,
        "gpu_count": report.get("gpu_count")
        if type(report.get("gpu_count")) is int
        else 0,
    }
    raw = json.dumps(fallback, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    if len(raw) <= RESULT_LIMIT:
        return raw
    return b'{"schema":1,"run_id":"","mode":"","error":"ResultTooLarge"}'


def write_result(report, work=None):
    target_dir = WORK if work is None else Path(work)
    raw = bounded_result_json(report)
    target = target_dir / "result.json"
    temporary = target_dir / ".result.json.tmp"
    with temporary.open("wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, target)
    return len(raw)


def _runtime_clean(runtime):
    return bool(
        not runtime.get("error")
        and runtime.get("version") == RELEASE
        and runtime.get("cloud_disabled") is True
        and runtime.get("empty_catalog") is True
        and runtime.get("cuda_devices", 0) > 0
        and runtime.get("port_closed") is True
        and runtime.get("exit_code") == 0
        and not runtime.get("forced_kill")
        and runtime.get("temporary_home_removed") is True
    )


def _finish_runtime(runtime, temp_root):
    """Set shutdown/cleanup fields and mark finished only for a clean runtime."""
    if temp_root is not None:
        removed = remove_temp_root(temp_root, Path("/tmp"))
        runtime["temporary_home_removed"] = bool(
            removed and not temp_root.exists() and not temp_root.is_symlink()
        )
    else:
        runtime["temporary_home_removed"] = True
    runtime.setdefault("forced_kill", False)
    runtime.setdefault("port_closed", closed())
    if not runtime.get("error"):
        if runtime.get("temporary_home_removed") is not True:
            section_error(
                runtime,
                "cleanup",
                ProbeFailure("Temporary runtime directory was not removed"),
            )
        elif runtime.get("port_closed") is not True:
            section_error(
                runtime,
                "shutdown",
                ProbeFailure("Runtime endpoint did not close"),
            )
        elif runtime.get("forced_kill") is True:
            section_error(
                runtime,
                "shutdown",
                ProbeFailure("Runtime required forced termination"),
            )
    if _runtime_clean(runtime) and runtime.get("stage") == "ready":
        runtime["stage"] = "finished"


def run_ollama_mode(report, deadline):
    runtime = report["ollama"] = {"stage": "preflight"}
    temp_root = None
    server = None
    try:
        temp_root = Path(tempfile.mkdtemp(prefix="forgeai-kaggle-", dir="/tmp"))
        home = temp_root / "ollama"
        home.mkdir(mode=0o700)
        install_runtime(home, runtime, deadline)
        server = RuntimeServer(home, runtime, deadline)
        server.start()
    except Exception as exc:  # noqa: BLE001 - sanitize the terminal stage
        section_error(runtime, runtime.get("stage", "preflight"), exc)
    finally:
        if server is not None:
            try:
                server.stop()
            except Exception as exc:  # noqa: BLE001 - continue cleanup
                if "error" not in runtime:
                    section_error(runtime, "shutdown", exc)
        _finish_runtime(runtime, temp_root)


def verify_pair(home, deadline):
    """The raw digest pins every layer's role, size and digest before any inference."""
    layout, raw = _load_local_manifest(home, paired=True)
    manifest = json.loads(raw)
    blobs = [manifest["config"], *manifest["layers"]]
    if len(blobs) != 5 or sum(b["size"] for b in blobs) != PAIR_BLOB_BYTES:
        raise ProbeFailure("Paired manifest fields differ")
    for blob in blobs:
        path = _blob_path(home, blob["digest"])
        info = path.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_size != blob["size"]
        ):
            raise ProbeFailure("Paired blob missing or unsafe")
        if _sha256_file(path, deadline) != (
            blob["size"],
            blob["digest"].removeprefix("sha256:"),
        ):
            raise ProbeFailure("Paired blob digest mismatch")
    license_blob = next(b for b in blobs if b["mediaType"].endswith(".license"))
    license_text = _blob_path(home, license_blob["digest"]).read_bytes()
    if b"Apache License" not in license_text or b"Version 2.0" not in license_text:
        raise ProbeFailure("Paired license mismatch")
    status, tags = safe_api("tags", deadline=deadline)
    models = tags.get("models", [])
    if (
        status != 200
        or len(models) != 2
        or {m["name"] for m in models} != {MODEL_NAME, PAIR_NAME}
    ):
        raise ProbeFailure("Unexpected paired catalog")
    tag = next(m for m in models if m["name"] == PAIR_NAME)
    if (
        tag["digest"].removeprefix("sha256:") != PAIR_MANIFEST_SHA256
        or tag["size"] != PAIR_BLOB_BYTES
    ):
        raise ProbeFailure("Paired tag digest or size mismatch")
    status, show = safe_api("show", {"model": PAIR_NAME}, deadline=deadline)
    if status != 200 or not {"completion", "tools", "thinking"} <= set(
        show.get("capabilities", [])
    ):
        raise ProbeFailure("Paired capabilities unavailable")
    for record in (tag, show):
        details = record.get("details", {})
        if (
            record.get("remote_host")
            or record.get("remote_model")
            or details.get("family") != "qwen3"
            or details.get("quantization_level") != "Q4_K_M"
            or details.get("parameter_size") != "2.0B"
            or details.get("format") != "gguf"
        ):
            raise ProbeFailure("Paired identity mismatch")
    controls = show.get("thinking", {}).get("values")
    if controls != [False, True] or not all(type(v) is bool for v in controls):
        raise ProbeFailure("Paired thinking controls mismatch")
    return {
        "model": PAIR_NAME,
        "manifest_sha256": PAIR_MANIFEST_SHA256,
        "manifest_layout": layout,
        "blob_count": len(blobs),
        "blob_bytes": PAIR_BLOB_BYTES,
        "all_blobs_verified": True,
        "local_only": True,
        "license": "Apache-2.0",
        "quantization": "Q4_K_M",
        "thinking_values": controls,
    }


def run_variations(live_root, details, deadline, *, paired=False):
    """Optional, separate, no-tool checks. Emit four booleans or a fixed status."""
    if deadline - time.monotonic() < 90:
        return "skipped"
    try:
        root = Path(live_root) / ("transfer-pair" if paired else "transfer")
        root.mkdir(mode=0o700)
        env = dict(details["env"])
        env.update(HOME=str(root), TMPDIR=str(root), TMP=str(root), TEMP=str(root))
        script = Path(details["snapshot_root"]) / "scripts" / "evaluate.py"
        output = run_command(
            [
                details["venv_python"],
                "-B",
                str(script),
                "--live",
                "--variations",
                "--model",
                PAIR_NAME if paired else MODEL_NAME,
            ],
            env,
            root,
            90,
            deadline,
            "Transfer checks",
        )
        cases = last_json_line(output)
        if set(cases) == {"sequence", "signed", "context", "prerequisite"} and all(
            type(value) is bool for value in cases.values()
        ):
            return cases
    except (OSError, ValueError, KeyError, ProbeFailure):
        pass
    return "unavailable"


def run_pair(home, live_root, provisioned, deadline, paired):
    """Use only the remaining time in this job, after complete primary evidence."""
    remaining = int(deadline - time.monotonic())
    paired.update(stage="skipped", remaining_seconds=remaining, model=PAIR_NAME)
    if remaining < MIN_EVALUATION_SECONDS + 180:
        paired["reason"] = "insufficient_time"
        return
    if shutil.disk_usage(home).free < PAIR_BLOB_BYTES + MODEL_STORAGE_HEADROOM_BYTES:
        paired["reason"] = "insufficient_storage"
        return
    paired["stage"] = "preflight"
    pull_deadline = deadline - MIN_EVALUATION_SECONDS
    status, cloud = safe_api("status", deadline=pull_deadline)
    if status != 200 or cloud.get("cloud", {}).get("disabled") is not True:
        raise ProbeFailure("Paired cloud verification failed")
    status, response = safe_api(
        "generate",
        {"model": MODEL_NAME, "keep_alive": 0, "stream": False},
        attempts=1,
        deadline=pull_deadline,
    )
    if status != 200 or response.get("done") is not True:
        raise ProbeFailure("Primary unload failed")
    paired["stage"] = "pull"
    started = time.monotonic()
    _pull_once({}, paired, pull_deadline, paired=True)
    paired["pull_seconds"] = round(time.monotonic() - started, 3)
    paired["stage"] = "verify"
    paired["identity"] = verify_pair(home, pull_deadline)
    status, ps = safe_api("ps", deadline=pull_deadline)
    if status != 200 or ps.get("models") != []:
        raise ProbeFailure("Paired model did not start cold")
    paired.update(primary_unloaded=True, cloud_disabled=True)
    if deadline - time.monotonic() < MIN_EVALUATION_SECONDS:
        paired.update(stage="skipped", reason="insufficient_time")
        return
    paired["stage"] = "running"
    evaluation = paired["evaluation"] = {}
    monitor = Telemetry(deadline).start()
    try:
        if not monitor.wait_started():
            raise ProbeFailure("Paired telemetry unavailable")
        run_evaluation(
            live_root,
            provisioned,
            min(deadline, time.monotonic() + EVALUATION_BUDGET_SECONDS),
            evaluation,
            paired=True,
        )
    finally:
        paired["telemetry"] = monitor.stop()
    if not evaluation.get("complete"):
        raise ProbeFailure("Paired evaluation incomplete")
    paired["stage"] = "finished"
    paired["variations"] = run_variations(live_root, provisioned, deadline, paired=True)


def run_live_mode(report, deadline):
    runtime = report["ollama"] = {"stage": "preflight"}
    active_section = None
    temp_root = None
    server = None
    telemetry = None
    live_root = None
    provisioned = None

    def require_runtime_alive(message):
        if server is None or not server.alive():
            if "error" not in runtime:
                section_error(runtime, "failed", ProbeFailure(message))
            raise ProbeFailure(message)

    try:
        preflight = report["live_preflight"] = live_preflight(report)
        active_section = runtime
        if preflight.get("pass") is not True:
            raise ProbeFailure("Live preflight checks failed")
        temp_root = Path(tempfile.mkdtemp(prefix="forgeai-kaggle-", dir="/tmp"))
        home = temp_root / "ollama"
        home.mkdir(mode=0o700)
        install_runtime(home, runtime, deadline)
        server = RuntimeServer(home, runtime, deadline)
        server.start()
        require_runtime_alive("Runtime exited after startup")
        active_section = None
        live_root = temp_root / "live"
        snapshot_root = live_root / "source"
        provisioning = report["provisioning"] = {"stage": "snapshot"}
        active_section = provisioning
        provisioned = provision_environment(
            live_root, snapshot_root, deadline, provisioning
        )
        active_section = None
        require_runtime_alive("Runtime exited during provisioning")
        model = report["model"] = {
            "stage": "storage_gate",
            "storage_required_bytes": (
                MODEL_BLOB_TOTAL_BYTES + MODEL_STORAGE_HEADROOM_BYTES
            ),
            "storage_headroom_bytes": MODEL_STORAGE_HEADROOM_BYTES,
            "model_blob_total_bytes": MODEL_BLOB_TOTAL_BYTES,
            "tmp_free_bytes": shutil.disk_usage(temp_root).free,
        }
        active_section = model
        if model["tmp_free_bytes"] < model["storage_required_bytes"]:
            raise ProbeFailure("Insufficient temporary storage for model download")
        model["stage"] = "pull"
        pull_model(model, deadline)
        require_runtime_alive("Runtime exited during model download")
        verify_model(home, model, deadline)
        active_section = None
        require_runtime_alive("Runtime exited before inference tests")
        usable = max(0, int(deadline - time.monotonic() - SHUTDOWN_RESERVE_SECONDS))
        budgets = live_test_budgets(usable)
        if budgets is None:
            raise ProbeFailure("Insufficient time for inference tests")
        standalone_deadline = time.monotonic() + budgets["standalone"]
        show = model.get("show") if isinstance(model.get("show"), dict) else {}
        thinking_values = (
            show.get("thinking_values")
            if isinstance(show.get("thinking_values"), list)
            else []
        )
        thinking_default = (
            show.get("thinking_default")
            if isinstance(show.get("thinking_default"), str)
            else ""
        )
        telemetry = Telemetry(deadline).start()
        if not telemetry.wait_started():
            raise ProbeFailure("GPU and RAM baseline unavailable")
        report["telemetry"] = {"standalone": {}, "final": {}}
        active_section = report["standalone"] = {"stage": "running"}
        standalone = report["standalone"] = run_standalone(
            standalone_deadline, telemetry, thinking_values, thinking_default
        )
        active_section = standalone
        require_runtime_alive("Runtime exited during standalone inference")
        report["telemetry"]["standalone"] = telemetry.summary()
        if standalone.get("all_passed") is not True:
            report["forgeai"] = {
                "executed": False,
                "pass": False,
                "stage": "skipped",
                "reason": "standalone_failed",
                "approval_policy": "exact_scoped_only",
                "cases": {},
                "capability_detection": {
                    "pass": False,
                    "capabilities": [],
                    "catalog": [],
                },
            }
            raise ProbeFailure("Standalone inference checks failed")
        active_section = None
        smoke_deadline = min(
            deadline - SHUTDOWN_RESERVE_SECONDS - budgets["evaluation"],
            time.monotonic() + budgets["smoke"],
        )
        forgeai = report["forgeai"] = {
            "executed": False,
            "pass": False,
            "stage": "setup",
            "approval_policy": "exact_scoped_only",
            "cases": {},
            "capability_detection": {
                "pass": False,
                "capabilities": [],
                "catalog": [],
            },
        }
        active_section = forgeai
        run_forgeai_smoke(live_root, provisioned, smoke_deadline, forgeai)
        require_runtime_alive("Runtime exited during ForgeAI smoke")
        if forgeai.get("pass") is not True:
            if "error" not in forgeai:
                section_error(
                    forgeai, "failed", ProbeFailure("ForgeAI live smoke failed")
                )
            raise ProbeFailure("ForgeAI live smoke failed")
        active_section = None
        evaluation_deadline = min(
            deadline - SHUTDOWN_RESERVE_SECONDS,
            time.monotonic() + budgets["evaluation"],
        )
        evaluation = report["evaluation"] = {
            "executed": False,
            "complete": False,
            "stage": "setup",
            "model": MODEL_NAME,
            "protocol": "phase22a-v1",
            "profile": dict(EVALUATION_PROFILE),
            "approval_policy": "exact_scoped_only",
            "cases": {},
            "case_count": 0,
        }
        active_section = evaluation
        primary_monitor = Telemetry(evaluation_deadline).start()
        try:
            if not primary_monitor.wait_started():
                raise ProbeFailure("Primary evaluation telemetry unavailable")
            run_evaluation(live_root, provisioned, evaluation_deadline, evaluation)
        finally:
            report["telemetry"]["primary_evaluation"] = primary_monitor.stop()
        require_runtime_alive("Runtime exited during ForgeAI evaluation")
        if evaluation.get("complete") is not True:
            if "error" not in evaluation:
                section_error(
                    evaluation,
                    "failed",
                    ProbeFailure("ForgeAI live evaluation incomplete"),
                )
            raise ProbeFailure("ForgeAI live evaluation incomplete")
        active_section = None
        # The full one-hour quota is reserved at submission. Never launch a
        # second job or discard verified primary evidence on comparison failure.
        report["variations"] = run_variations(
            live_root,
            provisioned,
            min(
                evaluation_deadline,
                deadline - SHUTDOWN_RESERVE_SECONDS - MIN_EVALUATION_SECONDS - 180,
            ),
        )
        paired = report["paired"] = {}
        try:
            run_pair(
                home,
                live_root,
                provisioned,
                deadline - SHUTDOWN_RESERVE_SECONDS,
                paired,
            )
        except Exception as exc:  # noqa: BLE001 - preserve sanitized primary evidence
            paired.update(stage="failed", error=type(exc).__name__)
        require_runtime_alive("Runtime exited during paired evaluation")
    except Exception as exc:  # noqa: BLE001 - preserve partial results without raw errors
        if active_section is not None and "error" not in active_section:
            section_error(active_section, active_section.get("stage", "failed"), exc)
        if "error" not in report:
            report["error"] = type(exc).__name__
            detail = safe_detail(exc)
            if detail:
                report["detail"] = detail
    finally:
        if server is not None:
            try:
                server.stop()
            except Exception as exc:  # noqa: BLE001 - continue cleanup
                if "error" not in runtime:
                    section_error(runtime, "shutdown", exc)
        if telemetry is not None:
            try:
                final_snapshot = telemetry.stop()
            except Exception as exc:  # noqa: BLE001 - preserve prior samples
                final_snapshot = {"samples": 0, "error": type(exc).__name__}
            report.setdefault("telemetry", {})["final"] = final_snapshot
        _finish_runtime(runtime, temp_root)


def main():
    started = time.monotonic()
    if (
        not re.fullmatch("[a-f0-9]{12}", RUN_ID)
        or MODE not in ("gpu", "ollama", "live")
        or not WORK.is_dir()
    ):
        raise SystemExit("Use the Kaggle workflow to stage this probe.")
    report = {"schema": 1, "run_id": RUN_ID, "mode": MODE}
    try:
        report["system"] = resources()
        compute(report)
    except Exception as exc:  # noqa: BLE001 - redact host GPU errors
        report["gpu_error"] = type(exc).__name__
        detail = safe_detail(exc)
        if detail:
            report["gpu_detail"] = detail
        write_result(report)
        return
    if MODE == "gpu":
        write_result(report)
    elif MODE == "ollama":
        run_ollama_mode(report, started + OLLAMA_EXECUTION_SECONDS)
        write_result(report)
    elif MODE == "live":
        run_live_mode(report, started + LIVE_EXECUTION_SECONDS)
        write_result(report)


if __name__ == "__main__":
    main()
