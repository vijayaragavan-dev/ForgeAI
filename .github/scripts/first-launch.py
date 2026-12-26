"""Opt-in Windows runner acceptance with scripted choices, real binaries and API."""

import os
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

from forgeai import config, runtime, setup_state, startup
from forgeai.model import LocalModel


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def install_verified(path):
    # Ollama's official Windows installer uses Inno Setup. Replace only
    # the interactive ShellExecute step in this disposable runner session.
    expected = config.RUNTIME / "installers" / "OllamaSetup.exe"
    require(Path(path) == expected, "Unexpected installer")
    print("Verified signed OllamaSetup.exe", expected.stat().st_size, flush=True)
    subprocess.run([path, "/VERYSILENT", "/NORESTART"], check=True, timeout=420)
    require(runtime.find_ollama(), "Ollama executable missing after setup")


class Choices:
    def __init__(self, mode):
        self.mode = mode
        self.choices = ["none", "start", "download"]
        self.confirmations = ["Download the official", "Run the verified"]
        self.saw_progress = False
        self.interrupted = False
        self.requests = 0

    def choose(self, title, options, **kwargs):
        if self.choices:
            selection = self.choices.pop(0)
        elif title == "Local Ollama is not ready" and not self.confirmations:
            require(runtime.find_ollama(), "No installed Ollama")
            selection = "start"
        elif title == "Model not installed: qwen3:1.7b":
            selection = "download" if self.mode == "model" else "exit"
        else:
            raise RuntimeError("Unexpected recovery menu: " + title)
        require(selection in {item[0] for item in options}, "Unexpected menu")
        print(title, "->", selection, flush=True)
        return selection

    def confirm(self, action):
        require(action.startswith(self.confirmations.pop(0)), "Unexpected confirmation")
        return True

    def approve(self, action):
        require(self.mode == "model" and self.requests < 2, "Unexpected model pull")
        require(
            action.startswith("Ask local Ollama to download qwen3:1.7b from "),
            "Wrong model",
        )
        self.requests += 1
        return True

    def cancelled(self):
        if self.requests == 1 and self.saw_progress and not self.interrupted:
            self.interrupted = True
            return True
        return False

    def status_line(self, label, detail):
        if self.requests and label == "Downloading" and "%" in detail:
            self.saw_progress = True
        if label in ("Downloading", "Cancelled", "Starting", "Ready"):
            print(label, detail, flush=True)

    def onboarding(self, version, title, detail):
        print(version, title, flush=True)

    def error(self, detail):
        raise RuntimeError(detail)

    info = error


def main():
    mode = os.getenv("ACCEPTANCE")
    require(
        os.getenv("RUNNER_ENVIRONMENT") == "github-hosted"
        and os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.getenv("GITHUB_RUN_ATTEMPT") == "1"
        and os.name == "nt"
        and mode in ("runtime", "model")
        and config.DEFAULT_MODEL == "qwen3:1.7b",
        "Expected explicit disposable Windows test",
    )
    os.chdir(Path.home())
    require(
        not any(k.startswith("OLLAMA_") for k in os.environ), "Existing Ollama settings"
    )
    require(
        not Path(".ollama").exists() and not runtime.find_ollama(),
        "Existing installation",
    )
    require(runtime.probe_server().kind == "unreachable", "Occupied port")
    require(shutil.disk_usage(".").free > 9 * 1024**3, "Insufficient free space")
    ui = Choices(mode)
    verify = runtime._powershell_signature

    def report_signature(path):
        result = verify(path)
        print(
            "Windows signature:",
            result["Status"],
            "expected publisher:",
            result["Subject"].startswith("CN=Ollama Inc.,"),
            flush=True,
        )
        if not result.get("Status") or result["Status"].startswith("Unverifiable"):
            # Diagnostics only: never substitute another verification result.
            subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    (
                        "try { Get-AuthenticodeSignature -LiteralPath $env:CHECK_SIGNED -ErrorAction Stop | "
                        "Select-Object Status,StatusMessage | Format-List } "
                        "catch { Write-Output $_.FullyQualifiedErrorId; Write-Output $_.Exception.Message }"
                    ),
                ],
                env={**os.environ, "CHECK_SIGNED": str(path)},
                timeout=60,
                check=False,
            )
        return result

    with (
        patch.object(os, "startfile", install_verified),
        patch.object(runtime, "_powershell_signature", report_signature),
    ):
        outcome = startup.StartupCoordinator(ui).run()
    require(
        not ui.choices and not ui.confirmations and outcome.repo is None,
        "Setup skipped",
    )
    require(runtime.probe_server().ready, "Local only server required")
    if mode == "runtime":
        require(
            outcome.state == startup.MODEL_MISSING and not LocalModel.models(),
            "Expected empty catalog",
        )
        print("PASS: fresh Ollama, verified local-only server; declined model pull")
        return
    require(
        outcome.state == startup.READY and setup_state.setup_complete(),
        "Setup incomplete",
    )
    require(
        ui.interrupted and ui.requests == 2,
        "Expected cancellation followed by one resume",
    )
    require(LocalModel.models() == [config.DEFAULT_MODEL], "Unexpected catalog")
    require(runtime.stop_owned_runtime()[0], "Cannot stop an external runtime")
    require(runtime.probe_server().kind == "unreachable", "Server still listening")
    print(
        "PASS: fresh model, interrupted pull, retry, verification and owned stop",
        flush=True,
    )
    ui.choices = ["none"]
    ui.mode = "restart"
    with patch.object(ui, "choose", side_effect=["none"]) as menu:
        resumed = startup.StartupCoordinator(ui).run()
    require(
        menu.call_count == 1 and resumed.state == startup.READY,
        "Automatic restart failed",
    )
    reply = LocalModel(resumed.settings).chat(
        [{"role": "user", "content": "Write a Java program to add two numbers."}]
    )
    require(reply.text.strip() and not reply.calls, "Missing general chat result")
    exe = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "ForgeAI" / "forgeai.exe"
    subprocess.run([exe, "doctor", "--json"], check=True, timeout=45)
    require(runtime.stop_owned_runtime()[0], "Owned shutdown failed")
    print(
        "PASS: automatic restart, local-only inference and frozen doctor",
        len(reply.text),
    )


if __name__ == "__main__":
    main()
