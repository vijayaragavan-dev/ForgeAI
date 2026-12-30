# ForgeAI

**Local intelligence. Your control.**

ForgeAI is an open-source, local-first terminal coding assistant that helps you understand projects, review exact changes, and run approved commands with your own Ollama models.

[![CI](https://github.com/vijayaragavan-dev/ForgeAI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/vijayaragavan-dev/ForgeAI/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/vijayaragavan-dev/ForgeAI?include_prereleases&label=release&color=b87333)](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0)
[![License: MIT](https://img.shields.io/badge/license-MIT-b87333.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-b87333.svg)](pyproject.toml)
[![Windows x64](https://img.shields.io/badge/platform-Windows%20x64-b87333.svg)](docs/INSTALLATION.md#windows-x64-installer)

<p align="center">
  <a href="https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/ForgeAI-Setup-v0.2.0-windows-x64.exe">
    <img src="https://img.shields.io/badge/Download%20for%20Windows-v0.2.0%20CyberForge%20Edition-B87333?style=for-the-badge&logo=windows&logoColor=white" alt="Download ForgeAI v0.2.0 for Windows" height="48">
  </a>
</p>

<p align="center">
  <a href="https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0">Release notes</a> ·
  <a href="https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/SHA256SUMS.txt">SHA-256 checksums</a> ·
  <a href="https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md#windows-x64-installer">Installation guide</a>
  <br>
  Windows x64 installer · 41.4 MB · Unsigned experimental preview
</p>

![CyberForge terminal interface showing the welcome screen and workspace sidebar](docs/screenshots/cyberforge-welcome.png)

> **Experimental Preview — v0.2.0 CyberForge Edition.** This is a public prerelease for supervised testing, not a production-ready product. The Windows installer is unsigned, genuine clean Windows installation acceptance is still pending, and small local models can be inaccurate. [Release notes](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0) · [Known limitations](#known-limitations)

## Why ForgeAI?

- **Local-first by design.** Inference stays on your computer through a cloud-disabled Ollama server at `http://127.0.0.1:11434`. No subscription, API key or hosted inference account is required.
- **Review before anything changes.** Plans, file edits and commands are separate decisions. You see the exact path and diff or command arguments before approving.
- **A terminal interface built for focus.** CyberForge brings a copper-accented layout, clear status, command palette and review dialogs to the terminal, while preserving the classic interface as a fallback.
- **Project-aware when you want it.** Open a workspace for bounded project context in Ask, Plan and Build; stay in tool-free general chat when you don't need a project.
- **Open source and inspectable.** Original ForgeAI code is MIT licensed. The architecture keeps security and approvals in the shared controller, not in the UI.

## Key features

- **CyberForge terminal UI** — header, workspace sidebar, welcome view, command palette, exact approval dialogs, syntax-highlighted diff viewer, session browser, model picker and responsive layouts from 40 to 120 columns.
- **Classic fallback preserved** — `--ui classic` or `FORGEAI_UI=classic` selects the classic `ask>` interface. Plain, ASCII, reduced-color, `NO_COLOR`, non-TTY and unsupported terminals fall back safely.
- **Ask, Plan and Build** — read-only questions, reviewed plans, and Build workflows with separate approvals and checkpoint undo.
- **Project-aware coding** — bounded file context, workspace containment and Git diff previews for a chosen project folder.
- **Guided local setup** — detects local Ollama, offers consent-based official Ollama setup on Windows, verifies the local-only server and guides download of the default `qwen3:1.7b` model.
- **Sessions and recovery** — project-specific sessions, read-only resume, `/diff`, `/undo`, local runtime diagnostics and offline recovery choices without cloud fallback.
- **CPU-first** — works with CPU inference; optional GPU acceleration is provided by Ollama when compatible hardware is available (GPU performance is unverified).

## Quick installation

1. **[Download the Windows installer](https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/ForgeAI-Setup-v0.2.0-windows-x64.exe)** and the matching [`SHA256SUMS.txt`](https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/SHA256SUMS.txt).
2. **Double-click and install ForgeAI.** Use the normal per-user installer; no administrator access is required.
3. **Open a new terminal** (PowerShell or Command Prompt).
4. **Type `forgeai`** and press Enter.
5. **Complete guided Ollama and model setup.** Approve the official Ollama download/installation and the `qwen3:1.7b` model download, or choose an available installed model.
6. **Start using ForgeAI.** Ask a question or open a project workspace.

Ordinary Windows users do **not** need to install Python, uv, Git, OpenCode or development dependencies to run ForgeAI and chat. The installer bundles a private Python runtime. Initial Ollama and model downloads require internet access; after setup, local inference works offline.

> **Unsigned installer.** Windows SmartScreen may show a warning because the installer is not code-signed. Download only from this official repository, [verify the SHA-256](docs/INSTALLATION.md#windows-x64-installer), and stop if the file differs or is blocked. Keep Windows security protections enabled and do not bypass organizational policy.

## Hardware and software requirements

| Component | Requirement or expectation |
|---|---|
| Windows | 64-bit Windows 10 22H2 or newer. Windows 11 x64 is the primary tested desktop platform. |
| Disk for ForgeAI | Installer is 41.4 MB; unpacked app is about 48.6 MiB (51 MB). Setup checks for the unpacked files plus 32 MiB working space; allow extra space for temporary extraction. |
| Terminal | Windows Terminal or a classic console. CyberForge needs a real TTY with color support; Windows Terminal enforces a 46-column minimum, so use a classic console for narrower layouts or `--ui classic`/`--no-color`. |
| Ollama | Separate download; ForgeAI guides and verifies the official Windows installer after consent. Expect about 2.11 GB for the installer at review plus at least 4 GB installed and space for models. |
| Model | Default tested model `qwen3:1.7b` is about 1.36 GB. Setup checks for at least 2 GiB free on the expected model volume. |
| CPU / memory / GPU | CPU inference works; memory needs and response times vary by model, context and hardware. Compatible GPUs may accelerate Ollama through Ollama itself; GPU performance is unverified. |
| Additional project runtimes | ForgeAI's own runtime is bundled, but executing or testing user-created projects may require additional tools you install separately, such as Python 3.12+ for Python commands/tests or Git for `/diff`. These are not required to launch ForgeAI and chat. |
| Network | Internet is required for initial downloads (ForgeAI installer, Ollama and model weights). Local chat and supported project work can run offline after setup. |

## First-launch guided setup

1. **Choose a workspace or general chat.** From home, select **Continue without a project** for general chat, or **Open an existing project** / **Create a new project**. A normal project folder opens directly; general chat has no file or command tools.
2. **Connect to local Ollama.** ForgeAI checks for a cloud-disabled local server and reports **Local Ollama is not ready** with recovery choices if needed. On Windows you can approve the official Ollama download, verify its size, hash and Authenticode signature, install it, then return to ForgeAI.
3. **Choose or download the model.** ForgeAI reuses an installed compatible model. If the default `qwen3:1.7b` is missing, approve its download or select an existing local model. Declining leaves the model inventory unchanged.
4. **Start when Ready.** ForgeAI checks readiness before opening the composer. You can exit and resume setup later. See [first-launch and recovery details](docs/INSTALLATION.md#first-launch-on-v020).

ForgeAI accepts only local Ollama at `http://127.0.0.1:11434` with cloud disabled. It does not fall back to a cloud service.

## Example conversations and coding tasks

These are example requests you can type; actual answers depend on your local model and should be reviewed.

**General chat without a project**

```text
Explain the difference between a list and a tuple in Python.
Write a small Java example of an interface and an implementing class.
```

**Project-aware work**

```text
/workspace
/ask Explain what src/parser.py does and where errors are handled.
/ask Which tests cover the CSV loader?
/plan Add validation for blank rows in the CSV loader and propose tests.
/build Fix the failing test in tests/test_calc.py and run the tests.
```

**Reviewing changes**

```text
/diff
/sessions
/resume <session-id>
/undo <checkpoint-id>
```

In Build mode, approving a plan does not approve any edit or command. Each edit shows its exact path and diff, and each command shows its arguments and working directory. See [commands and shortcuts](#commands-and-keyboard-shortcuts).

## Ask, Plan and Build

| Mode | Purpose | Project access | What you approve |
|---|---|---|---|
| **Ask** | Explain code, answer questions, inspect context | Read-only project context (or general chat with no project) | Nothing executes; no edits or commands |
| **Plan** | Turn a task into a reviewed plan | Read-only context; investigates relevant files | Plan only before moving to Build |
| **Build** | Implement changes and verify them | Project workspace | Plan, then each file edit and each command separately |

Switching workspace clears the active conversation, plan and approvals and returns to Ask. In CyberForge, approval dialogs focus **Reject** by default; move to the consent field and type exact lowercase `yes` to enable approval. Approval is single-use and plan approval never authorizes a later edit or command.

## Commands and keyboard shortcuts

Type questions directly, or type `/` in an empty CyberForge composer to open the command palette. In the classic interface, type the same slash commands at `ask>`.

| Command | Action |
|---|---|
| `/workspace` · `/workspace none` | Choose a project workspace or return to general chat |
| `/ask <question>` | Answer a question with read-only project context |
| `/plan <task>` | Propose a reviewed plan without editing files |
| `/build <task>` | Review a plan, then approve each edit and command |
| `/model` | Choose an installed local model |
| `/doctor` | Diagnose local readiness, endpoint and workspace |
| `/diff` | Show Git changes in the workspace (requires Git) |
| `/undo <id>` | Reverse an unchanged agent edit (Build) |
| `/sessions` · `/resume <id>` | List project sessions or reopen one read-only in Ask |
| `/clear` · `/help` · `/exit` | Clear active context, show all commands or exit |

| Keyboard shortcut | Action |
|---|---|
| `Enter` | Send the prompt |
| `Ctrl+J` | Insert a newline in the composer |
| `Tab` | Accept slash-command completion or move focus |
| `F1` · `F2` · `F3` | Help · toggle sidebar · model picker in CyberForge |
| `F4` · `F5` | Cycle Ask → Plan → Build · session browser in CyberForge |
| `Ctrl+P` | Open CyberForge command palette from the main screen |
| `Ctrl+Y` | Copy latest response (terminal OSC 52 support required) |
| `Ctrl+Q` | Quit CyberForge cleanly |
| `Ctrl+C` | Cancel current work or close dialogs |
| `Ctrl+D` | Exit at an empty prompt in the classic interface |

For dialog keys, diff viewer controls and classic-interface shortcuts, see the [keyboard reference](docs/ui/KEYBOARD.md) and [basic usage](docs/INSTALLATION.md#first-launch-on-v020).

## Screenshots

Genuine v0.2.0 captures from Windows 11 x64 using isolated state, disposable synthetic projects and cloud-disabled local `qwen3:1.7b`. Captures labelled frozen come from the packaged app; live-harness captures come from the real shared controller and CyberForge renderer with live local inference. They are not mockups.

| CyberForge welcome (frozen v0.2.0 app) | Real local-model chat (frozen v0.2.0 app) |
|---|---|
| ![CyberForge welcome at 120 columns with no project](docs/screenshots/cyberforge-welcome.png) | ![No-project question answered by qwen3:1.7b](docs/screenshots/cyberforge-chat.png) |
| **Plan (shared controller, live model)** | **Exact file approval with full diff (live model)** |
| ![Three-step dependency plan in CyberForge](docs/screenshots/cyberforge-plan.png) | ![Hash-bound file approval with full diff](docs/screenshots/cyberforge-file-approval.png) |
| **Completed Build with passing tests (live model)** | **Generated diff viewer (live model)** |
| ![Completed Build showing approved edit and two passing tests](docs/screenshots/cyberforge-build.png) | ![Verified diff of the approved edit](docs/screenshots/cyberforge-diff.png) |
| **Session browser (live model)** | **Offline recovery (Ollama stopped)** |
| ![Genuine session browser and read-only restore](docs/screenshots/cyberforge-sessions.png) | ![Local Ollama not ready dialog with local recovery choices](docs/screenshots/cyberforge-offline.png) |
| **Classic interface fallback** | **80-column compact layout** |
| ![Classic ForgeAI 0.2.0 interface at 100 columns](docs/screenshots/cyberforge-classic.png) | ![CyberForge compact layout at 80 columns](docs/screenshots/cyberforge-compact.png) |

More reviewed captures, including repository explanation, ASCII fallback, plan approval, blocked unsafe request and cancellation, are in [docs/screenshots/](docs/screenshots/) with provenance in [UI integration](docs/UI_INTEGRATION.md#9-genuine-v020-captures). The twelve captures in [docs/ui/screenshots/](docs/ui/screenshots/) are synthetic demo fixtures and are not live v0.2.0 evidence. The installer capture shows unsigned preflight with private paths and sizes masked; it was closed without installing.

## Supported local models

- **Tested default:** `qwen3:1.7b` through local Ollama (about 1.36 GB). Guided setup downloads only this tag and asks for your approval first.
- **Other installed models:** You can choose another model already installed in local Ollama with `/model` or `--model`. Capabilities vary; only models with suitable native tool support can attempt Build, and chat-only models can answer questions without editing files.
- **Licensing is separate:** ForgeAI's MIT license does not cover models. The tested `qwen3:1.7b` variant was reported as Apache-2.0; other tags may use different terms (for example, `qwen2.5-coder:3b` uses the noncommercial Qwen Research License). Check `ollama show --license <model>` before downloading or using a model.
- **Research-only models:** GPT-OSS research models are visibly labelled and cannot be selected as the production assistant in the UI. ForgeAI does not bundle or automatically download any model weights.

## Privacy and security

- **Local-only inference.** ForgeAI accepts only cloud-disabled Ollama at `http://127.0.0.1:11434`. Prompts, code and responses are not sent to a hosted ForgeAI service. Ollama itself is a separate product with its own terms.
- **Consent and integrity checks.** Initial Ollama setup verifies the official package size, SHA-256 and Windows Authenticode signature/publisher. Installing or launching requires explicit consent. ForgeAI never downloads substitute models without approval.
- **Approved commands are not sandboxed.** Approved commands and tests run with your Windows account privileges and can read other files and access the network. Review the exact arguments and working directory; cancel or reject anything unexpected.
- **Local data is unencrypted.** Session history, undo snapshots, logs and prompt history are stored unencrypted in your user profile. Prompt history is shared across workspaces and survives `/clear`. Keep secrets out of prompts and projects, and clear history you do not want to retain.
- **Verify downloads.** Check the SHA-256 of the installer against `SHA256SUMS.txt` or the [release notes](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0). A checksum confirms the expected build but does not replace code signing; never disable security software to run it.
- **Report vulnerabilities privately.** Use [GitHub private vulnerability reporting](https://github.com/vijayaragavan-dev/ForgeAI/security/advisories/new), not a public issue with exploit details or secrets. See [SECURITY.md](SECURITY.md) and [data locations](docs/INSTALLATION.md#configuration-and-data).

## Architecture overview

```text
CyberForge (Textual)  or  Classic UI (prompt-toolkit)
                      │  events, explicit approvals
                      ▼
          Shared interactive controller
     ┌────────────┬───────────────┬──────────────┐
     │ Workspace  │ Bounded       │ Tool registry│
     │ containment│ project context│ + approvals  │
     └────────────┴───────────────┴──────┬───────┘
                                        │  HTTP loopback only
                                        ▼
                           Cloud-disabled local Ollama
                              127.0.0.1:11434
     Local storage: SQLite sessions, prompt history, undo checkpoints
```

Both interfaces share one controller and event model. The UI can display events and collect explicit input, but it cannot approve actions or bypass path containment, stale-hash checks, command review, protected tests or read-only Ask/Plan rules. See [design contract](docs/DESIGN.md), [UI integration contract](docs/UI_INTEGRATION.md) and [CyberForge architecture](docs/ui/ARCHITECTURE.md).

## Developer installation

For contributors and source checkouts only. This is separate from the normal Windows installer; you do **not** need these tools to install ForgeAI as a Windows user.

Prerequisites: 64-bit Python 3.12, [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. Ollama is optional for offline checks and required for live inference. In a OneDrive checkout, set `UV_PROJECT_ENVIRONMENT` to an external per-checkout path before running uv, as described in [development setup](docs/DEVELOPMENT_SETUP.md#2-one-environment-per-checkout).

```sh
git clone https://github.com/vijayaragavan-dev/ForgeAI.git
cd ForgeAI
uv sync --locked
uv run --locked forgeai --help
uv run --locked forgeai
uv run --locked forgeai --ui classic
```

Offline verification commands:

```sh
uv lock --check
uv run --locked pytest -q --cov=forgeai --cov-fail-under=80
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python scripts/benchmark.py
uv run --locked python scripts/evaluate.py
uv run --locked python scripts/verify_release.py
```

See [development setup](docs/DEVELOPMENT_SETUP.md) for local Ollama configuration, live checks and Windows packaging, and [installation guide](docs/INSTALLATION.md) for wheel/source installation options.

## Troubleshooting

| Problem | What to do |
|---|---|
| `forgeai` not recognized or wrong version | Open a fresh terminal after installing. Run `Get-Command forgeai -All` in PowerShell to spot older launchers; verify `forgeai --version` reports `0.2.0`. See [launcher recovery](docs/INSTALLATION.md#windows-x64-installer). |
| Garbled symbols or layout trouble | Try `FORGEAI_ASCII=1`, `FORGEAI_REDUCED_COLOR=1`, `--no-color` or `--ui classic`. Use a classic console for widths below 46 columns. |
| Ollama unavailable | Choose **Start local Ollama** in ForgeAI. If your own tray app has cloud enabled, quit it first; leave unrelated services alone. |
| Model download interrupted | Check connectivity and free space on the model drive, then retry the same tag. ForgeAI verifies readiness before chat. |
| Invalid workspace | Choose a dedicated local project folder outside ForgeAI's private state, or use `/workspace none` for general chat. |
| SmartScreen or checksum warning | Stop and check the source, SHA-256 and your organization's security policy. Do not disable security software. |
| Upgrade error 5 or 32 | Close ForgeAI and any identified process using that installation, then retry from a fresh terminal/folder. |

More help: [full installation, recovery and removal guide](docs/INSTALLATION.md) · [clean Windows acceptance checklist](docs/CLEAN_WINDOWS_ACCEPTANCE_CHECKLIST.md).

## Known limitations

- **Experimental Preview:** v0.2.0 is a public prerelease, not production-ready software. Use it for supervised testing and keep backups of important work.
- **Unsigned Windows installer:** The installer has no code signature and Windows SmartScreen may warn. Verify the SHA-256 and download only from the official repository; never disable security protections.
- **Genuine clean Windows interactive acceptance is pending:** Local packaging checks, hosted CI, frozen-app terminal checks, live local-model checks with isolated state and simulated lifecycle tests passed, but a complete fresh install and guided setup with a fresh model download on a genuinely clean Windows x64 machine has not yet been completed. Reports from testers are welcome.
- **Variable small-model reasoning and coding accuracy:** Small local models can propose incorrect code, stop early, omit steps or fail multi-file, diagnosis and create-app tasks. Check every plan, diff, command and test result yourself.
- **Approved commands are not sandboxed:** Commands run with your account privileges and can access other files and the network. Cancellation and timeouts stop active work where possible but do not undo writes or process effects already applied.
- **Local history is unencrypted:** Session history, undo checkpoints, logs and prompt history are unencrypted. Prompt history is shared across workspaces and survives `/clear`; terminal scrollback is not erased. Keep secrets out of prompts.
- **Linux and macOS live behavior remains unverified:** Hosted CI covers offline checks on Ubuntu and macOS, but live interactive use and local inference have been exercised only on Windows 11 x64 CPU.
- **GPU performance is unverified:** Ollama may accelerate compatible GPUs, but this project has not validated GPU live behavior.
- **Internet required for initial setup:** Initial ForgeAI, Ollama and model downloads need internet access. Linux/macOS have no standalone installers and no PyPI or WinGet package is published.

See [validation status](docs/PROGRESS.md), [benchmarks](docs/BENCHMARKS.md) and the [release notes](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0) for evidence and scope.

## Contributing

Contributions are welcome under the [MIT License](LICENSE). Keep changes small, offline-testable and consistent with the security contract.

- Read [CONTRIBUTING.md](CONTRIBUTING.md) and [developer setup](docs/DEVELOPMENT_SETUP.md).
- Check [how to report bugs](https://github.com/vijayaragavan-dev/ForgeAI/issues) and report security issues privately via [GitHub advisories](https://github.com/vijayaragavan-dev/ForgeAI/security/advisories/new).
- Do not commit private paths, credentials, model weights, local logs, `dist/` outputs or generated environments.
- Update tests, [CHANGELOG.md](CHANGELOG.md) and relevant docs with behavior changes.

## License

[ForgeAI original code](LICENSE) is licensed under the [MIT License](LICENSE), Copyright (c) 2026 Vijayaragavan.

Third-party dependencies retain their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Ollama, model weights and model licenses are separate and are not distributed with ForgeAI. The previous [ForgeAI v0.1.0 — Experimental Preview](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0) remains available.
