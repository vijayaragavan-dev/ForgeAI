import errno
import hashlib
import json
import os
import socket
import ssl
import subprocess
import sys
import time as real_time
from http.client import HTTPException
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar
from urllib.error import URLError

import pytest

from forgeai import config, runtime
from forgeai.config import Blocked


class TimeShim:
    def __init__(self, monotonic=None):
        self._monotonic = monotonic
        self.slept = []

    def monotonic(self):
        if self._monotonic is None:
            return real_time.monotonic()
        return next(self._monotonic)

    def sleep(self, seconds):
        self.slept.append(seconds)


def test_ollama_candidates_and_find_ollama(monkeypatch, tmp_path):
    candidates = runtime.ollama_candidates()
    assert candidates[0] == "ollama"
    assert len(candidates) >= 2

    executable = tmp_path / ("ollama.exe" if os.name == "nt" else "ollama")
    executable.write_bytes(b"fake")
    executable.chmod(0o700)
    monkeypatch.setattr(runtime, "ollama_candidates", lambda: [str(executable)])
    assert runtime.find_ollama() == executable

    monkeypatch.setattr(
        runtime, "ollama_candidates", lambda: [str(tmp_path / "missing")]
    )
    assert runtime.find_ollama() is None

    monkeypatch.setattr(runtime, "ollama_candidates", lambda: ["ollama"])
    monkeypatch.setenv("PATH", str(tmp_path))
    assert runtime.find_ollama() == executable

    monkeypatch.chdir(tmp_path)
    assert runtime.find_ollama() is None
    monkeypatch.setenv("PATH", ".")
    assert runtime.find_ollama() is None

    monkeypatch.setattr(runtime, "ollama_candidates", lambda: [str(executable)])
    monkeypatch.setattr(runtime.os, "access", lambda path, mode: False)
    assert runtime.find_ollama() is None


def test_non_listening_loopback_is_unreachable(monkeypatch):
    # A real local refusal, including Windows' delayed connect rejection.
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        monkeypatch.setattr(runtime, "PORT", reserved.getsockname()[1])
    # Probe a closed port, not a still-bound socket (which can stall on macOS).
    assert runtime.probe_server().kind == "unreachable"


def test_probe_server_classifies_endpoint_states():
    def run(responses, record=None):
        calls = []

        def fake(method, route, body=None, timeout=2.0):
            calls.append(route)
            value = responses.pop(0)
            if isinstance(value, BaseException):
                raise value
            return value

        original = runtime._json_request
        runtime._json_request = fake
        try:
            return runtime.probe_server(), calls
        finally:
            runtime._json_request = original

    status, calls = run([("refused", None)])
    assert status.kind == "unreachable" and calls == ["version"]

    status, _ = run([("timeout", None)])
    assert status.kind == "timeout"

    status, _ = run([("conflict", None)])
    assert status.kind == "conflict"

    status, _ = run([("ok", {"version": 3})])
    assert status.kind == "conflict"

    status, calls = run([("ok", {"version": "1.2.3"}), ("conflict", None)])
    assert status.kind == "conflict" and status.version == "1.2.3"
    assert calls == ["version", "status"]

    status, _ = run(
        [("ok", {"version": "1.2.3"}), ("ok", {"cloud": {"disabled": False}})]
    )
    assert status.kind == "cloud_enabled" and not status.cloud_disabled

    status, _ = run(
        [
            ("ok", {"version": "1.2.3"}),
            ("ok", {"cloud": {"disabled": True}}),
        ]
    )
    assert status.ready and status.cloud_disabled and not status.managed

    config.write_private_json(
        runtime._state_file(),
        {
            "schema_version": 1,
            "owned": True,
            "pid": 123,
            "executable": "x",
            "version": "1.2.3",
        },
    )
    status, _ = run(
        [
            ("ok", {"version": "1.2.3"}),
            ("ok", {"cloud": {"disabled": True}}),
        ]
    )
    assert status.ready and status.managed
    status, _ = run(
        [
            ("ok", {"version": "1.2.3"}),
            ("ok", {"cloud": {"disabled": False}}),
        ]
    )
    assert status.kind == "cloud_enabled" and status.managed


def test_managed_record_validation():
    assert runtime._managed_record() is None
    valid = {
        "owned": True,
        "pid": 10,
        "executable": "ollama",
        "version": "1",
        "extra": "ignored",
    }
    for payload in (
        [],
        {"owned": False, "pid": 1, "executable": "x"},
        {"owned": True, "pid": 0, "executable": "x"},
        {"owned": True, "pid": "1", "executable": "x"},
        {"owned": True, "pid": 1, "executable": ""},
        {"owned": True, "pid": 1},
    ):
        config.write_private_json(runtime._state_file(), payload)
        assert runtime._managed_record() is None
    config.write_private_json(runtime._state_file(), valid)
    assert runtime._managed_record()["pid"] == 10
    runtime._state_file().write_text("{broken", encoding="utf-8")
    assert runtime._managed_record() is None


class FakeHTTPResponse:
    def __init__(self, status, body):
        self.status = status
        self.body = body

    def read(self, limit=None):
        return self.body


class FakeHTTPConnection:
    behavior = None
    instances: ClassVar[list] = []

    def __init__(self, host, port, timeout=None):
        self.host, self.port, self.timeout = host, port, timeout
        self.sent = None
        self.closed = False
        FakeHTTPConnection.instances.append(self)

    def request(self, method, route, body=None, headers=None):
        self.sent = (method, route, body, headers)

    def getresponse(self):
        return FakeHTTPConnection.behavior(self.sent)

    def close(self):
        self.closed = True


def test_json_request_maps_responses_and_errors(monkeypatch):
    FakeHTTPConnection.instances = []
    monkeypatch.setattr(runtime, "HTTPConnection", FakeHTTPConnection)

    FakeHTTPConnection.behavior = lambda sent: FakeHTTPResponse(
        200, json.dumps({"version": "1"}).encode()
    )
    assert runtime._json_request("POST", "show", {"x": 1}) == ("ok", {"version": "1"})
    conn = FakeHTTPConnection.instances[-1]
    assert conn.host == "127.0.0.1" and conn.port == 11434 and conn.closed
    assert conn.sent[0] == "POST" and conn.sent[1] == "/api/show"
    assert json.loads(conn.sent[2]) == {"x": 1}

    FakeHTTPConnection.behavior = lambda sent: FakeHTTPResponse(200, b"[]")
    assert runtime._json_request("GET", "tags") == ("conflict", None)

    FakeHTTPConnection.behavior = lambda sent: FakeHTTPResponse(500, b"{}")
    assert runtime._json_request("GET", "tags") == ("conflict", None)

    error = OSError("refused")
    error.winerror = 10061
    cases = [
        (TimeoutError(), "timeout"),
        (ConnectionRefusedError(), "refused"),
        (OSError(errno.ECONNREFUSED, "refused"), "refused"),
        (error, "refused"),
        (ssl.SSLError("tls"), "conflict"),
        (OSError(errno.EHOSTUNREACH, "unreachable"), "timeout"),
        (HTTPException("bad"), "conflict"),
        (ValueError("bad json"), "conflict"),
    ]
    for failure, expected in cases:

        def behavior(sent, failure=failure):
            raise failure

        FakeHTTPConnection.behavior = behavior
        assert runtime._json_request("GET", "version") == (expected, None)


def test_logs_rotation_and_tail(monkeypatch, tmp_path):
    folder = runtime._prepare_log_dir()
    assert folder == Path(config.LOGS) and folder.is_dir()

    monkeypatch.setattr(runtime, "LOG_LIMIT", 5)
    log = folder / "ollama-managed.log"
    log.write_bytes(b"old-content")
    path, stream = runtime._open_runtime_log(folder)
    stream.write(b"first")
    stream.close()
    assert path == log and log.read_bytes() == b"first"
    backup = folder / "ollama-managed.log.1"
    assert backup.read_bytes() == b"old-content"

    log.write_bytes(b"second-content")
    path, stream = runtime._open_runtime_log(folder)
    stream.write(b"new")
    stream.close()
    assert backup.read_bytes() == b"old-content"
    assert log.read_bytes() == b"new"

    assert runtime._log_tail(log) == "new"
    log.write_bytes("abcdef\u00e9".encode("utf-8"))
    assert runtime._log_tail(log, limit=4) == "ef\u00e9"
    assert runtime._log_tail(log, limit=1) == "\ufffd"
    assert runtime._log_tail(folder / "missing.log") == ""

    with monkeypatch.context() as patch:
        patch.setattr(runtime, "linked", lambda path: path == folder)
        with pytest.raises(runtime.RuntimeStartFailed, match="Unsafe local log"):
            runtime._prepare_log_dir()

    (folder / "blocked").write_text("file", encoding="utf-8")
    with monkeypatch.context() as patch:
        patch.setattr(config, "LOGS", folder / "blocked")
        with pytest.raises(runtime.RuntimeStartFailed, match="Unsafe local log"):
            runtime._prepare_log_dir()

    log.unlink()
    log.mkdir()
    with pytest.raises(runtime.RuntimeStartFailed, match="Unsafe managed Ollama log"):
        runtime._open_runtime_log(folder)


def test_startup_lock_is_exclusive_and_rejects_unsafe_paths(monkeypatch, tmp_path):
    with runtime._startup_lock(wait=0):
        lock = runtime._lock_file()
        assert lock.is_file()
        with (
            pytest.raises(runtime.RuntimeConflict, match="Another ForgeAI startup"),
            runtime._startup_lock(wait=0),
        ):
            pass

    with monkeypatch.context() as patch:
        lock = runtime._lock_file()
        lock.unlink()
        lock.mkdir()
        with (
            pytest.raises(runtime.RuntimeConflict, match="Unsafe local runtime lock"),
            runtime._startup_lock(wait=0),
        ):
            pass
        lock.rmdir()

    with monkeypatch.context() as patch:
        patch.setattr(config, "RUNTIME", tmp_path / "not-a-directory")
        (tmp_path / "not-a-directory").write_text("file", encoding="utf-8")
        with (
            pytest.raises(runtime.RuntimeConflict, match="Unsafe local runtime"),
            runtime._startup_lock(wait=0),
        ):
            pass

    with monkeypatch.context() as patch:
        patch.setattr(runtime, "linked", lambda path: True)
        with (
            pytest.raises(
                runtime.RuntimeConflict, match="Unsafe local runtime directory"
            ),
            runtime._startup_lock(wait=0),
        ):
            pass


class FakeProcess:
    def __init__(self, pid=4242, exit_after_polls=None):
        self.pid = pid
        self.returncode = None
        self.exit_after_polls = exit_after_polls
        self.polls = 0
        self.terminated = 0
        self.killed = 0
        self.terminate_error = None
        self.kill_error = None
        self.wait_calls = []

    def poll(self):
        self.polls += 1
        if self.exit_after_polls is not None and self.polls >= self.exit_after_polls:
            self.returncode = 1
        return self.returncode

    def terminate(self):
        self.terminated += 1
        if self.terminate_error is not None:
            raise self.terminate_error
        self.returncode = 0

    def kill(self):
        self.killed += 1
        if self.kill_error is not None:
            raise self.kill_error
        self.returncode = -9

    def wait(self, timeout=None):
        self.wait_calls.append(timeout)
        return self.returncode or 0


def _sequence_probe(states):
    remaining = list(states)

    def probe():
        if len(remaining) > 1:
            return remaining.pop(0)
        return remaining[0]

    return probe


def _install_fake_start(monkeypatch, tmp_path, states, process=None, time_shim=None):
    executable = tmp_path / ("ollama.exe" if os.name == "nt" else "ollama")
    executable.write_bytes(b"fake")
    calls = []
    proc = process or FakeProcess()

    def popen(argv, **kwargs):
        calls.append((argv, kwargs))
        return proc

    monkeypatch.setattr(runtime, "find_ollama", lambda: executable)
    monkeypatch.setattr(runtime.subprocess, "Popen", popen)
    monkeypatch.setattr(runtime, "time", time_shim or TimeShim())
    return executable, _sequence_probe(states), proc, calls


def test_ensure_local_runtime_reuses_ready_server(monkeypatch):
    ready = runtime.RuntimeStatus("ready", version="0.9.0", cloud_disabled=True)
    statuses = []
    calls = []

    def probe():
        calls.append("probe")
        return ready

    result = runtime.ensure_local_runtime(
        probe=probe, status=lambda label, detail: statuses.append((label, detail))
    )
    assert result is ready
    assert calls == ["probe"]
    assert statuses[0][0] == "Checking" and statuses[-1][0] == "Ready"


def test_ensure_local_runtime_missing_ollama(monkeypatch, tmp_path):
    _install_fake_start(
        monkeypatch,
        tmp_path,
        [runtime.RuntimeStatus("unreachable")],
    )
    monkeypatch.setattr(runtime, "find_ollama", lambda: None)
    statuses = []
    with pytest.raises(runtime.RuntimeMissing, match="not installed"):
        runtime.ensure_local_runtime(
            probe=_sequence_probe([runtime.RuntimeStatus("unreachable")]),
            status=lambda label, detail: statuses.append(label),
        )
    assert statuses == ["Checking", "Not installed"]


def test_ensure_local_runtime_conflict_states_never_start(monkeypatch):
    for kind, detail in (
        ("cloud_enabled", "cloud"),
        ("conflict", "port busy"),
        ("timeout", "slow"),
    ):
        started = []
        monkeypatch.setattr(
            runtime.subprocess,
            "Popen",
            lambda *a, _started=started, **k: _started.append(1) or FakeProcess(),
        )
        with pytest.raises(runtime.RuntimeConflict, match=detail):
            runtime.ensure_local_runtime(
                probe=lambda kind=kind, detail=detail: runtime.RuntimeStatus(
                    kind, detail=detail
                )
            )
        assert started == []


def test_ensure_local_runtime_starts_managed_server_and_records_owner(
    monkeypatch, tmp_path
):
    exe, probe, proc, calls = _install_fake_start(
        monkeypatch,
        tmp_path,
        [
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("ready", version="1.2.3", cloud_disabled=True),
        ],
    )
    statuses = []
    result = runtime.ensure_local_runtime(
        probe=probe, status=lambda label, detail: statuses.append((label, detail))
    )
    assert result.ready and result.managed and result.version == "1.2.3"
    assert [label for label, _ in statuses] == ["Checking", "Starting", "Ready"]
    assert len(calls) == 1
    argv, kwargs = calls[0]
    assert argv == [str(exe), "serve"]
    assert kwargs["env"]["OLLAMA_NO_CLOUD"] == "1"
    assert kwargs["env"]["OLLAMA_HOST"] == "127.0.0.1:11434"
    assert kwargs["cwd"] == str(exe.parent)
    assert kwargs["shell"] is False
    record = config.read_private_json(runtime._state_file())
    assert record["schema_version"] == 1 and record["owned"] is True
    assert record["pid"] == 4242
    assert record["executable"] == str(exe)
    assert record["version"] == "1.2.3"
    assert record["log"].endswith("ollama-managed.log")
    assert proc.terminated == 0


def test_ensure_local_runtime_process_exit_and_popen_failure(monkeypatch, tmp_path):
    _exe, probe, proc, _calls = _install_fake_start(
        monkeypatch,
        tmp_path,
        [
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("unreachable"),
        ],
        process=FakeProcess(exit_after_polls=1),
    )
    statuses = []
    with pytest.raises(
        runtime.RuntimeStartFailed, match="exited before becoming ready"
    ):
        runtime.ensure_local_runtime(
            probe=probe, status=lambda label, detail: statuses.append(label)
        )
    assert statuses[-1] == "Failed"
    assert proc.terminated == 0
    assert not runtime._state_file().exists()

    _exe, probe, _proc, _calls = _install_fake_start(
        monkeypatch,
        tmp_path,
        [
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("unreachable"),
        ],
    )

    def failing_popen(argv, **kwargs):
        raise OSError("cannot start")

    monkeypatch.setattr(runtime.subprocess, "Popen", failing_popen)
    with pytest.raises(runtime.RuntimeStartFailed, match="could not be started"):
        runtime.ensure_local_runtime(probe=probe)
    assert not runtime._state_file().exists()


def test_ensure_local_runtime_cancellation_and_cloud_report(monkeypatch, tmp_path):
    _exe, probe, proc, calls = _install_fake_start(
        monkeypatch,
        tmp_path,
        [
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("unreachable"),
        ],
    )
    checks = iter([True])

    with pytest.raises(KeyboardInterrupt):
        runtime.ensure_local_runtime(probe=probe, cancelled=lambda: next(checks, True))
    assert calls == []

    checks = iter([False, True])
    with pytest.raises(KeyboardInterrupt):
        runtime.ensure_local_runtime(probe=probe, cancelled=lambda: next(checks, True))
    assert len(calls) == 1
    assert proc.terminated == 1
    assert not runtime._state_file().exists()

    _exe, probe, proc, _calls = _install_fake_start(
        monkeypatch,
        tmp_path,
        [
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("cloud_enabled", detail="cloud is on"),
        ],
    )
    with pytest.raises(runtime.RuntimeStartFailed, match="did not report local-only"):
        runtime.ensure_local_runtime(probe=probe)
    assert proc.terminated == 1
    assert not runtime._state_file().exists()


def test_ensure_local_runtime_timeout_and_record_failure(monkeypatch, tmp_path):
    _exe, probe, proc, _calls = _install_fake_start(
        monkeypatch,
        tmp_path,
        [runtime.RuntimeStatus("unreachable")],
        time_shim=TimeShim(),
    )
    with pytest.raises(runtime.RuntimeStartFailed, match="did not become ready"):
        runtime.ensure_local_runtime(probe=probe, timeout=0.2)
    assert proc.terminated == 1
    assert not runtime._state_file().exists()

    _exe, probe, proc, _calls = _install_fake_start(
        monkeypatch,
        tmp_path,
        [
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("unreachable"),
            runtime.RuntimeStatus("ready", version="1.0.0", cloud_disabled=True),
        ],
    )
    monkeypatch.setattr(
        runtime,
        "write_private_json",
        lambda *a, **k: (_ for _ in ()).throw(Blocked("unsafe state")),
    )
    with pytest.raises(runtime.RuntimeStartFailed, match="ownership"):
        runtime.ensure_local_runtime(probe=probe)
    assert proc.terminated == 1


def test_terminate_process_tries_kill_after_terminate_error():
    exited = FakeProcess()
    exited.returncode = 0
    runtime._terminate_process(exited)
    assert exited.terminated == 0 and exited.killed == 0

    stubborn = FakeProcess()
    stubborn.terminate_error = OSError("denied")
    stubborn.kill_error = OSError("still denied")
    runtime._terminate_process(stubborn)
    assert stubborn.terminated == 1 and stubborn.killed == 1
    assert stubborn.wait_calls == []

    stubborn = FakeProcess()
    stubborn.terminate_error = subprocess.TimeoutExpired("x", 4)
    runtime._terminate_process(stubborn)
    assert stubborn.terminated == 1 and stubborn.killed == 1
    assert stubborn.wait_calls == [4]


def test_stop_owned_runtime_only_stops_verified_managed_process(monkeypatch, tmp_path):
    assert runtime.stop_owned_runtime() == (
        False,
        "No app-managed Ollama server is recorded; nothing was stopped.",
    )
    record = {
        "owned": True,
        "pid": 77,
        "executable": str(tmp_path / "ollama.exe"),
        "version": "1.0.0",
    }
    config.write_private_json(runtime._state_file(), record)

    monkeypatch.setattr(runtime, "_process_executable", lambda pid: None)
    ok, message = runtime.stop_owned_runtime()
    assert ok is False and "not running" in message
    assert runtime._managed_record() is None

    config.write_private_json(runtime._state_file(), record)
    monkeypatch.setattr(
        runtime, "_process_executable", lambda pid: str(tmp_path / "other.exe")
    )
    ok, message = runtime.stop_owned_runtime()
    assert ok is False and "does not match" in message
    assert runtime._managed_record() is not None

    monkeypatch.setattr(
        runtime, "_process_executable", lambda pid: record["executable"]
    )
    monkeypatch.setattr(runtime, "_owned_process", None)
    ok, message = runtime.stop_owned_runtime()
    assert not ok and "nothing was stopped" in message
    child = FakeProcess(pid=77)
    monkeypatch.setattr(runtime, "_owned_process", child)
    terminate = runtime._terminate_process
    monkeypatch.setattr(runtime, "_terminate_process", lambda child: None)
    ok, message = runtime.stop_owned_runtime()
    assert ok is False and "could not be stopped" in message
    assert runtime._managed_record() is not None

    monkeypatch.setattr(runtime, "_terminate_process", terminate)
    ok, message = runtime.stop_owned_runtime()
    assert ok is True and "Stopped" in message
    assert runtime._managed_record() is None


@pytest.mark.skipif(os.name != "nt", reason="Windows process verification")
def test_windows_process_helpers_verify_disposable_child():
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        observed = runtime._process_executable(child.pid)
        assert observed and Path(observed).name.lower().startswith("python")
        assert runtime._process_executable(-1) is None
        runtime._terminate_process(child)
        child.wait(timeout=10)
        assert child.poll() is not None
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=10)


def test_powershell_signature_parses_and_bounds_subprocess(monkeypatch):
    captured = {}

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                {"Status": "Valid", "Subject": "CN=Ollama, O=Ollama"}
            ).encode(),
        )

    monkeypatch.setattr(runtime.subprocess, "run", fake_run)
    result = runtime._powershell_signature(Path("C:/tmp/OllamaSetup.exe"))
    assert result["Status"] == "Valid"
    assert "Get-AuthenticodeSignature" in captured["cmd"][-1]
    assert captured["kwargs"]["env"]["PSModulePath"] == str(
        Path(captured["cmd"][0]).parent / "Modules"
    )
    assert (
        captured["kwargs"]["env"]["FORGEAI_SIG_TARGET"] == "C:\\tmp\\OllamaSetup.exe"
        or captured["kwargs"]["env"]["FORGEAI_SIG_TARGET"] == "C:/tmp/OllamaSetup.exe"
    )
    assert captured["kwargs"]["timeout"] == 30

    outputs = [
        SimpleNamespace(returncode=1, stdout=b""),
        SimpleNamespace(returncode=0, stdout=b"not-json"),
        SimpleNamespace(returncode=0, stdout=b"[]"),
    ]
    for output in outputs:
        monkeypatch.setattr(runtime.subprocess, "run", lambda *a, _o=output, **k: _o)
        assert runtime._powershell_signature(Path("x")) == {
            "Status": "Unverifiable",
            "Subject": "",
        }

    for error in (
        OSError("missing powershell"),
        subprocess.TimeoutExpired("powershell", 30),
    ):

        def raising_run(*args, _e=error, **kwargs):
            raise _e

        monkeypatch.setattr(runtime.subprocess, "run", raising_run)
        assert runtime._powershell_signature(Path("x"))["Status"] == "Unverifiable"


class FakeWindowsOS:
    name = "nt"

    def __init__(self, real_os=os):
        self.path = real_os.path
        self.environ = real_os.environ
        self.started = []
        self.replace_error = None
        self._replace = real_os.replace

    def replace(self, source, target):
        if self.replace_error is not None:
            raise self.replace_error
        return self._replace(source, target)

    def startfile(self, target):
        self.started.append(target)


class FakeDownloadResponse:
    def __init__(self, url, chunks, headers=None):
        self.url = url
        self.chunks = list(chunks)
        self.headers = headers or {}
        self.closed = False

    def geturl(self):
        return self.url

    def read(self, size):
        return self.chunks.pop(0) if self.chunks else b""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True
        return False


def _fake_urlopen_factory(response=None, error=None, captured=None):
    def fake(request, timeout=None, context=None):
        if captured is not None:
            captured.update(request=request, timeout=timeout, context=context)
        if error is not None:
            raise error
        return response

    return fake


def test_official_metadata_current_size_and_bad_release(monkeypatch):
    asset = {
        "name": "OllamaSetup.exe",
        "browser_download_url": "https://github.com/ollama/ollama/releases/download/v0.40.26/OllamaSetup.exe",
        "size": 2_109_369_192,
        "digest": "sha256:" + "a" * 64,
        "state": "uploaded",
    }
    release = {"tag_name": "v0.40.26", "draft": False, "assets": [asset]}

    def fetch(*a, **kw):
        return FakeDownloadResponse(
            runtime.OFFICIAL_RELEASE, [json.dumps(release).encode()]
        )

    monkeypatch.setattr(runtime.urllib.request, "urlopen", fetch)
    assert runtime._installer_metadata(None) == (asset["size"], "a" * 64)
    for changes in (
        {"size": 0},
        {"size": 2**33},
        {"digest": None},
        {"browser_download_url": "https://example.invalid/"},
    ):
        release["assets"] = [asset | changes]
        with pytest.raises(Blocked, match="metadata"):
            runtime._installer_metadata(None)
    release["assets"] = [asset, asset]
    with pytest.raises(Blocked, match="metadata"):
        runtime._installer_metadata(None)


def _expect_installer(monkeypatch, data):
    monkeypatch.setattr(
        runtime,
        "_installer_metadata",
        lambda context: (len(data), hashlib.sha256(data).hexdigest()),
    )


def test_download_official_installer_verifies_and_saves(monkeypatch, tmp_path):
    _expect_installer(monkeypatch, b"abcdef")
    shim = FakeWindowsOS()
    monkeypatch.setattr(runtime, "os", shim)
    monkeypatch.setattr(
        runtime,
        "_powershell_signature",
        lambda path: {"Status": "Valid", "Subject": "CN=Ollama Inc."},
    )
    captured = {}
    response = FakeDownloadResponse(
        runtime.OFFICIAL_WINDOWS_INSTALLER,
        [b"abc", b"def"],
        {"Content-Length": "6"},
    )
    monkeypatch.setattr(
        runtime.urllib.request,
        "urlopen",
        _fake_urlopen_factory(response=response, captured=captured),
    )
    progress = []
    result = runtime.download_official_installer(
        tmp_path / "installers",
        progress=lambda done, total: progress.append((done, total)),
        timeout=30,
    )
    target = tmp_path / "installers" / "OllamaSetup.exe"
    assert target.read_bytes() == b"abcdef"
    assert result["path"] == target
    assert result["bytes"] == 6
    assert result["sha256"] == hashlib.sha256(b"abcdef").hexdigest()
    assert result["signer"] == "CN=Ollama Inc."
    assert progress == [(3, 6), (6, 6)]
    assert not (target.parent / "OllamaSetup.part.exe").exists()
    assert response.closed
    assert captured["request"].full_url == runtime.OFFICIAL_WINDOWS_INSTALLER
    assert "ForgeAI-Setup/" in captured["request"].get_header("User-agent")
    assert captured["timeout"] == 30

    # A valid publisher alone cannot authorize a different file.
    _expect_installer(monkeypatch, b"123456")
    response.chunks = [b"abcdef"]
    with pytest.raises(Blocked, match="integrity"):
        runtime.download_official_installer(target.parent)
    assert target.read_bytes() == b"abcdef"

    # Unknown total size is honest: progress receives None, not an invented total.
    _expect_installer(monkeypatch, b"xyz")
    captured = {}
    response = FakeDownloadResponse(
        "https://github.com/ollama/ollama/releases/download/v1/OllamaSetup.exe",
        [b"xyz"],
    )
    monkeypatch.setattr(
        runtime.urllib.request,
        "urlopen",
        _fake_urlopen_factory(response=response, captured=captured),
    )
    progress = []
    result = runtime.download_official_installer(
        target.parent, progress=lambda done, total: progress.append((done, total))
    )
    assert progress == [(3, None)]
    assert result["bytes"] == 3


def test_download_official_installer_rejects_unsafe_conditions(monkeypatch, tmp_path):
    _expect_installer(monkeypatch, b"new")
    shim = FakeWindowsOS()
    monkeypatch.setattr(runtime, "os", shim)
    monkeypatch.setattr(
        runtime,
        "_powershell_signature",
        lambda path: {"Status": "Valid", "Subject": "CN=Ollama Inc."},
    )
    dest = tmp_path / "installers"
    part = dest / "OllamaSetup.part.exe"
    target = dest / "OllamaSetup.exe"

    # Non-Windows refuses before touching the network.
    shim.name = "posix"
    with pytest.raises(Blocked, match="only supported on Windows"):
        runtime.download_official_installer(dest)
    shim.name = "nt"

    # Unsafe existing installer paths are refused.
    dest.mkdir()
    target.mkdir()
    with pytest.raises(Blocked, match="Unsafe existing Ollama installer"):
        runtime.download_official_installer(dest)
    target.rmdir()

    part.mkdir()
    with pytest.raises(Blocked, match="Unsafe temporary Ollama installer"):
        runtime.download_official_installer(dest)
    part.rmdir()

    # Redirects to non-official hosts or plain HTTP are refused.
    for url in ("https://evil.example/OllamaSetup.exe", "http://ollama.com/x"):
        response = FakeDownloadResponse(url, [b"abc"])
        monkeypatch.setattr(
            runtime.urllib.request,
            "urlopen",
            _fake_urlopen_factory(response=response),
        )
        with pytest.raises(Blocked, match="unexpected host"):
            runtime.download_official_installer(dest)
        assert not part.exists() and not target.exists()

    # Cancellation removes the partial file and raises KeyboardInterrupt.
    response = FakeDownloadResponse(runtime.OFFICIAL_WINDOWS_INSTALLER, [b"abc"])
    monkeypatch.setattr(
        runtime.urllib.request, "urlopen", _fake_urlopen_factory(response=response)
    )
    with pytest.raises(KeyboardInterrupt):
        runtime.download_official_installer(dest, cancelled=lambda: True)
    assert not part.exists()

    # Timeout becomes a clean failure.
    response = FakeDownloadResponse(runtime.OFFICIAL_WINDOWS_INSTALLER, [b"abc"])
    monkeypatch.setattr(
        runtime.urllib.request, "urlopen", _fake_urlopen_factory(response=response)
    )
    with monkeypatch.context() as patch:
        patch.setattr(runtime, "time", TimeShim(monotonic=iter([0.0, 1000.0])))
        with pytest.raises(Blocked, match="timed out"):
            runtime.download_official_installer(dest, timeout=5)

    # Network errors and oversized or empty downloads are refused.
    for error in (URLError("offline"), OSError("reset"), HTTPException("bad")):
        monkeypatch.setattr(
            runtime.urllib.request, "urlopen", _fake_urlopen_factory(error=error)
        )
        with pytest.raises(Blocked, match="download failed"):
            runtime.download_official_installer(dest)

    class BigBytes(bytes):
        def __len__(self):
            return runtime.MAX_INSTALLER_BYTES + 1

    response = FakeDownloadResponse(
        runtime.OFFICIAL_WINDOWS_INSTALLER, [BigBytes(b"x")]
    )
    monkeypatch.setattr(
        runtime.urllib.request, "urlopen", _fake_urlopen_factory(response=response)
    )
    with pytest.raises(Blocked, match="size limit"):
        runtime.download_official_installer(dest)
    assert not part.exists()

    response = FakeDownloadResponse(runtime.OFFICIAL_WINDOWS_INSTALLER, [])
    monkeypatch.setattr(
        runtime.urllib.request, "urlopen", _fake_urlopen_factory(response=response)
    )
    with pytest.raises(Blocked, match="was empty"):
        runtime.download_official_installer(dest)

    # Signature verification failures never overwrite or run an installer.
    target.write_bytes(b"old-verified")
    for signature in (
        {"Status": "NotSigned", "Subject": ""},
        {"Status": "Valid", "Subject": "CN=SomethingElse"},
        {"Status": "Valid", "Subject": "CN=Not Ollama Inc., O=Ollama"},
    ):
        response = FakeDownloadResponse(runtime.OFFICIAL_WINDOWS_INSTALLER, [b"new"])
        monkeypatch.setattr(
            runtime.urllib.request, "urlopen", _fake_urlopen_factory(response=response)
        )
        monkeypatch.setattr(
            runtime, "_powershell_signature", lambda path, sig=signature: sig
        )
        with pytest.raises(Blocked, match="signature could not be verified"):
            runtime.download_official_installer(dest)
        assert target.read_bytes() == b"old-verified"
        assert not part.exists()

    monkeypatch.setattr(
        runtime,
        "_powershell_signature",
        lambda path: {"Status": "Valid", "Subject": "CN=Ollama Inc."},
    )
    shim.replace_error = OSError("locked")
    response = FakeDownloadResponse(runtime.OFFICIAL_WINDOWS_INSTALLER, [b"new"])
    monkeypatch.setattr(
        runtime.urllib.request, "urlopen", _fake_urlopen_factory(response=response)
    )
    with pytest.raises(Blocked, match="could not be saved"):
        runtime.download_official_installer(dest)
    assert not part.exists() and target.read_bytes() == b"old-verified"


def test_launch_official_installer_requires_valid_signature_and_consent(
    monkeypatch, tmp_path
):
    shim = FakeWindowsOS()
    monkeypatch.setattr(runtime, "os", shim)
    installer = tmp_path / "OllamaSetup.exe"
    installer.write_bytes(b"installer")

    signatures = {"value": {"Status": "Valid", "Subject": "CN=Ollama Inc."}}
    monkeypatch.setattr(
        runtime, "_powershell_signature", lambda path: signatures["value"]
    )

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    expected = hashlib.sha256(installer.read_bytes()).hexdigest()

    def launch(path):
        return runtime.launch_official_installer(path, expected_sha256=expected)

    settings = tmp_path / ".ollama" / "server.json"
    with pytest.raises(Blocked, match="changed"):
        runtime.launch_official_installer(installer, expected_sha256="0" * 64)
    assert not settings.exists() and not shim.started
    assert launch(installer) is True
    assert json.loads(settings.read_bytes()) == {"disable_ollama_cloud": True}
    settings.write_text('{"other": 1}')
    runtime._prepare_local_only(tmp_path)
    assert settings.read_text() == '{"other": 1}'
    assert shim.started == [str(installer)]

    signatures["value"] = {"Status": "Invalid", "Subject": "CN=Ollama Inc."}
    with pytest.raises(Blocked, match="no longer valid"):
        launch(installer)
    assert len(shim.started) == 1

    signatures["value"] = {"Status": "Valid", "Subject": "CN=Ollama Inc."}
    with pytest.raises(Blocked, match="missing"):
        launch(tmp_path / "missing.exe")
    with pytest.raises(Blocked, match="missing"):
        launch(tmp_path)

    shim.name = "posix"
    with pytest.raises(Blocked, match="Open https://ollama.com/download"):
        launch(installer)


def test_download_page_and_runtime_summary(monkeypatch):
    monkeypatch.setattr(runtime.webbrowser, "open", lambda url, new=0: True)
    assert runtime.open_official_download_page() is True

    def broken(*args, **kwargs):
        raise RuntimeError("no browser")

    monkeypatch.setattr(runtime.webbrowser, "open", broken)
    assert runtime.open_official_download_page() is False

    status = runtime.RuntimeStatus(
        "ready",
        version="1.2.3",
        cloud_disabled=True,
        managed=True,
    )
    summary = runtime.runtime_summary(status)
    assert "Endpoint: http://127.0.0.1:11434" in summary
    assert "Server: ready 1.2.3" in summary
    assert "cloud disabled: yes" in summary
    assert "app-managed: yes" in summary
    plain = runtime.runtime_summary(runtime.RuntimeStatus("conflict"))
    assert "cloud disabled: no" in plain and "app-managed: no" in plain
    assert "logs" in runtime.runtime_log_hint()
