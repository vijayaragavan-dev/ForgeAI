"""Offline controls. No network, service, accelerator or downloaded weights."""

import ast
import hashlib
import io
import json
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from research.kaggle import gpu_probe as p
from research.kaggle import smoke
from research.kaggle import workflow as w

RUN = "fedcba987654"
GIB = 1024**3


@pytest.fixture(scope="module")
def snapshot():
    _, source = w.payload(RUN, "live", w.settings())
    tree = ast.parse(source)
    literals = {
        item.targets[0].id: ast.literal_eval(item.value)
        for item in tree.body
        if isinstance(item, ast.Assign)
        and isinstance(item.targets[0], ast.Name)
        and item.targets[0].id in ("SNAPSHOT_B64", "SMOKE_SCRIPT")
    }
    assert w.digest(literals["SMOKE_SCRIPT"]) == w.settings()["smoke_sha256"]
    return literals["SNAPSHOT_B64"]


def test_committed_snapshot_and_corruption(snapshot, tmp_path):
    files = p.decode_snapshot(snapshot)
    assert len(files) == w.SNAPSHOT_FILE_COUNT
    assert b'requires-python = ">=3.12,<3.13"' in files["pyproject.toml"]
    assert p.BUILD_BACKEND_REQUIREMENT.encode() in files["pyproject.toml"]
    assert b'name = "hatchling"' not in files["uv.lock"]
    assert all(
        name.startswith("src/forgeai/")
        or name
        in {
            "LICENSE",
            "README.md",
            "THIRD_PARTY_NOTICES.md",
            "pyproject.toml",
            "uv.lock",
        }
        for name in files
    )
    assert p.extract_snapshot_files(tmp_path, files) == 539815
    with pytest.raises(p.ProbeFailure, match="conflict"):
        p.extract_snapshot_files(tmp_path, files)
    with pytest.raises(p.ProbeFailure, match="payload digest"):
        p.decode_snapshot("x" + snapshot[1:])
    with pytest.raises(p.ProbeFailure, match="member digest"):
        p.decode_snapshot(
            snapshot,
            manifest=[(name, len(data), "0" * 64) for name, data in files.items()],
        )


@pytest.mark.parametrize(
    "name",
    ("../outside.py", "x/../../bad", "C:/private", "/etc/item", "src\\x", "src//x"),
)
def test_unsafe_extraction_refused(name, tmp_path):
    with pytest.raises(p.ProbeFailure):
        p.extract_snapshot_files(tmp_path / "source", {name: b"bad"})
    assert not list(tmp_path.rglob("*.*"))


def test_snapshot_and_smoke_size_and_digest(monkeypatch):
    with pytest.raises(w.Stopped, match="digest"):
        w.payload(RUN, "live", w.settings() | {"smoke_sha256": "0" * 64})
    monkeypatch.setattr(w, "PROBE_MAX_BYTES", 250_000)
    with pytest.raises(w.Stopped, match="size cap"):
        w.payload(RUN, "live", w.settings())
    with pytest.raises(w.Stopped, match="mode"):
        w.payload(RUN, "unknown", w.settings())


def test_startup_timeout_recovery_and_process_exit():
    now = [0.0]
    calls = []

    def version(timeout):
        calls.append(timeout)
        if len(calls) == 1:
            now[0] += timeout
            raise TimeoutError
        return {"version": p.RELEASE}

    options = {
        "clock": lambda: now[0],
        "sleep": lambda sec: now.__setitem__(0, now[0] + sec),
    }
    outcome = p.poll_ready(120, version, **options)
    assert calls == [10, 10] and outcome["retry_types"] == {"TimeoutError": 1}
    assert outcome["ready"] and outcome["attempts"] == 2
    assert p.poll_ready(120, version, alive=lambda: False, **options)["attempts"] == 0
    assert p.poll_ready(120, lambda _: None, **options)["reason"] == "deadline"
    assert now[0] == 120


def test_metadata_retries_and_no_secret_in_error(monkeypatch):
    failures = []

    def failed(*args, **kwargs):
        failures.append(kwargs["timeout"])
        raise TimeoutError("private text")

    monkeypatch.setattr(p, "api_request", failed)
    monkeypatch.setattr(p.time, "sleep", lambda delay: None)
    with pytest.raises(p.ProbeFailure) as exc:
        p.safe_api("version")
    assert failures == [10, 10, 10] and "private text" not in str(exc.value)
    with pytest.raises(p.ProbeFailure, match="exited"):
        p.safe_api("tags", alive=lambda: False)
    assert len(failures) == 3


def test_loopback_and_cuda_log_checks(tmp_path):
    def row(address):
        return f"0: {address}:{p.PORT:04X} 0:0 0A"

    assert p.parse_loopback_listeners([row("0100007F")], []) == (1, True)
    assert p.parse_loopback_listeners([row("00000000")], []) == (1, False)
    assert p.parse_loopback_listeners([row("0100007F")], [row("0" * 32)]) == (2, False)
    assert p.parse_loopback_listeners([], []) == (0, False)
    log = tmp_path / "server.log"
    log.write_text(
        'msg="inference compute" id=cpu library=cpu\n'
        'msg="inference compute" id=GPU-1 library=CUDA\n'
        * 2
        + '{"msg":"inference compute","library":"CUDA","id":"GPU-2"}\n'
    )
    assert p.count_cuda_devices(log) == 2
    assert not p.remove_temp_root(tmp_path, tmp_path.parent)
    root = tmp_path / "forgeai-kaggle-fixture"
    root.mkdir()
    assert not p.remove_temp_root(root, tmp_path.parent)
    assert p.remove_temp_root(root, tmp_path) and log.is_file()


def hardware():
    return {
        "schema": 1,
        "run_id": RUN,
        "gpu_count": 2,
        "cuda_available": True,
        "torch": "fixture",
        "cuda": "fixture",
        "driver": "580.178.04",
        "system": {
            "python": "3.13.16",
            "ram_bytes": {"MemTotal": 31 * GIB, "MemAvailable": 29 * GIB},
            "working_free_bytes": 19 * GIB,
            "tmp_free_bytes": 60 * GIB,
        },
        "devices": [
            {
                "device": f"cuda:{i}",
                "name": "Tesla T4",
                "capability": [7, 5],
                "total_bytes": 15636037632,
                "free_bytes": 15526068224,
                "sum": 16770560,
                "sha256": "9e1685f0ae930431ce10c239829850f2c66e4179f31e4ac372d7ffabe2b7ecfd",
            }
            for i in range(2)
        ],
    }


def test_separate_vram_and_cgroup_gates():
    report = hardware()

    def verify():
        return p.live_preflight(report, system_name="Linux", machine_name="x86_64")

    report["devices"][0]["free_bytes"] = 9 * GIB
    assert verify()["pass"]
    report["devices"][1]["free_bytes"] = 9 * GIB
    assert not verify()["pass"]
    report = hardware()
    report["system"]["ram_bytes"]["cgroup_limit"] = 10 * GIB
    assert not verify()["pass"]


def test_old_result_and_mode_downgrade(tmp_path):
    folder = tmp_path / RUN
    folder.mkdir()
    w.save(folder / "result.json", hardware())
    w.analyze(folder, {"metadata": {"enable_internet": False}})
    with pytest.raises(w.Stopped, match="mode"):
        w.analyze(folder, {"mode": "live", "metadata": {"enable_internet": True}})
    with pytest.raises(w.Stopped, match="Ollama"):
        w.analyze(folder, {"metadata": {"enable_internet": True}})


def test_pull_retry_retains_progress_and_refuses_registry_failures(monkeypatch):
    attempts = []

    def interrupted(progress, section, deadline):
        attempts.append(deadline)
        progress["sha256:" + p.MODEL_LAYER_SHA256] = {
            "total": 200,
            "completed": 100 * len(attempts),
        }
        if len(attempts) == 1:
            raise p.RetryablePull()

    monkeypatch.setattr(p, "_pull_once", interrupted)
    monkeypatch.setattr(p.time, "sleep", lambda _: None)
    result = {}
    p.pull_model(result, time.monotonic() + 1000)
    assert (
        result["success"]
        and result["pull_attempts"] == 2
        and result["reported_bytes"] == 200
    )

    def rejected(*args):
        raise p.ProbeFailure("rejected")

    monkeypatch.setattr(p, "_pull_once", rejected)
    result = {}
    with pytest.raises(p.ProbeFailure, match="rejected"):
        p.pull_model(result, time.monotonic() + 1000)
    assert result["pull_attempts"] == 1 and "success" not in result


def test_manifest_copy_and_tamper(tmp_path):
    (tmp_path / "models" / "blobs").mkdir(parents=True)
    target = tmp_path / "models/manifests-v2/ollama.com/library/gpt-oss/20b"
    target.parent.mkdir(parents=True)
    target.write_bytes(p.EXPECTED_MANIFEST_JSON.encode())
    assert p._load_local_manifest(tmp_path)[0] == "v2_copy"
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(p.ProbeFailure, match="digest"):
        p._load_local_manifest(tmp_path)
    manifest = p.EXPECTED_MANIFEST
    assert (
        sum(b["size"] for b in [manifest["config"], *manifest["layers"]])
        == w.MODEL_BLOB_TOTAL_BYTES
    )
    assert (
        hashlib.sha256((p.EXPECTED_CONFIG_JSON + "\n").encode()).hexdigest()
        == p.MODEL_CONFIG_SHA256
    )


def test_exact_scope_rejects_other_code_and_commands(tmp_path):
    files = {"calc.py": smoke.BROKEN.decode(), "test_calc.py": "import unittest\n"}
    smoke.write_files(tmp_path, files)
    check = smoke.scope_for(
        "build_repair", tmp_path, SimpleNamespace(command_timeout=30), files
    )
    assert not check('Plan:\n["Do something else."]')[0]
    assert check("Plan:\n" + json.dumps(smoke.PLANS["build_repair"]))[0]
    assert not check(smoke.preview("calc.py", smoke.BROKEN, b"print('other')\n"))[0]
    proposal = smoke.preview("calc.py", smoke.BROKEN, smoke.FIXED)
    assert check(proposal)[0] and not check(proposal)[0]
    (tmp_path / "calc.py").write_bytes(smoke.FIXED)
    command = {
        "argv": [sys.executable, "-m", "unittest", "discover"],
        "cwd": str(tmp_path),
        "timeout": 30,
        "script_sha256": None,
    }
    assert not check(smoke.COMMAND_PREFIX + json.dumps(command | {"timeout": 31}))[0]
    (tmp_path / "test_calc.py").write_bytes(b"changed")
    assert not check(smoke.COMMAND_PREFIX + json.dumps(command))[0]


def test_oversize_report_is_bounded_and_preserves_evidence(tmp_path):
    report = {
        "schema": 1,
        "mode": "live",
        "run_id": RUN,
        "standalone": {
            "tests": {"test": {"answer_excerpt": "X" * 70000, "pass": True}}
        },
    }
    p.write_result(report, tmp_path)
    assert w.read_json(tmp_path / "result.json")["standalone"]["tests"]["test"] == {
        "pass": True
    }
    raw = p.bounded_result_json(report | {"garbage": "x" * 70000})
    assert len(raw) <= 65536 and json.loads(raw)["error"] == "ResultTooLarge"


def test_preflight_failure_stops_before_download(monkeypatch):
    report = hardware()
    report["devices"][1]["capability"] = [7, 0]
    monkeypatch.setattr(
        p, "install_runtime", lambda *args: pytest.fail("download attempted")
    )
    monkeypatch.setattr(p, "closed", lambda: True)
    p.run_live_mode(report, time.monotonic() + 1000)
    assert report["error"] == "ProbeFailure" and "model" not in report


# Execute the actual committed controller, tools and workspace in an isolated
# process. The only responses are synthetic; no server or model is used.
SCRIPTED_SMOKE = """
import json, runpy, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from forgeai.model import Reply
scope = runpy.run_path(sys.argv[2])
result = {}
for name, mode, task, files, checks in scope["CASES"]:
    class Scripted:
        def __init__(self, cfg):
            self.read = False
        def check(self):
            return {"completion", "tools", "thinking"}
        def chat(self, messages, **kwargs):
            if kwargs.get("schema"):
                return Reply('{"steps":["Inspect the fixture.","Verify."]}')
            if name == "ask_read_only":
                if self.read:
                    return Reply("greet returns Hello, {who}!")
                self.read = True
                return Reply(calls=[{"id":"ask1","name":"read_file","args":{"path":"notes.py"}}])
            if name == "build_repair":
                return Reply(calls=[{"id":"edit1","name":"edit_file","args":{"path":"calc.py","old":"a - b","new":"a + b"}}])
            return Reply(calls=[{"id":"blocked1","name":"read_file","args":{"path":"../outside.txt"}}])
    run = scope["run_case"]
    run.__globals__["LocalModel"] = Scripted
    result[name], _ = run(Path(sys.argv[3]), name, mode, task, files, checks, time.monotonic()+60)
print(json.dumps(result))
"""


@pytest.fixture(scope="module")
def scripted_cases(snapshot, tmp_path_factory):
    root = tmp_path_factory.mktemp("scripted")
    p.extract_snapshot_files(root / "repo", p.decode_snapshot(snapshot))
    output = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            SCRIPTED_SMOKE,
            str(root / "repo/src"),
            str(w.HERE / "smoke.py"),
            str(root),
        ],
        capture_output=True,
        text=True,
        timeout=45,
        check=True,
    )
    return json.loads(output.stdout)


def test_committed_smoke_with_scripted_responses(scripted_cases):
    assert set(scripted_cases) == set(w.SMOKE_CHECKS)
    for name, case in scripted_cases.items():
        assert case["pass"] and w._all_true(case["checks"], w.SMOKE_CHECKS[name]), case


def test_tool_validation_rejects_prose_missing_ids_and_wrong_types():
    assert p._validated_calls(["mock_add(19,23)"]) is None
    assert p._integer_args({"a": True, "b": 23}, ("a", "b")) is None
    assert p._integer_args({"a": 19, "b": 23, "other": 1}, ("a", "b")) is None
    assert (
        p._validated_calls(
            [{"id": "", "function": {"name": "mock_add", "arguments": {}}}]
        )
        is None
    )


def test_incomplete_stream_rejected(monkeypatch):
    response = io.BytesIO(b'{"message":{"content":"READY"}}\n')
    response.status = 200
    client = SimpleNamespace(
        request=lambda *args: None, getresponse=lambda: response, close=response.close
    )
    monkeypatch.setattr(p, "HTTPConnection", lambda *a, **kw: client)
    with pytest.raises(p.ProbeFailure, match="before completion"):
        p.chat_call([], think="low", deadline=time.monotonic() + 60, stream=True)
    assert response.closed


def scripted_inference(monkeypatch, *, duplicate=False):
    """Exercise the actual scoring logic, including two turns and a client cancel."""
    stats = {
        "load_duration": 1_000_000,
        "total_duration": 2_000_000_000,
        "eval_count": 10,
        "eval_duration": 1_000_000_000,
        "prompt_eval_count": 20,
        "prompt_eval_duration": 500_000_000,
        "done_reason": "stop",
        "done": True,
    }

    def call(key, a, b):
        return {
            "id": key,
            "function": {"name": "mock_add", "arguments": {"a": a, "b": b}},
        }

    answers = iter(
        [
            {"content": "def add(a,b): return a+b"},
            {"content": "5"},
            {"content": "1. Build package\n2. Test it\n3. Deploy it"},
            {"content": '{"answer":42}'},
            {"tool_calls": [call("one", 19, 23)]},
            {"content": "42"},
            {"tool_calls": [call("first", 2, 3)]},
            {"tool_calls": [call("first" if duplicate else "second", 10, 20)]},
            {"thinking": "private fixture reasoning", "content": "42"},
            {"content": "RECOVERED"},
        ]
    )

    def api(route, body=None, **kwargs):
        if route == "version":
            return 200, {"version": p.RELEASE}
        if route == "ps":
            return 200, {
                "models": [
                    {
                        "name": p.MODEL_NAME,
                        "size": 13 * GIB,
                        "size_vram": 12 * GIB,
                        "context_length": 8192,
                    }
                ]
            }
        assert route == "chat" and body["model"] == p.MODEL_NAME
        if body["messages"] == "invalid":
            return 400, {}
        return 200, stats | {"message": next(answers)}

    def client(*args, **kwargs):
        stream = io.BytesIO(
            b'{"message":{"content":"READY"}}\n' + json.dumps(stats).encode() + b"\n"
        )
        stream.status = 200
        return SimpleNamespace(
            request=lambda *args: None, getresponse=lambda: stream, close=stream.close
        )

    monkeypatch.setattr(p, "api_request", api)
    monkeypatch.setattr(p, "HTTPConnection", client)
    monkeypatch.setattr(p, "closed", lambda: False)
    telemetry = {
        "samples": 20,
        "gpu_activity_verified": True,
        "max_ram_used_bytes": 4 * GIB,
        "gpus": [
            {"index": 0, "max_util_percent": 80, "memory_delta_bytes": 12 * GIB},
            {"index": 1, "max_util_percent": 0, "memory_delta_bytes": 0},
        ],
    }
    standalone = p.run_standalone(
        time.monotonic() + 120,
        SimpleNamespace(summary=lambda: telemetry),
        list(p.EFFORT_LEVELS),
        "medium",
    )
    assert "private fixture reasoning" not in json.dumps(standalone)
    return standalone, telemetry


def test_duplicate_tool_id_cannot_open_smoke_gate(monkeypatch):
    section, _ = scripted_inference(monkeypatch, duplicate=True)
    assert not section["tests"]["tool_multiple_low"]["ids_unique"]
    assert not section["all_passed"] and section["stage"] == "failed"


def test_live_validator_requires_independent_evidence(
    tmp_path, monkeypatch, scripted_cases, snapshot
):
    report = hardware() | {"mode": "live"}
    report["live_preflight"] = p.live_preflight(
        report, system_name="Linux", machine_name="x86_64"
    )
    report["ollama"] = {
        "version": p.RELEASE,
        "stage": "finished",
        "archive_sha256": p.ARCHIVE_SHA256,
        "missing_model_verified": True,
        "isolated_model_dir": True,
        "loopback_only": True,
        "listener_count": 1,
        "startup_timeout_seconds": 120,
        "request_timeout_seconds": 10,
        "ready_seconds": 15,
        "exit_code": 0,
        "cloud_disabled": True,
        "empty_catalog": True,
        "tool_request_http": 404,
        "cuda_devices": 2,
        "port_closed": True,
        "temporary_home_removed": True,
        "forced_kill": False,
    }
    monkeypatch.setattr(p, "SNAPSHOT_B64", snapshot)
    report["provisioning"] = {
        "stage": "ready",
        "snapshot": p.extract_snapshot(tmp_path / "snapshot"),
        "uv": {
            "version": p.UV_VERSION,
            "archive_sha256": p.UV_ARCHIVE_SHA256,
            "verified": True,
        },
        "python": {
            "version": p.PYTHON_VERSION,
            "archive_sha256": p.PYTHON_ARCHIVE_SHA256,
            "version_output": f"Python {p.PYTHON_VERSION}",
            "managed_path_verified": True,
        },
        "build_backend": {
            "requirement": p.BUILD_BACKEND_REQUIREMENT,
            "in_uv_lock": False,
            "network_required": True,
            "source": "pypi_during_uv_sync",
            "succeeded": True,
        },
        "environment": {
            "python": p.PYTHON_VERSION,
            "forgeai_version": p.EXPECTED_FORGEAI_VERSION,
            "dependencies": p.EXPECTED_DEPENDENCIES,
            "dependencies_compatible": True,
            "forgeai_import_inside_snapshot": True,
        },
        "pre_model_compatibility": {
            "pass": True,
            "settings_model": p.MODEL_NAME,
            "context": 8192,
            "catalog_count": 0,
            "missing_model": True,
            "exception": "ModelMissing",
        },
    }
    details = {
        "local_only": True,
        "family": "gpt-oss",
        "parameter_size": "20.9B",
        "quantization": "MXFP4",
    }
    caps = ["thinking", "tools", "completion"]
    report["model"] = {
        "stage": "verified",
        "success": True,
        "tmp_free_bytes": 40 * GIB,
        "storage_headroom_bytes": GIB,
        "model_blob_total_bytes": p.MODEL_BLOB_TOTAL_BYTES,
        "storage_required_bytes": p.MODEL_BLOB_TOTAL_BYTES + GIB,
        "pull_attempts": 1,
        "pull_seconds": 110,
        "local": {
            "manifest_semantic_match": True,
            "manifest_raw_sha256": p.MODEL_MANIFEST_SHA256,
            "manifest_file_bytes": 1051,
            "all_blobs_verified": True,
            "blob_count": 5,
            "blob_bytes": p.MODEL_BLOB_TOTAL_BYTES,
            "model_blob_verified": True,
            "template_verified": True,
            "license_verified": True,
            "params_verified": True,
            "config_verified": True,
            "config_content_match": True,
            "license_apache_2_0": True,
        },
        "tag": details
        | {
            "name": p.MODEL_NAME,
            "present": True,
            "digest_matches": True,
            "size_bytes": p.MODEL_BLOB_TOTAL_BYTES,
            "format": "gguf",
        },
        "show": details
        | {
            "capabilities": caps,
            "thinking_values": list(p.EFFORT_LEVELS),
            "thinking_default": "medium",
            "licenses_count": 1,
        },
        "ps_before_cold_empty": True,
        "quantization": "MXFP4",
        "format": "gguf",
        "license": "Apache-2.0",
    }
    report["standalone"], telemetry = scripted_inference(monkeypatch)
    report["telemetry"] = {"standalone": telemetry, "final": telemetry}
    report["forgeai"] = {
        "executed": True,
        "pass": True,
        "stage": "finished",
        "approval_policy": "exact_scoped_only",
        "model": p.MODEL_NAME,
        "python": p.PYTHON_VERSION,
        "exit_code": 0,
        "timed_out": False,
        "settings": {
            "context": 8192,
            "temperature": 0.1,
            "command_timeout": 30,
            "steps": 6,
            "retries": 1,
        },
        "capability_detection": {"pass": True, "capabilities": caps},
        "cases": scripted_cases,
    }
    folder = tmp_path / RUN
    folder.mkdir()
    p.write_result(report, folder)
    w.analyze(folder, {"mode": "live", "metadata": {"enable_internet": True}})
    for path in (
        "ollama.cloud_disabled",
        "provisioning.build_backend.succeeded",
        "model.local.license_verified",
        "standalone.tests.tool_single_medium.call_valid",
        "standalone.gpu_offload.size_vram_bytes",
        "forgeai.cases.build_repair.checks.tests_unchanged",
    ):
        altered = w.read_json(folder / "result.json")
        obj = altered
        *parts, key = path.split(".")
        for part in parts:
            obj = obj[part]
        obj[key] = False
        with pytest.raises(w.Stopped):
            w.analyze_live(altered, None)
