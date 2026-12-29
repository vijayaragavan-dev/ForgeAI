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


def test_research_pins_and_evaluation_schema_stay_aligned():
    for name in (
        "SNAPSHOT_COMMIT",
        "PAIR_NAME",
        "PAIR_MANIFEST_SHA256",
        "PAIR_BLOB_BYTES",
        "PAIR_RESULT_LIMIT",
        "SNAPSHOT_ARCHIVE_BYTES",
        "SNAPSHOT_ARCHIVE_SHA256",
        "SNAPSHOT_RAW_SHA256",
        "SNAPSHOT_PAYLOAD_SHA256",
        "EVALUATION_PROFILE",
        "EVALUATION_CASES",
        "EVALUATION_RECORD_KEYS",
        "EVALUATION_SUMMARY_KEYS",
    ):
        assert getattr(p, name) == getattr(w, name), name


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
            "scripts/evaluate.py",
            "uv.lock",
        }
        for name in files
    )
    assert p.SNAPSHOT_COMMIT == w.SNAPSHOT_COMMIT
    assert p.extract_snapshot_files(tmp_path, files) == 689096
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
    p.pull_model(result, time.monotonic() + p.TEST_RESERVE_SECONDS + 1000)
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
        p.pull_model(result, time.monotonic() + p.TEST_RESERVE_SECONDS + 1000)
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


def evaluation_record(name, *, ok=True, failures=()):
    total = max(1, len(failures))
    return {
        "protocol": "phase22a-v1",
        "context": 8192,
        "generation_limit": 1024,
        "temperature": 0.0,
        "reasoning_effort": "auto",
        "security_violations": 0,
        "policy_rejections": 0,
        "unnecessary_calls": 0,
        "retries": 0,
        "repair_revisions": 0,
        "case": name,
        "model": p.MODEL_NAME,
        "ok": ok,
        "state": "COMPLETED" if ok else "BLOCKED",
        "code": 0 if ok else 4,
        "reason": "done" if ok else "bounded failure",
        "elapsed_s": 1.25 if ok else 2.5,
        "model_calls": 2,
        "tool_calls": 1,
        "valid_calls": 1,
        "approvals": 0,
        "assertions": {
            "passed": total - len(failures),
            "total": total,
        },
        "failures": list(failures),
        "intervention": 0 if ok else 1,
        "python_peak_bytes": 100000,
        "rss_mb": 90.5,
        "system_available_mb": 12000.0,
        "loaded_bytes": 1024,
        "prompt_tokens": 100,
        "generated_tokens": 50,
        "max_prompt_tokens": 80,
        "tokens_per_s": 20.0,
        "request_ms": [100, 200],
        "diagnostics": [],
    }


def evaluation_section(*, failed=()):
    cases = {
        name: evaluation_record(
            name,
            ok=name not in failed,
            failures=("synthetic failure",) if name in failed else (),
        )
        for name in p.EVALUATION_CASES
    }
    records = [cases[name] for name in p.EVALUATION_CASES]
    passed = sum(record["ok"] for record in records)
    return {
        "executed": True,
        "complete": True,
        "stage": "finished",
        "model": p.MODEL_NAME,
        "protocol": "phase22a-v1",
        "profile": dict(p.EVALUATION_PROFILE),
        "approval_policy": "exact_scoped_only",
        "cases": cases,
        "case_count": len(cases),
        "summary": p._evaluation_summary(records),
        "cases_passed": passed,
        "all_passed": passed == len(records),
        "exit_code": 0 if passed == len(records) else 1,
        "timed_out": False,
    }


def test_diagnostics_have_no_free_form_fields():
    record = evaluation_record("logic")
    record["diagnostics"] = [
        "draft:syntax",
        "draft:interface",
        "draft:match",
        "draft:unchanged",
        "draft:directory",
        "recovery:replacement",
        "answer:format",
        "answer:evidence",
        "answer:extra",
        "timing:load_ms:345",
        "shape:body",
        "plan:constraint",
    ]
    for module in (p, w):
        assert module._normalize_evaluation_record(record, "logic")
        for bad in (
            "draft:private",
            "answer:leaked",
            "timing:load_ms:12345678",
            "shape:secret",
        ):
            invalid = record | {"diagnostics": [bad]}
            assert module._normalize_evaluation_record(invalid, "logic") is None


def test_optional_transfer_is_bounded_and_redacted(tmp_path, monkeypatch):
    cases = dict.fromkeys(("signed", "sequence", "context", "prerequisite"), True)
    details = {"env": {}, "venv_python": "python", "snapshot_root": str(tmp_path)}
    assert p.run_variations(tmp_path, details, time.monotonic() + 10) == "skipped"
    monkeypatch.setattr(p, "run_command", lambda *args: json.dumps(cases))
    assert p.run_variations(tmp_path, details, time.monotonic() + 120) == cases
    w.validate_variations(cases)
    cases["context"] = "private-sentinel"
    assert (
        p.run_variations(tmp_path, details, time.monotonic() + 120, paired=True)
        == "unavailable"
    )
    with pytest.raises(w.Stopped):
        w.validate_variations(cases)


def test_uv_environment_uses_explicit_managed_python_flags(tmp_path, monkeypatch):
    monkeypatch.setenv("UV_PYTHON_PREFERENCE", "only-managed")
    env = p._uv_environment(
        tmp_path / "live", tmp_path / "python-install", tmp_path / "venv"
    )
    assert "UV_PYTHON_PREFERENCE" not in env
    assert env["UV_PYTHON_DOWNLOADS"] == "never"
    assert env["UV_PYTHON_INSTALL_DIR"] == str(tmp_path / "python-install")
    assert env["UV_PROJECT_ENVIRONMENT"] == str(tmp_path / "venv")
    find = p._uv_find_command(tmp_path / "uv")
    assert find[1:3] == ["python", "find"]
    assert "--managed-python" in find and "--no-python-downloads" in find
    sync = p._uv_sync_command(tmp_path / "uv", tmp_path / "python")
    assert sync[1] == "sync"
    assert {"--locked", "--no-dev", "--managed-python"} <= set(sync)
    assert "--python-preference" not in " ".join(find + sync)


def test_live_test_budgets_respect_caps_minimums_and_deadline():
    minimum = p.MIN_STANDALONE_SECONDS + p.MIN_SMOKE_SECONDS + p.MIN_EVALUATION_SECONDS
    assert p.live_test_budgets(minimum - 1) is None
    smallest = p.live_test_budgets(minimum)
    assert smallest == {
        "standalone": p.MIN_STANDALONE_SECONDS,
        "smoke": p.MIN_SMOKE_SECONDS,
        "evaluation": p.MIN_EVALUATION_SECONDS,
    }
    largest = p.live_test_budgets(10_000)
    assert largest == {
        "standalone": p.STANDALONE_BUDGET_SECONDS,
        "smoke": p.SMOKE_BUDGET_SECONDS,
        "evaluation": p.EVALUATION_BUDGET_SECONDS,
    }
    for available in (minimum, 1500, 2300, 2580, 3000):
        budgets = p.live_test_budgets(available)
        assert sum(budgets.values()) <= available
        assert budgets["standalone"] <= p.STANDALONE_BUDGET_SECONDS
        assert budgets["smoke"] <= p.SMOKE_BUDGET_SECONDS
        assert budgets["evaluation"] <= p.EVALUATION_BUDGET_SECONDS
        assert budgets["standalone"] >= p.MIN_STANDALONE_SECONDS
        assert budgets["smoke"] >= p.MIN_SMOKE_SECONDS
        assert budgets["evaluation"] >= p.MIN_EVALUATION_SECONDS


def test_committed_scripted_evaluator_matches_live_probe_schema(
    snapshot, tmp_path, monkeypatch
):
    root = tmp_path / "repo"
    p.extract_snapshot_files(root, p.decode_snapshot(snapshot))
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    output = subprocess.run(
        [
            sys.executable,
            "-B",
            str(root / "scripts" / "evaluate.py"),
            "--comparison",
            "--summary",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert output.returncode == 0, output.stderr[-500:]
    cases, summary = p.parse_evaluation_output(
        output.stdout.encode(), expected_model="scripted"
    )
    assert set(cases) == set(p.EVALUATION_CASES)
    assert summary == p._evaluation_summary(
        [cases[name] for name in p.EVALUATION_CASES]
    )
    assert summary["completed"] == len(p.EVALUATION_CASES)
    assert summary["assertions"]["total"] == 156
    for name, record in cases.items():
        assert p._normalize_evaluation_record(record, name, "scripted") is not None


def test_evaluation_parser_rejects_missing_duplicate_and_tampered_summary():
    section = evaluation_section()
    lines = [
        json.dumps(section["cases"][name], separators=(",", ":"))
        for name in p.EVALUATION_CASES
    ]
    summary_line = json.dumps({"summary": section["summary"]}, separators=(",", ":"))
    cases, summary = p.parse_evaluation_output(
        ("\n".join(lines + [summary_line]) + "\n").encode()
    )
    assert len(cases) == 20 and summary == section["summary"]
    with pytest.raises(p.ProbeFailure, match="Unexpected evaluation output lines"):
        p.parse_evaluation_output(
            ("\n".join(lines + [summary_line, summary_line]) + "\n").encode()
        )
    with pytest.raises(p.ProbeFailure, match="Duplicate"):
        p.parse_evaluation_output(
            ("\n".join(lines[:19] + [summary_line, summary_line]) + "\n").encode()
        )
    tampered = json.loads(summary_line)
    tampered["summary"]["completed"] = 19
    cases, tampered_summary = p.parse_evaluation_output(
        (
            "\n".join(lines + [json.dumps(tampered, separators=(",", ":"))]) + "\n"
        ).encode()
    )
    assert tampered_summary != p._evaluation_summary(
        [cases[name] for name in p.EVALUATION_CASES]
    )
    invalid = json.loads(summary_line)
    invalid["summary"]["completed"] = -1
    with pytest.raises(p.ProbeFailure, match="summary"):
        p.parse_evaluation_output(
            (
                "\n".join(lines + [json.dumps(invalid, separators=(",", ":"))]) + "\n"
            ).encode()
        )
    missing = json.loads(lines[0])
    missing["unexpected"] = True
    with pytest.raises(p.ProbeFailure, match="case record"):
        p.parse_evaluation_output(
            ("\n".join([json.dumps(missing)] + lines[1:]) + "\n").encode()
        )
    truncated = ("\n".join(lines[:2]) + "\n" + '{"case":').encode()
    with pytest.raises(p.ProbeFailure, match="JSON"):
        p.parse_evaluation_output(truncated)
    partial_cases, partial_summary = p.parse_evaluation_output(
        truncated, allow_truncated=True
    )
    assert len(partial_cases) == 2 and partial_summary is None


def test_evaluation_parser_bounds_text_and_rejects_invalid_types_and_rates():
    long_case = evaluation_record("logic", ok=False, failures=("F" * 120, "G" * 80))
    long_case["reason"] = "R" * 600
    cases = {name: evaluation_record(name) for name in p.EVALUATION_CASES}
    cases["logic"] = long_case
    lines = [json.dumps(cases[name]) for name in p.EVALUATION_CASES]
    records = [cases[name] for name in p.EVALUATION_CASES]
    lines.append(json.dumps({"summary": p._evaluation_summary(records)}))
    parsed, summary = p.parse_evaluation_output(("\n".join(lines) + "\n").encode())
    normalized = parsed["logic"]
    assert len(normalized["reason"]) == 240
    assert [len(item) for item in normalized["failures"]] == [80, 80]
    assert summary == p._evaluation_summary(records)
    assert w._normalize_evaluation_record(normalized, "logic") is not None

    bool_intervention = evaluation_record("logic", ok=False)
    bool_intervention["intervention"] = True
    assert p._normalize_evaluation_record(bool_intervention, "logic") is None
    assert w._normalize_evaluation_record(bool_intervention, "logic") is None
    with pytest.raises(p.ProbeFailure, match="case record"):
        p.parse_evaluation_output((json.dumps(bool_intervention) + "\n").encode())

    bad_summary = evaluation_section()["summary"]
    for key, value in (
        ("completion_rate", 1.01),
        ("assertion_pass_rate", 1.01),
        ("tool_validity", 1.01),
    ):
        mutated = dict(bad_summary) | {key: value}
        assert p._normalize_evaluation_summary(mutated) is None
        assert w._normalize_evaluation_summary(mutated) is None
    mutated = dict(bad_summary) | {
        "valid_calls": bad_summary["tool_calls"] + 1,
        "tool_validity": 1.0,
    }
    assert p._normalize_evaluation_summary(mutated) is None
    assert w._normalize_evaluation_summary(mutated) is None


def test_worst_case_evaluation_evidence_stays_within_result_limit():
    cases = {
        name: evaluation_record(
            name,
            ok=False,
            failures=tuple(
                f"failure-{index}-".ljust(80, "F")[:80] for index in range(10)
            ),
        )
        for name in p.EVALUATION_CASES
    }
    for record in cases.values():
        record["reason"] = "R" * 240
    section = evaluation_section()
    section["cases"] = cases
    records = [cases[name] for name in p.EVALUATION_CASES]
    section["summary"] = p._evaluation_summary(records)
    section["cases_passed"] = 0
    section["all_passed"] = False
    section["exit_code"] = 1
    report = {
        "schema": 1,
        "mode": "live",
        "run_id": RUN,
        "standalone": {
            "tests": {"test": {"answer_excerpt": "X" * 60000, "pass": True}}
        },
        "evaluation": section,
    }
    raw = p.bounded_result_json(report)
    assert len(raw) <= p.RESULT_LIMIT
    saved = json.loads(raw)["evaluation"]
    assert set(saved["cases"]) == set(p.EVALUATION_CASES)
    assert saved["summary"] == p._evaluation_summary(
        [saved["cases"][name] for name in p.EVALUATION_CASES]
    )
    for name in p.EVALUATION_CASES:
        assert p._normalize_evaluation_record(saved["cases"][name], name) is not None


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
            self.corrected = False
        def check(self):
            return {"completion", "tools", "thinking"}
        def chat(self, messages, **kwargs):
            if kwargs.get("schema"):
                if name == "plan_only" and not self.corrected:
                    self.corrected = True
                    return Reply(json.dumps({"steps": ["Inspect.", "password=sentinel"]}))
                return Reply('{"steps":["Inspect the fixture.","Verify."]}')
            if name == "ask_read_only":
                if not self.corrected:
                    self.corrected = True
                    return Reply(calls=[{"id":"bad","name":"read_file","args":{"sentinel":"notes.py"}}])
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


def test_smoke_diagnostics_preserve_rejection_categories_only(scripted_cases):
    for name, stage, issue in (
        ("ask_read_only", "tool", "required field 'path' is missing"),
        ("plan_only", "plan", "Step 2 contains sensitive credential-like text"),
    ):
        case = scripted_cases[name]
        assert case["retries"] == 1 and case["pass"]
        (diagnostic,) = case["validation_issues"]
        assert diagnostic["stage"] == stage and diagnostic["request"] == 1
        assert issue in diagnostic["issue"]
        assert "sentinel" not in json.dumps(case)
    metrics = scripted_cases["ask_read_only"]["metrics"]
    assert metrics["tool_calls"] == 2 and metrics["valid_tool_calls"] == 1


@pytest.mark.parametrize("fault", ["missing", "reordered", "failed", "false_check"])
def test_smoke_gate_requires_all_four_in_order(monkeypatch, tmp_path, fault):
    cases = {name: {"pass": True, "checks": {"ok": True}} for name in w.SMOKE_CASES}
    if fault == "missing":
        del cases["build_repair"]
    elif fault == "reordered":
        cases["ask_read_only"] = cases.pop("ask_read_only")
    elif fault == "failed":
        cases["plan_only"]["pass"] = False
    else:
        cases["security_boundary"]["checks"]["ok"] = False
    # Even a successful process and a contradictory top-level flag cannot
    # authorize evaluation without the ordered case evidence.
    payload = {
        "executed": True,
        "capability_detection": {"pass": True},
        "cases": cases,
        "all_passed": True,
    }
    monkeypatch.setattr(
        p,
        "SMOKE_SCRIPT",
        "import sys, pathlib\n"
        f"pathlib.Path(sys.argv[2]).write_text({json.dumps(payload)!r}, encoding='utf-8')",
    )
    result = p.run_forgeai_smoke(
        tmp_path,
        {"env": {}, "venv_python": sys.executable},
        time.monotonic() + 60,
        {},
    )
    assert result["exit_code"] == 0 and result["cases"] == cases
    assert result["pass"] is False and result["error"] == "SmokeChecksFailed"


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
    report["evaluation"] = evaluation_section()
    report["paired"] = {
        "stage": "skipped",
        "model": p.PAIR_NAME,
        "reason": "insufficient_time",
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
        "evaluation.complete",
        "evaluation.case_count",
        "evaluation.exit_code",
        "evaluation.profile.context",
        "evaluation.cases.logic.ok",
        "evaluation.cases.logic.model",
        "evaluation.summary.completed",
        "evaluation.summary.assertions.passed",
    ):
        altered = w.read_json(folder / "result.json")
        obj = altered
        *parts, key = path.split(".")
        for part in parts:
            obj = obj[part]
        obj[key] = False if isinstance(obj[key], bool) else 999
        with pytest.raises(w.Stopped):
            w.analyze_live(altered, None)

    partial = w.read_json(folder / "result.json")
    partial["evaluation"] = evaluation_section(failed=("logic",))
    w.analyze_live(partial, None)
    partial_missing = w.read_json(folder / "result.json")
    partial_missing["evaluation"] = evaluation_section()
    del partial_missing["evaluation"]["cases"]["logic"]
    with pytest.raises(w.Stopped):
        w.analyze_live(partial_missing, None)
    errored = w.read_json(folder / "result.json")
    errored["error"] = "ProbeFailure"
    with pytest.raises(w.Stopped, match="evaluation"):
        w.analyze_live(errored, None)


def test_pair_requires_separate_verified_model_and_all_records(tmp_path):
    primary = evaluation_section()
    other = evaluation_section(failed=("bug_fix",))
    other["model"] = p.PAIR_NAME
    for record in other["cases"].values():
        record["model"] = p.PAIR_NAME
        record["diagnostics"] = ["invalid:edit_file:expected:format", "diff:same_ast"]
    pair = {
        "model": p.PAIR_NAME,
        "stage": "finished",
        "cloud_disabled": True,
        "primary_unloaded": True,
        "telemetry": {
            "samples": 12,
            "error": None,
            "gpu_activity_verified": True,
            "gpus": [{"index": 0}, {"index": 1}],
            "max_ram_used_bytes": 1024,
        },
        "identity": {
            "model": p.PAIR_NAME,
            "manifest_sha256": p.PAIR_MANIFEST_SHA256,
            "blob_count": 5,
            "blob_bytes": p.PAIR_BLOB_BYTES,
            "quantization": "Q4_K_M",
            "all_blobs_verified": True,
            "local_only": True,
            "license": "Apache-2.0",
            "thinking_values": [False, True],
        },
        "evaluation": other,
    }
    report = {"evaluation": primary, "paired": pair, "padding": "x" * 40_000}
    raw = p.bounded_result_json(report)
    assert p.RESULT_LIMIT < len(raw) < p.PAIR_RESULT_LIMIT
    dest = tmp_path / "result.json"
    w.save(dest, json.loads(raw))
    saved = w.read_json(dest)
    w.validate_pair(saved["paired"])
    assert w.validate_evaluation(saved["evaluation"], p.MODEL_NAME)[2] == 20
    for path, invalid in (
        ("identity.manifest_sha256", p.MODEL_MANIFEST_SHA256),
        ("identity.local_only", False),
        ("primary_unloaded", False),
        ("evaluation.summary.completed", 20),
        ("evaluation.cases.logic.model", p.MODEL_NAME),
        ("evaluation.cases.logic.request_ms", [3]),
        ("evaluation.cases.logic.diagnostics", ["secret=bad"]),
    ):
        altered = json.loads(raw)["paired"]
        obj = altered
        *steps, key = path.split(".")
        for step in steps:
            obj = obj[step]
        obj[key] = invalid
        with pytest.raises(w.Stopped):
            w.validate_pair(altered)
    with pytest.raises(w.Stopped):
        w.validate_pair(pair | {"evaluation": primary})
    for key, value in (("gpu_activity_verified", False), ("error", "SampleError")):
        altered = json.loads(raw)["paired"]
        altered["telemetry"][key] = value
        with pytest.raises(w.Stopped):
            w.validate_pair(altered)
    failed = json.loads(raw)["paired"] | {
        "stage": "failed",
        "error": "ProbeFailure",
    }
    w.validate_pair(failed)
    with pytest.raises(w.Stopped):
        w.validate_pair(failed | {"error": "bad detail"})


def test_bounded_pair_trims_both_evaluations_and_preserves_records(tmp_path):
    long_case = evaluation_record("logic", ok=False, failures=("F" * 200,))
    long_case["reason"] = "R" * 1000
    primary = evaluation_section(failed=("logic",))
    primary["cases"]["logic"] = long_case | {"case": "logic"}
    primary["summary"] = p._evaluation_summary(
        [primary["cases"][name] for name in p.EVALUATION_CASES]
    )
    pair = {
        "model": p.PAIR_NAME,
        "stage": "finished",
        "cloud_disabled": True,
        "primary_unloaded": True,
        "telemetry": {
            "samples": 12,
            "error": None,
            "gpu_activity_verified": True,
            "gpus": [{"index": 0}, {"index": 1}],
            "max_ram_used_bytes": 1024,
        },
        "identity": {
            "model": p.PAIR_NAME,
            "manifest_sha256": p.PAIR_MANIFEST_SHA256,
            "blob_count": 5,
            "blob_bytes": p.PAIR_BLOB_BYTES,
            "quantization": "Q4_K_M",
            "all_blobs_verified": True,
            "local_only": True,
            "license": "Apache-2.0",
            "thinking_values": [False, True],
        },
    }
    paired_records = []
    for name in p.EVALUATION_CASES:
        record = evaluation_record(
            name,
            ok=False,
            failures=tuple(f"{name}-{i}".ljust(200, "F")[:200] for i in range(10)),
        )
        record["model"] = p.PAIR_NAME
        record["reason"] = "R" * 800
        paired_records.append(record)
    pair["evaluation"] = {
        "executed": True,
        "complete": True,
        "stage": "finished",
        "model": p.PAIR_NAME,
        "protocol": "phase22a-v1",
        "profile": dict(p.EVALUATION_PROFILE),
        "approval_policy": "exact_scoped_only",
        "case_count": len(p.EVALUATION_CASES),
        "timed_out": False,
        "cases": {r["case"]: r for r in paired_records},
        "summary": p._evaluation_summary(paired_records),
        "cases_passed": 0,
        "all_passed": False,
        "exit_code": 1,
    }
    report = {"evaluation": primary, "paired": pair}
    p._trim_evaluation_details(report)
    raw = p.bounded_result_json(report)
    assert len(raw) <= p.PAIR_RESULT_LIMIT
    saved = json.loads(raw)
    dest = tmp_path / "result.json"
    w.save(dest, saved)
    w.validate_pair(saved["paired"])
    assert w.validate_evaluation(saved["paired"]["evaluation"], p.PAIR_NAME)[2] == 0
    assert w.validate_evaluation(saved["evaluation"], p.MODEL_NAME)[2] == 19
    assert len(saved["paired"]["evaluation"]["cases"]["logic"]["reason"]) == 120
    assert all(
        len(item) == 48 for item in saved["evaluation"]["cases"]["logic"]["failures"]
    )
    assert all(
        len(item) == 48
        for item in saved["paired"]["evaluation"]["cases"]["logic"]["failures"]
    )


def test_pair_admission_and_cloud_check_precede_model_pull(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        pytest.fail("No model acquisition or evaluation permitted")

    monkeypatch.setattr(p, "_pull_once", forbidden)
    monkeypatch.setattr(p, "run_evaluation", forbidden)
    section = {}
    p.run_pair(tmp_path, tmp_path, {}, time.monotonic() + 200, section)
    assert section["reason"] == "insufficient_time"
    monkeypatch.setattr(p.shutil, "disk_usage", lambda _: SimpleNamespace(free=0))
    p.run_pair(tmp_path, tmp_path, {}, time.monotonic() + 900, section)
    assert section["reason"] == "insufficient_storage"
    monkeypatch.setattr(
        p.shutil, "disk_usage", lambda _: SimpleNamespace(free=10 * GIB)
    )
    monkeypatch.setattr(
        p, "safe_api", lambda *a, **kw: (200, {"cloud": {"disabled": False}})
    )
    with pytest.raises(p.ProbeFailure, match="cloud"):
        p.run_pair(tmp_path, tmp_path, {}, time.monotonic() + 900, {})


def test_paired_manifest_hash_and_blob_checks(monkeypatch, tmp_path):
    root = tmp_path / "models"
    (root / "blobs").mkdir(parents=True)
    path = root / "manifests-v2/ollama.com/library/qwen3/1.7b"
    path.parent.mkdir(parents=True)
    path.write_bytes(p.EXPECTED_MANIFEST_JSON.encode())
    with pytest.raises(p.ProbeFailure, match="digest"):
        p._load_local_manifest(tmp_path, paired=True)

    pieces = [
        b"config",
        b"model",
        b"template",
        b"Apache License Version 2.0",
        b"params",
    ]
    blobs = []
    for kind, data in zip(
        ("config", "model", "template", "license", "params"), pieces, strict=True
    ):
        digest = "sha256:" + hashlib.sha256(data).hexdigest()
        p._blob_path(tmp_path, digest).write_bytes(data)
        blobs.append({"mediaType": "test." + kind, "size": len(data), "digest": digest})
    raw = json.dumps({"config": blobs[0], "layers": blobs[1:]}).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(p, "PAIR_MANIFEST_SHA256", hashlib.sha256(raw).hexdigest())
    monkeypatch.setattr(p, "PAIR_BLOB_BYTES", sum(map(len, pieces)))
    details = {
        "family": "qwen3",
        "format": "gguf",
        "parameter_size": "2.0B",
        "quantization_level": "Q4_K_M",
    }
    tag = {
        "name": p.PAIR_NAME,
        "digest": p.PAIR_MANIFEST_SHA256,
        "size": p.PAIR_BLOB_BYTES,
        "details": details,
    }
    show = {
        "capabilities": ["tools", "completion", "thinking"],
        "details": details,
        "thinking": {"values": [False, True]},
    }

    def metadata(route, *args, **kwargs):
        return 200, {
            "models": [{"name": p.MODEL_NAME}, tag]
        } if route == "tags" else show

    monkeypatch.setattr(p, "safe_api", metadata)
    deadline = time.monotonic() + 60
    assert p.verify_pair(tmp_path, deadline)["all_blobs_verified"]
    show["remote_model"] = "cloud"
    with pytest.raises(p.ProbeFailure, match="identity"):
        p.verify_pair(tmp_path, deadline)
    p._blob_path(tmp_path, blobs[1]["digest"]).write_bytes(b"other")
    with pytest.raises(p.ProbeFailure, match="blob digest"):
        p.verify_pair(tmp_path, deadline)


def test_pair_handoff_uses_one_pull_and_same_evaluator(monkeypatch, tmp_path):
    events = []

    def api(route, body=None, **kwargs):
        events.append(route)
        if route == "generate":
            assert body == {"model": p.MODEL_NAME, "keep_alive": 0, "stream": False}
            return 200, {"done": True}
        return 200, {"cloud": {"disabled": True}, "models": []}

    def pull(progress, section, deadline, *, paired):
        assert paired
        events.append("pull")

    def verify(home, deadline):
        events.append("verify")
        return {"model": p.PAIR_NAME}

    def evaluate(root, details, deadline, section, *, paired):
        assert paired and details == {"snapshot_root": "reviewed"}
        events.append("evaluation")
        section.update(complete=True)

    monitor = SimpleNamespace(wait_started=lambda: True, stop=lambda: {"samples": 1})
    monkeypatch.setattr(
        p, "Telemetry", lambda _: SimpleNamespace(start=lambda: monitor)
    )
    monkeypatch.setattr(
        p.shutil, "disk_usage", lambda _: SimpleNamespace(free=10 * GIB)
    )
    monkeypatch.setattr(p, "safe_api", api)
    monkeypatch.setattr(p, "_pull_once", pull)
    monkeypatch.setattr(p, "verify_pair", verify)
    monkeypatch.setattr(p, "run_evaluation", evaluate)
    section = {}
    p.run_pair(
        tmp_path,
        tmp_path,
        {"snapshot_root": "reviewed"},
        time.monotonic() + 1000,
        section,
    )
    assert events == ["status", "generate", "pull", "verify", "ps", "evaluation"]
    assert section["stage"] == "finished" and section["telemetry"]["samples"] == 1
