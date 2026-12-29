"""Managed local-only Ollama runtime discovery, startup and safe ownership."""

import errno
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from . import config
from .config import (
    Blocked,
    Failure,
    clean,
    linked,
    read_private_json,
    write_private_json,
)

HOSTNAME = "127.0.0.1"
PORT = 11434
OLLAMA_HOST = f"{HOSTNAME}:{PORT}"
OFFICIAL_PAGE = "https://ollama.com/download"
OFFICIAL_WINDOWS_INSTALLER = "https://ollama.com/download/OllamaSetup.exe"
OFFICIAL_RELEASE = "https://api.github.com/repos/ollama/ollama/releases/latest"
MAX_INSTALLER_BYTES = 4 * 1024**3
STARTUP_TIMEOUT = 20.0
LOG_LIMIT = 2_000_000
_owned_process = None


class RuntimeProblem(Failure):
    def __init__(self, message):
        super().__init__(message, 3)


class RuntimeMissing(RuntimeProblem):
    pass


class RuntimeConflict(RuntimeProblem):
    pass


class RuntimeStartFailed(RuntimeProblem):
    pass


@dataclass(frozen=True)
class RuntimeStatus:
    kind: str
    version: str = ""
    cloud_disabled: bool = False
    managed: bool = False
    detail: str = ""

    @property
    def ready(self):
        return self.kind == "ready"


def _json_request(method, route, body=None, timeout=2.0):
    """Return (kind, payload) where kind is ok/refused/timeout/conflict."""
    connection = HTTPConnection(HOSTNAME, PORT, timeout=timeout)
    try:
        headers = {"Content-Type": "application/json"}
        payload = json.dumps(body) if body is not None else None
        connection.request(method, "/api/" + route, payload, headers)
        response = connection.getresponse()
        data = response.read(4_000_000)
        if response.status != 200:
            return "conflict", None
        parsed = json.loads(data)
        if not isinstance(parsed, dict):
            return "conflict", None
        return "ok", parsed
    except TimeoutError:
        return "timeout", None
    except ConnectionRefusedError:
        return "refused", None
    except OSError as exc:
        if isinstance(exc, (ssl.SSLError,)):
            return "conflict", None
        if getattr(exc, "errno", None) in (errno.ECONNREFUSED, 10061):
            return "refused", None
        if getattr(exc, "winerror", None) in (10061,):
            return "refused", None
        return "timeout", None
    except (ValueError, HTTPException, UnicodeError):
        return "conflict", None
    finally:
        connection.close()


def _state_file():
    return Path(config.RUNTIME) / "ollama-managed.json"


def _lock_file():
    return Path(config.RUNTIME) / "ollama.lock"


def _managed_record():
    try:
        record = read_private_json(_state_file())
    except (Blocked, ValueError, OSError):
        return None
    if not isinstance(record, dict) or record.get("owned") is not True:
        return None
    pid = record.get("pid")
    exe = record.get("executable")
    if type(pid) is not int or pid <= 0 or not isinstance(exe, str) or not exe:
        return None
    return record


def probe_server():
    """Classify the endpoint without starting or stopping any process."""
    # Winsock can take just over two seconds to return WSAECONNREFUSED.
    # Never interpret a genuine timeout as permission to start a server.
    kind, version = _json_request(
        "GET", "version", timeout=4.0 if os.name == "nt" else 1.5
    )
    if kind == "refused":
        return RuntimeStatus(
            "unreachable", detail="No local Ollama server is listening."
        )
    if kind == "timeout":
        return RuntimeStatus(
            "timeout",
            detail="Local Ollama did not answer; no external process was changed.",
        )
    if kind != "ok" or not isinstance(version.get("version"), str):
        return RuntimeStatus(
            "conflict",
            detail="Port 11434 is used by another service, not Ollama.",
        )
    status_kind, payload = _json_request("GET", "status", timeout=1.5)
    if status_kind != "ok":
        return RuntimeStatus(
            "conflict",
            version=clean(version["version"]),
            detail="Ollama cloud status could not be verified; OLLAMA_NO_CLOUD=1 is required.",
        )
    cloud = payload.get("cloud")
    disabled = isinstance(cloud, dict) and cloud.get("disabled") is True
    record = _managed_record()
    managed = bool(record and record.get("version") == version["version"])
    if not disabled:
        return RuntimeStatus(
            "cloud_enabled",
            version=clean(version["version"]),
            cloud_disabled=False,
            managed=managed,
            detail=(
                "Ollama has cloud enabled. Quit your own Ollama tray app, then "
                "choose Start local Ollama. ForgeAI will not stop another server."
            ),
        )
    return RuntimeStatus(
        "ready",
        version=clean(version["version"]),
        cloud_disabled=True,
        managed=managed,
    )


def ollama_candidates():
    names = ("ollama",)
    if os.name == "nt":
        bases = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama",
            Path(os.environ.get("ProgramFiles", "")) / "Ollama",
            Path(os.environ.get("ProgramFiles(x86)", "")) / "Ollama",
        ]
        for base in bases:
            if str(base) not in ("", ".") and base.is_absolute():
                names = names + (str(base / "ollama.exe"),)
    else:
        for candidate in (
            "/usr/local/bin/ollama",
            "/usr/bin/ollama",
            "/opt/homebrew/bin/ollama",
            "/Applications/Ollama.app/Contents/Resources/ollama",
            str(Path.home() / ".local" / "bin" / "ollama"),
        ):
            names = names + (candidate,)
    return names


def find_ollama():
    """Never resolve an implicit current-directory executable or shell wrapper."""
    cwd = Path.cwd().resolve()
    for candidate in ollama_candidates():
        path = Path(candidate)
        if path.is_absolute():
            locations = [path]
        else:
            name = "ollama.exe" if os.name == "nt" else "ollama"
            locations = [
                Path(d) / name for d in os.get_exec_path() if Path(d).is_absolute()
            ]
        for location in locations:
            try:
                if not location.is_file() or not os.access(location, os.X_OK):
                    continue
                resolved = location.resolve(strict=True)
                if cwd != Path.home().resolve() and resolved.is_relative_to(cwd):
                    continue
                if os.name == "nt" and resolved.name.casefold() != "ollama.exe":
                    continue
                return resolved
            except OSError:
                continue
    return None


def _managed_environment():
    env = os.environ.copy()
    env["OLLAMA_NO_CLOUD"] = "1"
    env["OLLAMA_HOST"] = OLLAMA_HOST
    return env


def _prepare_log_dir():
    folder = Path(config.LOGS)
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError:
        raise RuntimeStartFailed("Unsafe local log directory for Ollama.") from None
    if linked(folder) or not folder.is_dir():
        raise RuntimeStartFailed("Unsafe local log directory for Ollama.")
    return folder


def _open_runtime_log(folder):
    path = folder / "ollama-managed.log"
    if os.path.lexists(path):
        if linked(path) or not path.is_file() or path.stat().st_nlink != 1:
            raise RuntimeStartFailed("Unsafe managed Ollama log file.")
        if path.stat().st_size > LOG_LIMIT:
            backup = folder / "ollama-managed.log.1"
            if not os.path.lexists(backup):
                os.replace(path, backup)
            else:
                path.unlink()
    return path, path.open("ab")


def _log_tail(path, limit=400):
    try:
        with Path(path).open("rb") as stream:
            stream.seek(0, os.SEEK_END)
            size = stream.tell()
            stream.seek(max(0, size - limit))
            return clean(stream.read(limit).decode("utf-8", "replace")).strip()
    except OSError:
        return ""


@contextmanager
def _startup_lock(wait=5.0):
    folder = Path(config.RUNTIME)
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError:
        raise RuntimeConflict("Unsafe local runtime directory.") from None
    if linked(folder) or not folder.is_dir():
        raise RuntimeConflict("Unsafe local runtime directory.")
    lock = _lock_file()
    if os.path.lexists(lock) and (
        linked(lock) or not lock.is_file() or lock.stat().st_nlink != 1
    ):
        raise RuntimeConflict("Unsafe local runtime lock.")
    stream = lock.open("a+b")
    try:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"\0")
            stream.flush()
    except OSError:
        stream.close()
        raise RuntimeConflict("Unsafe local runtime lock.") from None
    acquired = False
    try:
        deadline = time.monotonic() + max(0.0, wait)
        while True:
            try:
                if os.name == "nt":
                    import msvcrt

                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise RuntimeConflict(
                        "Another ForgeAI startup is preparing local Ollama; retry shortly."
                    ) from None
                time.sleep(0.15)
        yield
    finally:
        if acquired:
            try:
                if os.name == "nt":
                    import msvcrt

                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(stream, fcntl.LOCK_UN)
            except OSError:
                pass
        stream.close()


def _terminate_process(handle):
    """Terminate only the child handle created by this process."""
    if handle.poll() is not None:
        return
    try:
        handle.terminate()
        handle.wait(timeout=4)
    except (OSError, subprocess.TimeoutExpired):
        try:
            handle.kill()
            handle.wait(timeout=4)
        except (OSError, subprocess.TimeoutExpired):
            pass


def _record_managed(process, binary, version, log_path):
    payload = {
        "schema_version": 1,
        "owned": True,
        "pid": process.pid,
        "executable": str(binary),
        "version": version,
        "log": str(log_path),
        "started_at": datetime.now(UTC).isoformat(),
    }
    try:
        write_private_json(_state_file(), payload)
    except (Blocked, OSError, ValueError):
        return False
    return True


def _clear_record():
    try:
        path = _state_file()
        if os.path.lexists(path) and not linked(path):
            path.unlink()
    except OSError:
        pass


def ensure_local_runtime(
    *,
    cancelled=lambda: False,
    status=lambda state, detail: None,
    timeout=STARTUP_TIMEOUT,
    probe=None,
    automatic=False,
):
    """Reuse a verified server or start one app-managed local-only server.

    Existing servers are never stopped or reconfigured. No process is started
    when another service holds port 11434.
    """
    global _owned_process
    probe = probe or probe_server
    status("Checking", "Checking local Ollama on 127.0.0.1:11434")
    current = probe()
    if current.ready:
        status("Ready", f"Ollama {current.version} is local-only")
        return current
    if current.kind in ("cloud_enabled", "conflict"):
        raise RuntimeConflict(current.detail)
    if current.kind == "timeout":
        raise RuntimeConflict(current.detail)
    binary = find_ollama()
    if binary is None:
        status("Not installed", "Ollama was not found on this computer")
        raise RuntimeMissing(
            "Ollama is not installed. Install it from the official site: "
            + OFFICIAL_PAGE
        )
    if automatic and (
        os.name != "nt" or not _official_signer(_powershell_signature(binary))
    ):
        raise RuntimeStartFailed("Could not verify Ollama for automatic startup.")
    with _startup_lock(wait=min(5.0, timeout)):
        current = probe()
        if current.ready:
            status("Ready", f"Ollama {current.version} is local-only")
            return current
        if current.kind in ("cloud_enabled", "conflict", "timeout"):
            raise RuntimeConflict(current.detail)
        if cancelled():
            raise KeyboardInterrupt
        folder = _prepare_log_dir()
        log_path, log_stream = _open_runtime_log(folder)
        env = _managed_environment()
        creationflags = 0
        popen_extra = {}
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
                subprocess, "CREATE_NEW_PROCESS_GROUP", 0
            )
        else:
            popen_extra["start_new_session"] = True
        status("Starting", f"Starting app-managed Ollama from {binary.name}")
        try:
            try:
                process = subprocess.Popen(
                    [str(binary), "serve"],
                    cwd=str(binary.parent),
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=log_stream,
                    stderr=subprocess.STDOUT,
                    shell=False,
                    creationflags=creationflags,
                    **popen_extra,
                )
            except OSError:
                raise RuntimeStartFailed(
                    "Ollama could not be started. Check the installation and permissions, "
                    "then retry forgeai doctor."
                ) from None
        finally:
            try:
                log_stream.close()
            except OSError:
                pass
        deadline = time.monotonic() + max(0.2, timeout)
        try:
            while time.monotonic() < deadline:
                if cancelled():
                    raise KeyboardInterrupt
                if process.poll() is not None:
                    raise RuntimeStartFailed(
                        "Ollama exited before becoming ready. Inspect the local log "
                        + log_path.name
                        + " and retry."
                    )
                state = probe()
                if state.ready:
                    if not _record_managed(process, binary, state.version, log_path):
                        raise RuntimeStartFailed(
                            "Ollama started but ownership could not be recorded; "
                            "the managed process was stopped."
                        )
                    _owned_process = process
                    status("Ready", f"Ollama {state.version} is local-only")
                    return RuntimeStatus(
                        "ready",
                        version=state.version,
                        cloud_disabled=True,
                        managed=True,
                    )
                if state.kind in ("cloud_enabled", "conflict"):
                    raise RuntimeStartFailed(
                        "The managed Ollama did not report local-only status."
                    )
                time.sleep(0.2)
            raise RuntimeStartFailed(
                f"Ollama did not become ready within {timeout:g} seconds. "
                + (
                    "Inspect local log " + log_path.name + " and retry."
                    if log_path.exists()
                    else "Retry forgeai doctor."
                )
            )
        except BaseException:
            _terminate_process(process)
            _clear_record()
            status("Failed", "Ollama did not start")
            raise


def _process_executable(pid):
    """Best-effort executable path lookup for verifying recorded ownership."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            process_query_limited_information = 0x1000
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.argtypes = [
                wintypes.DWORD,
                wintypes.BOOL,
                wintypes.DWORD,
            ]
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.QueryFullProcessImageNameW.argtypes = [
                wintypes.HANDLE,
                wintypes.DWORD,
                wintypes.LPWSTR,
                ctypes.POINTER(wintypes.DWORD),
            ]
            kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            handle = kernel32.OpenProcess(process_query_limited_information, False, pid)
            if not handle:
                return None
            try:
                size = wintypes.DWORD(32768)
                buffer = ctypes.create_unicode_buffer(size.value)
                if not kernel32.QueryFullProcessImageNameW(
                    handle, 0, buffer, ctypes.byref(size)
                ):
                    return None
                return buffer.value
            finally:
                kernel32.CloseHandle(handle)
        except Exception:  # noqa: BLE001 - verification failure must be safe
            return None
    try:
        return os.readlink(f"/proc/{pid}/exe")
    except OSError:
        return None


def stop_owned_runtime():
    """Only a live child handle is authority to stop a process; never trust a PID file."""
    global _owned_process
    record = _managed_record()
    if record is None:
        return False, "No app-managed Ollama server is recorded; nothing was stopped."
    pid = record["pid"]
    observed = _process_executable(pid)
    if observed is None:
        _clear_record()
        return False, "The recorded app-managed Ollama process is not running."
    if os.path.normcase(observed) != os.path.normcase(record["executable"]):
        return False, "The recorded process does not match the app-managed Ollama path."
    child = _owned_process
    if child is None or child.pid != pid or child.poll() is not None:
        return False, "Cannot verify a live child process; nothing was stopped."
    _terminate_process(child)
    if child.poll() is None:
        return False, "The app-managed Ollama process could not be stopped."
    _owned_process = None
    _clear_record()
    return True, "Stopped the app-managed local Ollama server."


def _sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _official_signer(signature):
    # Check the publisher's common name, not an arbitrary subject substring.
    subject = str(signature.get("Subject", ""))
    return signature.get("Status") == "Valid" and bool(
        re.match(
            r'^CN=(?:Ollama Inc\.|"Ollama, Inc\."|Ollama)(?:,|$)',
            subject,
            re.IGNORECASE,
        )
    )


def _powershell_signature(path):
    script = (
        "$ErrorActionPreference = 'Stop'; "
        "try { $s = Get-AuthenticodeSignature -LiteralPath $env:FORGEAI_SIG_TARGET; "
        "if (!$s) { throw 'No signature result' }; "
        "[pscustomobject]@{Status=[string]$s.Status; "
        "Subject=[string]$s.SignerCertificate.Subject} | ConvertTo-Json -Compress } "
        "catch { [pscustomobject]@{Status=('Unverifiable: ' + $_.Exception.GetType().Name); "
        "Subject=''} | ConvertTo-Json -Compress }"
    )
    env = os.environ.copy()
    env["FORGEAI_SIG_TARGET"] = str(path)
    powershell = os.path.join(
        os.environ.get("SystemRoot", r"C:\Windows"),
        "System32",
        "WindowsPowerShell",
        "v1.0",
        "powershell.exe",
    )
    # Use Windows' built-in signature provider, independent of caller module paths.
    env["PSModulePath"] = str(Path(powershell).parent / "Modules")
    try:
        completed = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            timeout=30,
            env=env,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {"Status": "Unverifiable", "Subject": ""}
    if completed.returncode != 0:
        return {"Status": "Unverifiable", "Subject": ""}
    try:
        data = json.loads(completed.stdout.decode("utf-8", "replace"))
    except ValueError:
        return {"Status": "Unverifiable", "Subject": ""}
    if not isinstance(data, dict):
        return {"Status": "Unverifiable", "Subject": ""}
    return data


def _remove_quietly(path):
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass


def _installer_metadata(context):
    """Bind the official download to the exact published release asset."""
    request = urllib.request.Request(
        OFFICIAL_RELEASE, headers={"User-Agent": "ForgeAI-Setup/0.2.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30, context=context) as response:
            if response.geturl() != OFFICIAL_RELEASE:
                raise ValueError
            release = json.loads(response.read(1_000_001))
        tag = release["tag_name"]
        if release["draft"] or not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
            raise ValueError
        (asset,) = [a for a in release["assets"] if a["name"] == "OllamaSetup.exe"]
        url = (
            f"https://github.com/ollama/ollama/releases/download/{tag}/OllamaSetup.exe"
        )
        size = asset["size"]
        digest = asset["digest"]
        if (
            asset["state"] != "uploaded"
            or asset["browser_download_url"] != url
            or type(size) is not int
            or not 0 < size <= MAX_INSTALLER_BYTES
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
        ):
            raise ValueError
        return size, digest.removeprefix("sha256:")
    except (OSError, HTTPException, KeyError, ValueError, TypeError, RecursionError):
        raise Blocked(
            "Could not verify official Ollama release metadata from GitHub. "
            "Check connectivity or use the official download page."
        ) from None


def download_official_installer(
    dest_dir,
    *,
    progress=lambda done, total: None,
    cancelled=lambda: False,
    timeout=300,
):
    """Download the official Windows Ollama installer and verify its signature.

    The URL is fixed to the official HTTPS endpoint. The downloaded file is
    verified with the Windows Authenticode trust store and must be signed for
    Ollama before it is returned. The caller asks separately before running it.
    """
    if os.name != "nt":
        raise Blocked(
            "Guided installer download is only supported on Windows. "
            f"Download Ollama from {OFFICIAL_PAGE} and retry setup."
        )
    folder = Path(dest_dir)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if linked(folder) or linked(folder.parent) or not folder.is_dir():
        raise Blocked("Choose an ordinary private ForgeAI runtime folder.")
    target = folder / "OllamaSetup.exe"
    if os.path.lexists(target) and (
        linked(target) or not target.is_file() or target.stat().st_nlink != 1
    ):
        raise Blocked("Unsafe existing Ollama installer path; nothing was saved.")
    part = folder / "OllamaSetup.part.exe"
    _remove_quietly(part)
    if os.path.lexists(part):
        raise Blocked("Unsafe temporary Ollama installer path.")
    context = ssl.create_default_context()
    request = urllib.request.Request(
        OFFICIAL_WINDOWS_INSTALLER,
        headers={"User-Agent": "ForgeAI-Setup/0.2.0"},
    )
    expected_size, expected_digest = _installer_metadata(context)
    if shutil.disk_usage(folder).free < expected_size + 32 * 1024**2:
        raise Blocked("Not enough disk space for the official Ollama download.")
    deadline = time.monotonic() + timeout
    digest = hashlib.sha256()
    done = 0
    try:
        with urllib.request.urlopen(request, timeout=30, context=context) as response:
            final = urllib.parse.urlsplit(response.geturl())
            if (
                final.scheme != "https"
                or not final.hostname
                or (
                    final.hostname != "ollama.com"
                    and not final.hostname.endswith(".ollama.com")
                    and final.hostname != "github.com"
                    and not final.hostname.endswith(".github.com")
                    and final.hostname != "githubusercontent.com"
                    and not final.hostname.endswith(".githubusercontent.com")
                )
            ):
                raise Blocked(
                    "The official Ollama download redirected to an unexpected host; "
                    "nothing was saved."
                )
            length = response.headers.get("Content-Length")
            total = int(length) if isinstance(length, str) and length.isdigit() else 0
            if total and total != expected_size:
                raise Blocked(
                    "Ollama installer size differs from the release. Retry later."
                )
            with part.open("xb") as stream:
                while True:
                    if cancelled():
                        raise KeyboardInterrupt
                    if time.monotonic() > deadline:
                        raise Blocked(
                            "Official Ollama download timed out; retry setup."
                        )
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break
                    done += len(chunk)
                    if done > expected_size or done > MAX_INSTALLER_BYTES:
                        raise Blocked(
                            "Official Ollama installer exceeded the size limit."
                        )
                    stream.write(chunk)
                    digest.update(chunk)
                    progress(done, total or None)
        if total and done != total:
            raise Blocked("The official Ollama download was incomplete; retry setup.")
        if done == 0:
            raise Blocked("The official Ollama download was empty; retry setup.")
        if done != expected_size or digest.hexdigest() != expected_digest:
            raise Blocked("Ollama installer integrity check failed; retry setup.")
    except Blocked:
        _remove_quietly(part)
        raise
    except KeyboardInterrupt:
        _remove_quietly(part)
        raise
    except (urllib.error.URLError, TimeoutError, OSError, HTTPException, ValueError):
        _remove_quietly(part)
        raise Blocked(
            "Official Ollama download failed. Check internet access and retry setup."
        ) from None
    except BaseException:
        _remove_quietly(part)
        raise
    signature = _powershell_signature(part)
    if not _official_signer(signature):
        _remove_quietly(part)
        status = clean(str(signature.get("Status") or "Unverifiable"))[:36]
        raise Blocked(
            f"The Ollama installer signature could not be verified as Ollama "
            f"({status}). Check Windows certificate trust or retry; nothing was run."
        )
    try:
        os.replace(part, target)
    except OSError:
        _remove_quietly(part)
        raise Blocked(
            "The verified Ollama installer could not be saved; check disk space and retry."
        ) from None
    return {
        "path": target,
        "sha256": digest.hexdigest(),
        "signer": clean(str(signature["Subject"]))[:200],
        "bytes": done,
    }


def _prepare_local_only(home):
    """Publish new Ollama settings atomically without replacing existing files."""
    folder = home / ".ollama"
    target = folder / "server.json"
    try:
        if linked(folder) or linked(target):
            raise Blocked(
                "Linked Ollama settings refused. Check your Ollama installation."
            )
        folder.mkdir(mode=0o700, exist_ok=True)
        if os.path.lexists(target):
            if target.is_file():
                return
            raise Blocked("Check the existing Ollama server.json location.")
        with tempfile.NamedTemporaryFile(dir=folder, delete_on_close=False) as file:
            file.write(b'{"disable_ollama_cloud":true}\n')
            file.close()
            target.hardlink_to(file.name)
    except OSError:
        raise Blocked(
            "Could not create local-only Ollama settings. Check disk space and permissions."
        ) from None


def launch_official_installer(path, *, expected_sha256):
    """Open a signature-verified official installer for the user to finish."""
    if os.name != "nt":
        raise Blocked(f"Open {OFFICIAL_PAGE} in a browser to install Ollama.")
    target = Path(path)
    if not target.is_file() or linked(target):
        raise Blocked("The downloaded Ollama installer is missing; retry setup.")
    signature = _powershell_signature(target)
    if not _official_signer(signature):
        raise Blocked(
            "The Ollama installer signature is no longer valid; nothing was run."
        )
    if _sha256_file(target) != expected_sha256:
        raise Blocked("The verified installer changed; download it again.")
    _prepare_local_only(Path.home())
    os.startfile(str(target))
    return True


def open_official_download_page():
    try:
        return bool(webbrowser.open(OFFICIAL_PAGE, new=2))
    except Exception:  # noqa: BLE001 - browser availability varies by desktop
        return False


def runtime_log_hint():
    return "Local app logs: %LOCALAPPDATA%\\ForgeAI\\logs"


def runtime_summary(status):
    """Return plain diagnostic lines without local private paths or secrets."""
    return (
        "Endpoint: http://127.0.0.1:11434 (loopback only) | "
        f"Server: {clean(status.kind)}"
        + (f" {clean(status.version)}" if status.version else "")
        + f" | cloud disabled: {'yes' if status.cloud_disabled else 'no'}"
        + f" | app-managed: {'yes' if status.managed else 'no'}"
    )
