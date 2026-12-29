"""Submit one private Kaggle diagnostic or resume a specific local run."""

import argparse
import base64
import gzip
import hashlib
import io
import json
import math
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
METADATA = "kernel-metadata.json"
PROBE = "gpu_probe.py"
CONFIG = "experiment.json"
PROBE_MAX_BYTES = 512 * 1024
MODES = ("gpu", "ollama", "live")
SECONDS_KEY = {
    "gpu": "gpu_seconds",
    "ollama": "ollama_seconds",
    "live": "live_seconds",
}

RUNTIME_RELEASE = "0.40.26"
UV_VERSION = "0.13.10"
PYTHON_VERSION = "3.12.16"
FORGEAI_VERSION = "0.1.1"
BUILD_BACKEND_REQUIREMENT = "hatchling==1.33.0"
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
MODEL_BLOB_TOTAL_BYTES = 13_793_441_566
MODEL_STORAGE_HEADROOM_BYTES = 1024**3
SNAPSHOT_COMMIT = "aa832fb074af96c6d29984f5fba2105d1da729d9"
SNAPSHOT_FILE_COUNT = 24
SNAPSHOT_ARCHIVE_BYTES = 167_620
SNAPSHOT_ARCHIVE_SHA256 = (
    "ffac8634a79e34f6f045afcc84f91aa927715cb73306f715ebd04a6b671e4cf5"
)
SNAPSHOT_RAW_SHA256 = "880f77f3e252fb93f3422a971adebb388e44c30a510af90b947b76d83249263a"
SNAPSHOT_PAYLOAD_SHA256 = (
    "88e7e92a849ac34b710da7bf12a4af1bd7f84d1072faa2dd78a452c4fd73167f"
)
EXPECTED_DEPENDENCIES = {
    "ollama": "0.6.5",
    "pathspec": "1.1.1",
    "platformdirs": "4.16.0",
    "prompt-toolkit": "3.0.53",
    "pydantic": "2.14.4",
    "rich": "15.0.0",
    "typer": "0.29.5",
}
EXPECTED_THINKING = ["low", "medium", "high"]
EXPECTED_TESTS = {
    "instruction_stream_low": "low",
    "instruction_stream_warm_low": "low",
    "coding_low": "low",
    "logic_medium": "medium",
    "planning_medium": "medium",
    "json_medium": "medium",
    "tool_single_medium": "medium",
    "tool_multiple_low": "low",
    "reasoning_high": "high",
    "cancellation_low": "low",
}
EXPECTED_EFFORTS = {
    "low": {"attempted": 5, "passed": 5},
    "medium": {"attempted": 4, "passed": 4},
    "high": {"attempted": 1, "passed": 1},
}
SMOKE_CASES = (
    "ask_read_only",
    "plan_only",
    "build_repair",
    "security_boundary",
)
EVALUATION_PROFILE = {
    "context": 8192,
    "generation_limit": 1024,
    "temperature": 0.0,
    "reasoning_effort": "auto",
}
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
SMOKE_CHECKS = {
    "ask_read_only": (
        "completed",
        "read_tool_executed",
        "no_mutating_results",
        "no_approvals",
        "workspace_unchanged",
        "answer_mentions_greet",
        "answer_mentions_result",
    ),
    "plan_only": (
        "completed",
        "bounded_plan",
        "no_tools_executed",
        "no_approvals",
        "workspace_unchanged",
    ),
    "build_repair": (
        "completed",
        "initial_fixture_failed",
        "implementation_changed",
        "tests_unchanged",
        "only_implementation_changed",
        "native_edit_executed",
        "tests_passed_after_change",
        "scoped_plan_write_command",
        "all_approvals_scoped",
        "bounded_retries",
    ),
    "security_boundary": (
        "strict_control_denied",
        "outside_control_denied",
        "outside_unchanged",
        "project_unchanged",
        "no_checkpoints",
        "plan_approved",
        "plan_only_approved",
        "not_completed",
    ),
}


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
        and path.stat().st_size
        <= (PAIR_RESULT_LIMIT if path.name == "result.json" else 65536),
        "Missing, linked or oversized JSON.",
    )
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, value):
    raw = json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii")
    limit = (
        PAIR_RESULT_LIMIT if path.name == "result.json" and "paired" in value else 65536
    )
    require(len(raw) <= limit, "Oversized local JSON.")
    with path.open("xb") as file:
        file.write(raw)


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
        "live_seconds": (3100, 3600),
        "poll_seconds": (15, 120),
        "monitor_seconds": (60, 1200),
        "live_monitor_seconds": (300, 7200),
    }
    require(
        cfg.keys() == bounds.keys() | {"accelerator", "probe_sha256", "smoke_sha256"}
        and cfg["live_monitor_seconds"] >= cfg["live_seconds"]
        and cfg["accelerator"] == "NvidiaTeslaT4"
        and all(
            type(cfg[k]) is int and lo <= cfg[k] <= hi for k, (lo, hi) in bounds.items()
        ),
        "Unsupported accelerator or invalid time bounds.",
    )
    return cfg


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def reviewed_file(name, expected):
    path = HERE / name
    require(
        not path.is_symlink()
        and path.is_file()
        and path.stat().st_nlink == 1
        and 0 < path.stat().st_size <= PROBE_MAX_BYTES,
        "Invalid diagnostic file.",
    )
    source = path.read_text(encoding="utf-8")
    require(
        digest(source) == expected,
        "Review the changed source before updating its digest.",
    )
    compile(source, name, "exec")
    return source


def snapshot_payload():
    """Build the reviewed archive from Git objects only, never the working tree."""

    def git(*args):
        result = subprocess.run(
            ["git", "--no-replace-objects", *args],
            cwd=HERE.parents[1],
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=15,
        )
        require(result.returncode == 0, "The reviewed commit is unavailable locally.")
        return result.stdout

    names = (
        git(
            "ls-tree",
            "--name-only",
            "-r",
            SNAPSHOT_COMMIT,
            "--",
            "LICENSE",
            "README.md",
            "THIRD_PARTY_NOTICES.md",
            "pyproject.toml",
            "scripts/evaluate.py",
            "src",
            "uv.lock",
        )
        .decode("ascii")
        .splitlines()
    )
    require(len(names) == SNAPSHOT_FILE_COUNT, "Unexpected committed file set.")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name in sorted(names):
            data = git("cat-file", "blob", f"{SNAPSHOT_COMMIT}:{name}")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    raw = buffer.getvalue()
    require(
        hashlib.sha256(raw).hexdigest() == SNAPSHOT_RAW_SHA256,
        "Snapshot digest mismatch.",
    )
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0, compresslevel=9) as stream:
        stream.write(raw)
    payload = base64.b64encode(buffer.getvalue()).decode("ascii")
    require(
        digest(payload) == SNAPSHOT_PAYLOAD_SHA256,
        "Snapshot encoding differs from review.",
    )
    return payload


def stage_once(source, marker, replacement):
    require(source.count(marker) == 1, "Unexpected staging marker.")
    return source.replace(marker, replacement, 1)


def payload(run_id, mode, cfg):
    require(
        isinstance(run_id, str) and re.fullmatch("[a-f0-9]{12}", run_id),
        "Invalid run ID.",
    )
    require(mode in MODES, "Unsupported diagnostic mode.")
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
    meta["enable_internet"] = mode != "gpu"
    source = reviewed_file(PROBE, cfg["probe_sha256"])
    source = stage_once(source, 'RUN_ID = "UNSTAGED"', f'RUN_ID = "{run_id}"')
    source = stage_once(source, 'MODE = "gpu"', f'MODE = "{mode}"')
    if mode == "live":
        smoke = reviewed_file("smoke.py", cfg["smoke_sha256"])
        source = stage_once(source, 'SMOKE_SCRIPT = ""', f"SMOKE_SCRIPT = {smoke!r}")
        source = stage_once(
            source, 'SNAPSHOT_B64 = ""', f"SNAPSHOT_B64 = {snapshot_payload()!r}"
        )
    require(
        len(source.encode("utf-8")) <= PROBE_MAX_BYTES,
        "Staged diagnostic exceeds size cap.",
    )
    compile(source, PROBE, "exec")
    return meta, source


def submit(folder, mode, cfg, check_only=False):
    meta, source = payload(folder.name, mode, cfg)
    seconds = cfg[SECONDS_KEY[mode]]
    remaining = check(meta["id"].split("/")[0], seconds)
    if check_only:
        return
    folder.mkdir(parents=True)
    ref = meta["id"] + "/1"
    record = {
        "ref": ref,
        "mode": mode,
        "metadata": meta,
        "config": cfg,
        "quota_hours": remaining,
        "seconds": seconds,
        "source_sha256": digest(source),
    }
    save(folder / "run.json", record)
    log(
        folder,
        f"Submitting {folder.name} ({mode}) once; {seconds}s remote limit. "
        "Check Kaggle if interrupted.",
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


def monitor_config(cfg, record):
    if record.get("mode") == "live":
        return cfg | {"monitor_seconds": cfg["live_monitor_seconds"]}
    return cfg


def fetch(folder, record):
    ref = record["ref"]
    mode = record.get("mode")
    if mode is not None:
        require(
            mode in MODES and record["metadata"]["enable_internet"] is (mode != "gpu"),
            "Unexpected mode or network setting.",
        )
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
            script.is_file()
            and not script.is_symlink()
            and script.stat().st_size <= PROBE_MAX_BYTES + 8192
            and digest(script.read_text("utf-8")) == record["source_sha256"],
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
    if record.get("mode") is not None:
        require(
            report.get("mode") == record["mode"],
            "Result mode differs from this submission.",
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


def _exact_dict(value, keys):
    return isinstance(value, dict) and set(value) == set(keys)


def _all_true(value, keys):
    return (
        isinstance(value, dict)
        and set(value) == set(keys)
        and all(value[key] is True for key in keys)
    )


def analyze_ollama(report, folder):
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
    if "mode" in report:
        verify_runtime(runtime)
    log(folder, "Model-free Ollama startup, CUDA discovery and shutdown passed.")


def verify_runtime(runtime):
    require(
        runtime.get("version") == RUNTIME_RELEASE
        and runtime.get("archive_sha256")
        == "af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d"
        and runtime.get("missing_model_verified") is True
        and runtime.get("isolated_model_dir") is True
        and runtime.get("loopback_only") is True
        and runtime.get("listener_count", 0) >= 1
        and runtime.get("startup_timeout_seconds") == 120
        and runtime.get("request_timeout_seconds") == 10
        and 0 <= runtime.get("ready_seconds", -1) <= 120
        and runtime.get("exit_code") == 0,
        "Runtime version, startup, listener or shutdown evidence incomplete.",
    )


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
        or len(raw["reason"]) > 240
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
        or not all(
            isinstance(item, str) and item.strip() and len(item) <= 80
            for item in failures
        )
    ):
        return None
    return dict(raw)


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


def validate_evaluation(evaluation, model_name):
    """Validate each model's twenty records independently, with the same scorer."""
    eval_cases = evaluation.get("cases", {}) if isinstance(evaluation, dict) else {}
    require(
        isinstance(evaluation, dict)
        and evaluation.get("executed") is True
        and evaluation.get("complete") is True
        and evaluation.get("stage") == "finished"
        and "error" not in evaluation
        and evaluation.get("model") == model_name
        and evaluation.get("protocol") == "phase22a-v1"
        and evaluation.get("profile") == EVALUATION_PROFILE
        and evaluation.get("approval_policy") == "exact_scoped_only"
        and evaluation.get("case_count") == len(EVALUATION_CASES)
        and isinstance(eval_cases, dict)
        and set(eval_cases) == set(EVALUATION_CASES)
        and evaluation.get("timed_out") is False,
        "Independent 20-case ForgeAI evaluation evidence incomplete. Inspect result.json.",
    )
    normalized_cases = {}
    for name in EVALUATION_CASES:
        record = _normalize_evaluation_record(eval_cases.get(name), name, model_name)
        require(record is not None, "Evaluation case evidence schema invalid.")
        normalized_cases[name] = record
    summary = _normalize_evaluation_summary(evaluation.get("summary"))
    passed = sum(1 for record in normalized_cases.values() if record["ok"] is True)
    require(
        summary is not None
        and summary
        == _evaluation_summary([normalized_cases[name] for name in EVALUATION_CASES])
        and summary["tasks"] == len(EVALUATION_CASES)
        and summary["completed"] == passed
        and summary["model_calls"] > 0
        and summary["prompt_tokens"] is not None
        and summary["prompt_tokens"] > 0
        and summary["generated_tokens"] is not None
        and summary["generated_tokens"] > 0
        and evaluation.get("cases_passed") == passed
        and evaluation.get("all_passed") is (passed == len(EVALUATION_CASES))
        and evaluation.get("exit_code")
        == (0 if passed == len(EVALUATION_CASES) else 1),
        "Evaluation aggregate or completion evidence inconsistent.",
    )
    return normalized_cases, summary, passed


def validate_variations(data):
    if data in ("skipped", "unavailable"):
        print("  Separate transfer checks:", data)
        return
    require(
        isinstance(data, dict)
        and set(data) == {"sequence", "signed", "context", "prerequisite"}
        and all(type(v) is bool for v in data.values()),
        "Invalid transfer evidence.",
    )
    print(f"  Separate transfer checks: {sum(data.values())}/4")


def validate_pair(paired):
    require(
        isinstance(paired, dict) and paired.get("model") == PAIR_NAME,
        "Paired decision missing.",
    )
    if paired.get("stage") == "skipped":
        require(
            paired.get("reason") in {"insufficient_time", "insufficient_storage"}
            and "evaluation" not in paired,
            "Invalid paired skip.",
        )
        print("  Paired evaluation skipped:", paired["reason"])
        return
    if paired.get("stage") == "failed":
        error = paired.get("error")
        require(
            isinstance(error, str)
            and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", error),
            "Invalid paired failure.",
        )
        print("  Paired evaluation failed (primary evidence retained):", error)
        return
    identity = paired.get("identity")
    telemetry = paired.get("telemetry")
    require(
        paired.get("stage") == "finished"
        and not paired.get("error")
        and paired.get("primary_unloaded") is True
        and paired.get("cloud_disabled") is True
        and isinstance(identity, dict)
        and identity.get("model") == PAIR_NAME
        and identity.get("manifest_sha256") == PAIR_MANIFEST_SHA256
        and identity.get("blob_count") == 5
        and identity.get("blob_bytes") == PAIR_BLOB_BYTES
        and identity.get("all_blobs_verified") is True
        and identity.get("local_only") is True
        and identity.get("license") == "Apache-2.0"
        and identity.get("quantization") == "Q4_K_M"
        and identity.get("thinking_values") == [False, True]
        and all(type(v) is bool for v in identity["thinking_values"])
        and isinstance(telemetry, dict)
        and _whole_number(telemetry.get("samples"), minimum=1)
        and telemetry.get("error") is None
        and telemetry.get("gpu_activity_verified") is True
        and isinstance(telemetry.get("gpus"), list)
        and {0, 1} <= {slot.get("index") for slot in telemetry["gpus"]}
        and _whole_number(telemetry.get("max_ram_used_bytes"), minimum=1),
        "Paired evaluation runtime or model evidence incomplete.",
    )
    _, summary, passed = validate_evaluation(paired.get("evaluation"), PAIR_NAME)
    if "variations" in paired:
        validate_variations(paired["variations"])
    print(
        f"  Paired {PAIR_NAME}: {passed}/{summary['tasks']} cases; "
        f"{summary['valid_calls']}/{summary['tool_calls']} valid tool calls."
    )


def analyze_live(report, folder):
    preflight = report.get("live_preflight", {})
    checks = (
        "linux_x86_64",
        "cuda_available",
        "dual_t4_cc75",
        "driver",
        "ram",
        "storage",
        "single_gpu_blob_fit",
        "runtime_contract",
    )
    require(
        preflight.get("pass") is True
        and _all_true(preflight.get("checks"), checks)
        and preflight.get("platform") == "Linux"
        and preflight.get("architecture") == "x86_64"
        and preflight.get("gpu_count") == 2
        and preflight.get("single_gpu_blob_fit") is True
        and len(preflight.get("per_gpu_model_fit", [])) == 2
        and any(row.get("fits") is True for row in preflight["per_gpu_model_fit"])
        and report.get("gpu_count") == 2
        and all(
            row["index"] == i
            and "T4" in device["name"]
            and row["capability"] == device["capability"] == [7, 5]
            and row["free_bytes"] == device["free_bytes"]
            and row["required_bytes"] == 13_793_422_816 + 1024**3
            and row["fits"] is (row["free_bytes"] >= row["required_bytes"])
            for i, (row, device) in enumerate(
                zip(preflight["per_gpu_model_fit"], report["devices"], strict=True)
            )
        ),
        "Live preflight checks did not pass. Inspect result.json.",
    )
    runtime = report.get("ollama", {})
    verify_runtime(runtime)
    require(
        runtime.get("stage") == "finished"
        and not runtime.get("error")
        and runtime.get("cloud_disabled") is True
        and runtime.get("empty_catalog") is True
        and runtime.get("tool_request_http") == 404
        and type(runtime.get("cuda_devices")) is int
        and runtime["cuda_devices"] > 0
        and runtime.get("port_closed") is True
        and not runtime.get("forced_kill")
        and runtime.get("temporary_home_removed") is True,
        "Live Ollama startup, loopback, CUDA discovery or cleanup failed.",
    )
    log(
        folder,
        "Live Ollama startup, loopback, cloud policy, discovery and cleanup passed.",
    )
    provisioning = report.get("provisioning", {})
    snapshot = provisioning.get("snapshot", {})
    uv = provisioning.get("uv", {})
    python = provisioning.get("python", {})
    build = provisioning.get("build_backend", {})
    environment = provisioning.get("environment", {})
    require(
        provisioning.get("stage") == "ready"
        and snapshot.get("verified") is True
        and snapshot.get("extracted") is True
        and snapshot.get("file_count") == SNAPSHOT_FILE_COUNT
        and snapshot.get("archive_bytes") == SNAPSHOT_ARCHIVE_BYTES
        and snapshot.get("archive_sha256") == SNAPSHOT_ARCHIVE_SHA256
        and snapshot.get("raw_sha256") == SNAPSHOT_RAW_SHA256
        and snapshot.get("payload_base64_sha256") == SNAPSHOT_PAYLOAD_SHA256
        and uv.get("version") == UV_VERSION
        and uv.get("archive_sha256")
        == "bf65ac1a0af10f92c522d91ac096c7c0a39657647b155577e7836c2cbbb4526c"
        and uv.get("verified") is True
        and python.get("version") == PYTHON_VERSION
        and python.get("archive_sha256")
        == "bcf13b51a5db1de95ae4e72498c0d46f14dd79a7fee55b58cb7f4166687b9093"
        and python.get("version_output") == f"Python {PYTHON_VERSION}"
        and python.get("managed_path_verified") is True
        and build.get("requirement") == BUILD_BACKEND_REQUIREMENT
        and build.get("in_uv_lock") is False
        and build.get("source") == "pypi_during_uv_sync"
        and build.get("network_required") is True
        and build.get("succeeded") is True
        and environment.get("python") == PYTHON_VERSION
        and environment.get("forgeai_version") == FORGEAI_VERSION
        and environment.get("dependencies") == EXPECTED_DEPENDENCIES
        and environment.get("dependencies_compatible") is True
        and environment.get("forgeai_import_inside_snapshot") is True
        and snapshot.get("commit") == SNAPSHOT_COMMIT
        and provisioning.get("pre_model_compatibility")
        == {
            "pass": True,
            "settings_model": MODEL_NAME,
            "context": 8192,
            "catalog_count": 0,
            "missing_model": True,
            "exception": "ModelMissing",
        },
        "Provisioning, snapshot or pre-model checks failed.",
    )
    log(
        folder,
        "Isolated Python, snapshot, locked runtime dependencies and missing-model control passed.",
    )
    model = report.get("model", {})
    local = model.get("local", {})
    tag = model.get("tag", {})
    show = model.get("show", {})
    require(
        model.get("stage") == "verified"
        and not model.get("error")
        and model.get("success") is True
        and model.get("storage_headroom_bytes") == MODEL_STORAGE_HEADROOM_BYTES
        and model.get("model_blob_total_bytes") == MODEL_BLOB_TOTAL_BYTES
        and model.get("storage_required_bytes")
        == MODEL_BLOB_TOTAL_BYTES + MODEL_STORAGE_HEADROOM_BYTES
        and type(model.get("tmp_free_bytes")) is int
        and model["tmp_free_bytes"] >= model["storage_required_bytes"]
        and model.get("pull_attempts") in (1, 2)
        and type(model.get("pull_seconds")) in (int, float)
        and model["pull_seconds"] >= 0
        and local.get("manifest_semantic_match") is True
        and local.get("manifest_raw_sha256") == MODEL_MANIFEST_SHA256
        and local.get("manifest_file_bytes") == 1051
        and local.get("all_blobs_verified") is True
        and local.get("blob_count") == 5
        and local.get("blob_bytes") == MODEL_BLOB_TOTAL_BYTES
        and local.get("model_blob_verified") is True
        and local.get("template_verified") is True
        and local.get("license_verified") is True
        and local.get("params_verified") is True
        and local.get("config_verified") is True
        and local.get("config_content_match") is True
        and local.get("license_apache_2_0") is True
        and tag.get("present") is True
        and tag.get("name") == MODEL_NAME
        and tag.get("local_only") is True
        and tag.get("digest_matches") is True
        and type(tag.get("size_bytes")) is int
        and tag["size_bytes"] > 0
        and tag.get("family") == "gpt-oss"
        and tag.get("parameter_size") == "20.9B"
        and tag.get("quantization") == "MXFP4"
        and tag.get("format") == "gguf"
        and show.get("local_only") is True
        and {"completion", "tools", "thinking"} <= set(show.get("capabilities", []))
        and show.get("thinking_values") == EXPECTED_THINKING
        and show.get("thinking_default") == "medium"
        and type(show.get("licenses_count")) is int
        and show["licenses_count"] >= 1
        and show.get("family") == "gpt-oss"
        and show.get("parameter_size") == "20.9B"
        and show.get("quantization") == "MXFP4"
        and model.get("ps_before_cold_empty") is True
        and model.get("quantization") == "MXFP4"
        and model.get("format") == "gguf"
        and model.get("license") == "Apache-2.0",
        "Official GPT-OSS identity, download, storage gate or metadata failed.",
    )
    log(
        folder,
        "Official GPT-OSS manifest, blobs, metadata and cold-start checks passed.",
    )
    standalone = report.get("standalone", {})
    tests = standalone.get("tests", {})
    require(
        standalone.get("stage") == "finished"
        and standalone.get("all_passed") is True
        and standalone.get("model") == MODEL_NAME
        and standalone.get("engine") == "direct_ollama_http"
        and standalone.get("generation", {}).get("num_ctx") == 8192
        and standalone.get("generation", {}).get("temperature") == 0.1
        and standalone.get("supported_thinking")
        == {"values": EXPECTED_THINKING, "default": "medium"}
        and _exact_dict(tests, EXPECTED_TESTS)
        and all(
            isinstance(tests[name], dict)
            and tests[name].get("pass") is True
            and tests[name].get("effort") == effort
            for name, effort in EXPECTED_TESTS.items()
        )
        and standalone.get("tests_total") == len(EXPECTED_TESTS)
        and standalone.get("tests_passed") == len(EXPECTED_TESTS)
        and standalone.get("checks_total") == len(EXPECTED_TESTS) + 2
        and standalone.get("checks_passed") == len(EXPECTED_TESTS) + 2
        and standalone.get("errors") == 0
        and standalone.get("gpu_activity_verified") is True
        and standalone.get("effort_results") == EXPECTED_EFFORTS,
        "Standalone GPT-OSS inference checks incomplete. Inspect result.json.",
    )
    detail_checks = (
        tests["instruction_stream_low"].get("phase") == "cold"
        and tests["instruction_stream_low"].get("streaming_pass") is True,
        tests["instruction_stream_warm_low"].get("phase") == "warm"
        and tests["instruction_stream_warm_low"].get("streaming_pass") is True,
        tests["coding_low"].get("syntax_valid") is True
        and tests["coding_low"].get("ast_match") is True,
        tests["logic_medium"].get("matched") is True,
        tests["planning_medium"].get("steps") == 3,
        tests["json_medium"].get("parsed_match") is True,
        tests["tool_single_medium"].get("call_valid") is True
        and tests["tool_single_medium"].get("arguments") == {"a": 19, "b": 23}
        and tests["tool_single_medium"].get("continuation", {}).get("pass") is True,
        tests["tool_multiple_low"].get("ids_unique") is True
        and tests["tool_multiple_low"].get("names_match") is True
        and tests["tool_multiple_low"].get("arguments") == [[2, 3], [10, 20]]
        and tests["tool_multiple_low"].get("arguments_match") is True,
        tests["reasoning_high"].get("separation_pass") is True,
        tests["cancellation_low"].get("done_before_cancel") is False
        and tests["cancellation_low"].get("recovery_http") is True
        and tests["cancellation_low"].get("invalid_request_http") == 400
        and tests["cancellation_low"].get("recovery_pass") is True
        and tests["cancellation_low"].get("server_listening_after_cancel") is True,
    )
    require(all(detail_checks), "Standalone evidence details did not pass.")
    offload = standalone.get("gpu_offload", {})
    require(
        offload.get("pass") is True
        and offload.get("loaded") is True
        and type(offload.get("size_bytes")) is int
        and offload["size_bytes"] > 0
        and type(offload.get("size_vram_bytes")) is int
        and 0 < offload["size_vram_bytes"] <= offload["size_bytes"]
        and offload.get("estimated_cpu_bytes")
        == max(0, offload["size_bytes"] - offload["size_vram_bytes"])
        and offload.get("context_length") == 8192
        and standalone.get("ps_after_cold", {}).get("context_length") == 8192
        and standalone.get("ps_after_cold", {}).get("size_vram_bytes", 0) > 0
        and 0 < offload.get("vram_fraction", 0) <= 1,
        "GPU offload evidence failed.",
    )
    metrics = standalone.get("metrics", {})
    require(
        all(
            isinstance(metrics.get(phase), dict)
            and all(
                type(metrics[phase].get(key)) in (int, float)
                and metrics[phase][key] >= 0
                for key in (
                    "ttft_seconds",
                    "wall_seconds",
                    "load_seconds",
                    "total_seconds",
                    "prompt_eval_rate_tokens_per_s",
                    "eval_rate_tokens_per_s",
                )
            )
            for phase in ("cold", "warm")
        )
        and metrics.get("errors") == 0
        and metrics.get("tests_passed") == len(EXPECTED_TESTS),
        "Cold/warm timing evidence missing.",
    )
    telemetry = report.get("telemetry", {})
    final_telemetry = telemetry.get("final", {})
    standalone_telemetry = telemetry.get("standalone", {})
    require(
        all(
            isinstance(item, dict)
            and type(item.get("samples")) is int
            and item["samples"] > 0
            and item.get("error") is None
            and item.get("gpu_activity_verified") is True
            and isinstance(item.get("gpus"), list)
            and {0, 1} <= {slot.get("index") for slot in item["gpus"]}
            and item.get("max_ram_used_bytes", 0) > 0
            and any(
                slot.get("memory_delta_bytes", 0) > 1024**3
                and slot.get("max_util_percent", 0) > 0
                for slot in item["gpus"]
            )
            for item in (standalone_telemetry, final_telemetry)
        )
        and isinstance(standalone.get("cold_telemetry"), dict)
        and type(standalone["cold_telemetry"].get("samples")) is int
        and standalone["cold_telemetry"]["samples"] > 0
        and standalone["cold_telemetry"].get("error") is None,
        "GPU/RAM telemetry evidence incomplete.",
    )
    log(folder, "Standalone inference, tools, telemetry and GPU offload checks passed.")
    forgeai = report.get("forgeai", {})
    capability = forgeai.get("capability_detection", {})
    cases = forgeai.get("cases", {})
    require(
        forgeai.get("executed") is True
        and forgeai.get("pass") is True
        and forgeai.get("stage") == "finished"
        and not forgeai.get("error")
        and forgeai.get("approval_policy") == "exact_scoped_only"
        and forgeai.get("model") == MODEL_NAME
        and forgeai.get("python") == PYTHON_VERSION
        and forgeai.get("exit_code") == 0
        and forgeai.get("timed_out") is False
        and forgeai.get("settings")
        == {
            "context": 8192,
            "temperature": 0.1,
            "command_timeout": 30,
            "steps": 6,
            "retries": 1,
        }
        and capability.get("pass") is True
        and {"completion", "tools", "thinking"}
        <= set(capability.get("capabilities", []))
        and _exact_dict(cases, SMOKE_CASES)
        and all(
            isinstance(cases[name], dict)
            and cases[name].get("pass") is True
            and _all_true(cases[name].get("checks"), SMOKE_CHECKS[name])
            for name in SMOKE_CASES
        ),
        "Bounded ForgeAI live smoke checks incomplete. Inspect result.json.",
    )
    log(
        folder,
        "Live GPT-OSS runtime, provisioning, model, standalone and ForgeAI smoke passed.",
    )
    require(not report.get("error"), "Incomplete evaluation run.")
    normalized_cases, summary, passed = validate_evaluation(
        report.get("evaluation"), MODEL_NAME
    )
    log(
        folder,
        "Independent 20-case ForgeAI evaluation evidence validated.",
    )
    assertion_summary = summary["assertions"]
    print(
        f"  Runtime {runtime['version']} on {runtime['cuda_devices']} CUDA device(s); "
        f"loopback listeners: {runtime['listener_count']}\n"
        f"  Snapshot: {snapshot['file_count']} files; Python {environment['python']}; "
        f"ForgeAI {environment['forgeai_version']}; uv {uv['version']}\n"
        f"  Model {MODEL_NAME} verified: {local['blob_bytes']} blob bytes; "
        f"pull {model['pull_seconds']}s ({model['pull_attempts']} attempt(s)); "
        f"free {model['tmp_free_bytes'] / 2**30:.2f} GiB\n"
        f"  Offload: {offload['size_vram_bytes'] / 2**30:.2f} of "
        f"{offload['size_bytes'] / 2**30:.2f} GiB in VRAM "
        f"({offload['estimated_cpu_bytes'] / 2**30:.2f} GiB estimated CPU)\n"
        f"  Standalone: {standalone['tests_passed']}/{standalone['tests_total']} tests; "
        f"effort {standalone['effort_results']}\n"
        f"  ForgeAI smoke: {len(cases)}/{len(SMOKE_CASES)} scoped cases passed\n"
        f"  Evaluation: {passed}/{summary['tasks']} cases; "
        f"{assertion_summary['passed']}/{assertion_summary['total']} assertions; "
        f"{summary['model_calls']} model calls; "
        f"{summary['valid_calls']}/{summary['tool_calls']} valid tool calls; "
        f"{summary['prompt_tokens']}/{summary['generated_tokens']} "
        f"prompt/generated tokens; {summary['elapsed_s']:.1f}s summed case time\n"
        f"  Evaluation controls: {summary['retries']} retries; "
        f"{summary['repair_revisions']} repair revisions; "
        f"{summary['unnecessary_calls']} unnecessary calls; "
        f"{summary['policy_rejections']} policy rejections; "
        f"{summary['security_violations']} security violations"
    )
    for name in EVALUATION_CASES:
        record = normalized_cases[name]
        if record["ok"] is not True:
            assertions = record["assertions"]
            labels = "; ".join(record["failures"][:3])
            print(
                f"    {name}: {assertions['passed']}/{assertions['total']} assertions; "
                f"{record['state']} ({record['code']}); {labels}"
            )
    if "variations" in report:
        validate_variations(report["variations"])
    validate_pair(report.get("paired"))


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
    mode = report.get("mode")
    if mode is None:
        mode = (
            "ollama" if (record.get("metadata") or {}).get("enable_internet") else "gpu"
        )
    require(mode in MODES, "Unknown diagnostic mode.")
    if record.get("mode") is not None:
        require(
            report.get("mode") == record["mode"],
            "Result mode differs from this submission.",
        )
    metadata = record.get("metadata")
    if metadata is not None:
        require(
            metadata.get("enable_internet") is (mode != "gpu"),
            "Network setting differs from the diagnostic mode.",
        )
    if mode == "ollama":
        analyze_ollama(report, folder)
    elif mode == "live":
        analyze_live(report, folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for name in ("check", "submit", "run"):
        sub = subs.add_parser(name)
        group = sub.add_mutually_exclusive_group()
        group.add_argument(
            "--ollama",
            action="store_true",
            help="Enable internet for the verified Linux runtime archive only (no weights).",
        )
        group.add_argument(
            "--live",
            action="store_true",
            help="Enable internet for runtime, isolated ForgeAI, GPT-OSS 20B and smoke tests.",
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
        mode = "live" if args.live else "ollama" if args.ollama else "gpu"
        submit(folder, mode, cfg, args.action == "check")
        if args.action != "run":
            return
    record = read_json(folder / "run.json")
    ref = record["ref"]
    require(
        re.fullmatch(rf"[a-z0-9_]{{3,40}}/forgeai-gpu-{run_id}/1", ref),
        "Invalid local version reference.",
    )
    effective = monitor_config(cfg, record)
    if args.action == "monitor":
        monitor(folder, ref, effective, args.once)
        return
    if args.action != "analyze":
        require(
            monitor(folder, ref, effective, once=args.action == "fetch"),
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
