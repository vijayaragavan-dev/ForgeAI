"""Submit one private Kaggle diagnostic or resume a specific local run."""

import argparse
import hashlib
import json
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
METADATA = "kernel-metadata.json"
PROBE = "gpu_probe.py"
CONFIG = "experiment.json"


class Stopped(Exception):
    """A safe, local explanation, never raw CLI output."""


class InterruptedRequest(Stopped):
    """Only a read-only status operation may retry this error."""


def require(condition, message):
    if not condition:
        raise Stopped(message)


def read_json(path):
    require(
        path.is_file()
        and not path.is_symlink()
        and path.stat().st_nlink == 1
        and path.stat().st_size <= 65536,
        "Missing, linked or oversized JSON.",
    )
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, value):
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, indent=2)


def log(folder, message):
    print(message, flush=True)
    if folder:
        path = folder / "events.jsonl"
        require(
            not path.is_symlink() and (not path.exists() or path.stat().st_nlink == 1),
            "Unsafe event log.",
        )
        with path.open("a", encoding="utf-8") as file:
            print(
                json.dumps({"utc": datetime.now(UTC).isoformat(), "event": message}),
                file=file,
            )


def cli(*args, timeout=45):
    exe = shutil.which("kaggle")
    require(exe, "Kaggle CLI missing from this shell's PATH.")
    command = " ".join(args[:2]) if args[0] == "kernels" else args[0]
    try:
        proc = subprocess.run(
            [exe, *args],
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        raise InterruptedRequest(
            f"Kaggle {command} timed out. Check the existing run before retrying."
        ) from None
    if proc.returncode:
        text = (proc.stdout + proc.stderr).lower()
        for pattern, message in (
            (
                r"unauthorized|authenticate|credentials|login|\b401\b",
                "Use your authenticated terminal.",
            ),
            (r"\b403\b|forbidden", "Check account access and verification."),
            (r"\b429\b|quota|rate limit", "Check quota and wait before retrying."),
            (r"404|not found", "Check the private run and version."),
            (r"accelerator|gpu", "Check free GPU availability."),
            (r"internet", "Check notebook internet permission."),
        ):
            if re.search(pattern, text):
                raise Stopped(f"Kaggle {command} failed. {message}")
        raise InterruptedRequest(
            f"Kaggle {command} failed (exit {proc.returncode}). Check Kaggle directly."
        )
    return proc.stdout


def check(owner, seconds):
    rows = json.loads(cli("quota", "--format", "json"))
    gpu = next((row for row in rows if row["resource"] == "GPU"), None)
    require(
        gpu and re.fullmatch(r"\d+(\.\d+)?h", gpu["remaining"]),
        "GPU quota unavailable.",
    )
    remaining = float(gpu["remaining"][:-1])
    # Account-specific template, never a credential dump or a list of private kernels.
    with tempfile.TemporaryDirectory() as tmp:
        cli("kernels", "init", "-p", tmp)
        active = read_json(Path(tmp) / METADATA)["id"].split("/")[0]
        require(
            active == owner,
            "The authenticated account differs from the metadata owner.",
        )
    print(f"Authenticated; GPU quota remaining: {remaining:.2f}h", flush=True)
    require(
        remaining * 3600 >= seconds + 36,
        "Insufficient free GPU quota including rounding margin.",
    )
    return remaining


def settings():
    cfg = read_json(HERE / CONFIG)
    bounds = {
        "gpu_seconds": (60, 300),
        "ollama_seconds": (120, 600),
        "poll_seconds": (15, 120),
        "monitor_seconds": (60, 1200),
    }
    require(
        cfg.keys() == bounds.keys() | {"accelerator", "probe_sha256"}
        and cfg["accelerator"] == "NvidiaTeslaT4"
        and all(
            type(cfg[k]) is int and lo <= cfg[k] <= hi for k, (lo, hi) in bounds.items()
        ),
        "Unsupported accelerator or invalid time bounds.",
    )
    return cfg


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def payload(run_id, ollama, cfg):
    meta = read_json(HERE / METADATA)
    sources = (
        "dataset_sources",
        "competition_sources",
        "model_sources",
        "kernel_sources",
    )
    require(
        meta.keys()
        == {
            "id",
            "title",
            "code_file",
            "language",
            "kernel_type",
            "is_private",
            "enable_gpu",
            "enable_tpu",
            "enable_internet",
            *sources,
        }
        and re.fullmatch(r"[a-z0-9_]{3,40}/forgeai-gpu", meta["id"])
        and meta["title"] == "ForgeAI GPU"
        and meta["code_file"] == PROBE
        and meta["language"] == "python"
        and meta["kernel_type"] == "script"
        and meta["is_private"] is True
        and meta["enable_gpu"] is True
        and meta["enable_tpu"] is False
        and meta["enable_internet"] is False
        and all(meta[k] == [] for k in sources),
        "Unexpected kernel metadata. Only the private, unattached diagnostic is allowed.",
    )
    meta["id"] += "-" + run_id
    meta["title"] += " " + run_id
    meta["enable_internet"] = ollama
    path = HERE / PROBE
    require(
        not path.is_symlink() and path.is_file() and path.stat().st_size < 65536,
        "Invalid diagnostic file.",
    )
    source = path.read_text(encoding="utf-8")
    require(
        digest(source) == cfg["probe_sha256"],
        "Review the changed probe before updating its digest.",
    )
    source = source.replace('RUN_ID = "UNSTAGED"', f'RUN_ID = "{run_id}"', 1)
    if ollama:
        source = source.replace("PROBE_OLLAMA = False", "PROBE_OLLAMA = True", 1)
    compile(source, PROBE, "exec")
    return meta, source


def submit(folder, ollama, cfg, check_only=False):
    meta, source = payload(folder.name, ollama, cfg)
    seconds = cfg["ollama_seconds" if ollama else "gpu_seconds"]
    remaining = check(meta["id"].split("/")[0], seconds)
    if check_only:
        return
    folder.mkdir(parents=True)
    ref = meta["id"] + "/1"
    record = {
        "ref": ref,
        "metadata": meta,
        "config": cfg,
        "quota_hours": remaining,
        "seconds": seconds,
        "source_sha256": digest(source),
    }
    save(folder / "run.json", record)
    log(
        folder,
        f"Submitting {folder.name} once; {seconds}s remote limit. Check Kaggle if interrupted.",
    )
    with tempfile.TemporaryDirectory() as tmp:
        save(Path(tmp) / METADATA, meta)
        (Path(tmp) / PROBE).write_text(source, encoding="utf-8", newline="\n")
        reply = cli(
            "kernels",
            "push",
            "-p",
            tmp,
            "--accelerator",
            cfg["accelerator"],
            "--timeout",
            str(seconds),
            timeout=90,
        )
    require(
        re.search(r"Kernel version 1 successfully pushed\.", reply)
        and meta["id"] in reply,
        "Unconfirmed submission. Check Kaggle before submitting again.",
    )
    log(folder, "Submitted version 1.")


def monitor(folder, ref, cfg, once=False):
    end = time.monotonic() + cfg["monitor_seconds"]
    interval = cfg["poll_seconds"]
    retried = False
    while (remaining := end - time.monotonic()) > 0:
        try:
            text = cli("kernels", "status", ref, timeout=min(45, remaining))
        except InterruptedRequest:
            if retried or once:
                raise
            retried = True
            log(folder, "Status interrupted. Retrying once after the normal delay.")
            time.sleep(min(interval, max(0, end - time.monotonic())))
            continue
        match = re.search(r'has status "(?:KernelWorkerStatus\.)?([A-Z_]+)"', text)
        require(match, "Unknown Kaggle status format.")
        state = match[1]
        require(
            state
            in {
                "QUEUED",
                "RUNNING",
                "NEW_SCRIPT",
                "COMPLETE",
                "ERROR",
                "CANCEL_REQUESTED",
                "CANCEL_ACKNOWLEDGED",
            },
            "Unknown run state.",
        )
        log(folder, state)
        if state == "COMPLETE":
            return True
        require(
            state in {"QUEUED", "RUNNING", "NEW_SCRIPT"},
            "Kaggle run failed or was cancelled.",
        )
        if once:
            return False
        if state == "RUNNING":
            interval = cfg["poll_seconds"]
        time.sleep(min(interval, max(0, end - time.monotonic())))
        if state == "QUEUED":
            interval = min(120, interval * 2)
    raise Stopped(
        "Local wait limit reached. Resume monitoring this ID; the job may still run."
    )


def fetch(folder, record):
    ref = record["ref"]
    with tempfile.TemporaryDirectory() as tmp:
        cli("kernels", "pull", ref, "-m", "-p", tmp)
        meta = read_json(Path(tmp) / METADATA)
        require(
            meta["id"] == record["metadata"]["id"]
            and meta["is_private"] is True
            and meta["enable_gpu"] is True
            and meta["enable_internet"] is record["metadata"]["enable_internet"],
            "Remote identity, privacy or accelerator settings differ.",
        )
        (script,) = Path(tmp).glob("*.py")
        require(
            digest(script.read_text("utf-8")) == record["source_sha256"],
            "Remote script does not match this submission.",
        )
    log(
        folder,
        "Remote version, privacy, GPU request, network setting and script verified.",
    )
    with tempfile.TemporaryDirectory() as tmp:
        cli(
            "kernels",
            "output",
            ref,
            "-p",
            tmp,
            "--file-pattern",
            r"^result\.json\Z",
            "-q",
        )
        report = read_json(Path(tmp) / "result.json")
    require(
        report["schema"] == 1 and report["run_id"] == folder.name,
        "Stale or unexpected result.",
    )
    target = folder / "result.json"
    if target.exists():
        require(
            read_json(target) == report,
            "Different result already saved; refusing overwrite.",
        )
    else:
        save(target, report)
    log(folder, "Retrieved result.json.")


def analyze(folder, record):
    report = read_json(folder / "result.json")
    require(report["schema"] == 1 and report["run_id"] == folder.name, "Wrong result.")
    require(
        "gpu_error" not in report
        and report["cuda_available"] is True
        and report["cuda"]
        and report["torch"]
        and type(report["gpu_count"]) is int
        and 1 <= report["gpu_count"] == len(report["devices"]) <= 16,
        "Missing CUDA execution evidence. Inspect result.json.",
    )
    # Independent CPU calculation; no local PyTorch or CUDA installation.
    a = [[(row * 64 + col) % 17 for col in range(64)] for row in range(64)]
    expected = [
        [float(sum(x * y for x, y in zip(u, v, strict=True))) for v in a] for u in a
    ]
    checksum = digest(json.dumps(expected))
    total = sum(map(sum, expected))
    for i, device in enumerate(report["devices"]):
        require(
            device["device"] == f"cuda:{i}"
            and device["name"]
            and 0 < device["free_bytes"] <= device["total_bytes"]
            and device["sum"] == total
            and device["sha256"] == checksum,
            "Invalid device or matrix result.",
        )
        log(
            folder,
            f"cuda:{i} verified: 64x64 product, sum {total:.0f}, SHA-256 {checksum}.",
        )
        print(
            f"  {device['name']!a}: {device['free_bytes'] / 2**30:.2f} of "
            f"{device['total_bytes'] / 2**30:.2f} GiB VRAM free"
        )
    system = report["system"]
    memory = system["ram_bytes"]
    print(
        f"Python {system['python']!a}, PyTorch {report['torch']!a}, "
        f"CUDA build {report['cuda']!a}\n"
        f"RAM available/total: {memory['MemAvailable'] / 2**30:.2f}/"
        f"{memory['MemTotal'] / 2**30:.2f} GiB; free working space: "
        f"{system['working_free_bytes'] / 2**30:.2f} GiB; "
        f"free temporary space: {system['tmp_free_bytes'] / 2**30:.2f} GiB"
    )
    if record["metadata"]["enable_internet"]:
        runtime = report.get("ollama", {})
        require(
            runtime.get("stage") == "finished"
            and not runtime.get("error")
            and runtime["cloud_disabled"] is True
            and runtime["empty_catalog"] is True
            and runtime["tool_request_http"] == 404
            and runtime["cuda_devices"] > 0
            and runtime["port_closed"] is True
            and not runtime.get("forced_kill")
            and runtime["temporary_home_removed"] is True,
            "GPU passed; Ollama checks incomplete. Inspect result.json.",
        )
        log(folder, "Model-free Ollama startup, CUDA discovery and shutdown passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for name in ("check", "submit", "run"):
        subs.add_parser(name).add_argument(
            "--ollama",
            action="store_true",
            help="Enable internet for the verified Linux runtime archive only (no weights).",
        )
    for name in ("monitor", "resume", "fetch", "analyze"):
        sub = subs.add_parser(name)
        sub.add_argument("run_id")
        if name == "monitor":
            sub.add_argument("--once", action="store_true")
    args = parser.parse_args()
    run_id = getattr(args, "run_id", None) or secrets.token_hex(6)
    require(re.fullmatch("[a-f0-9]{12}", run_id), "Expected a 12-character run ID.")
    folder = RESULTS / run_id
    require(folder.resolve() == folder, "Linked results path refused.")
    cfg = settings()
    if args.action in {"check", "submit", "run"}:
        submit(folder, args.ollama, cfg, args.action == "check")
        if args.action != "run":
            return
    record = read_json(folder / "run.json")
    ref = record["ref"]
    require(
        re.fullmatch(rf"[a-z0-9_]{{3,40}}/forgeai-gpu-{run_id}/1", ref),
        "Invalid local version reference.",
    )
    if args.action == "monitor":
        monitor(folder, ref, cfg, args.once)
        return
    if args.action != "analyze":
        require(
            monitor(folder, ref, cfg, once=args.action == "fetch"),
            "Run has not completed.",
        )
        fetch(folder, record)
    analyze(folder, record)


if __name__ == "__main__":
    try:
        main()
    except Stopped as exc:
        sys.exit(str(exc))
    except (
        OSError,
        ValueError,
        TypeError,
        AttributeError,
        KeyError,
        SyntaxError,
        RecursionError,
    ) as exc:
        sys.exit(
            f"Invalid local file or Kaggle response ({type(exc).__name__}). Check this run before retrying."
        )
