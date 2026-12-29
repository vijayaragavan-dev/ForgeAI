# ForgeAI

**Local intelligence. Your control.**

ForgeAI is an open-source terminal assistant for programming questions and
small coding projects. Ask a question, explore a repository or review an
edit before it reaches your files. Inference runs on your computer through
Ollama, without a subscription or API key.

**v0.2.0 engine candidate · Experimental Preview** · [MIT](LICENSE) ·
[CI results by platform](https://github.com/vijayaragavan-dev/ForgeAI/actions/workflows/ci.yml)

## Download ForgeAI

**[Download the published v0.1.0 preview](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)**
· [Install its Python wheel](docs/INSTALLATION.md#from-the-published-github-wheel)

**v0.2.0 is a source/engine candidate only.** There is no v0.2.0 installer,
wheel, tag or GitHub release. Run it from a source checkout with
[developer setup](docs/DEVELOPMENT_SETUP.md).

**Windows x64 installer · v0.1.1 · 39.7 MB** (unsigned candidate).
The v0.1.1 installer is awaiting clean Windows validation and is not available
on GitHub yet. The Windows instructions below apply to that v0.1.1 candidate.
The published v0.1.0 preview requires Python and manual Ollama setup.

<!-- Activate after the prerelease and asset are publicly verified:
**[Download the Windows x64 Installer](https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.1/ForgeAI-Setup-v0.1.1-windows-x64.exe)**
· [Release notes, SHA-256 and other files](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.1)
-->

> **Unsigned installer.** Windows SmartScreen may show a warning. Use only
> the official download and [check its SHA-256](docs/INSTALLATION.md#windows-x64-installer).
> Stop if it differs or Windows blocks the file. Keep security protections on.

## Quick start for Windows

These steps target the unreleased **v0.1.1** Windows installer candidate. For
the v0.2.0 source candidate, build and run from a source checkout as described
in [development setup](docs/DEVELOPMENT_SETUP.md).

1. Download and verify `ForgeAI-Setup-v0.1.1-windows-x64.exe` when available.
2. Open it, review the installation folder and click **Install ForgeAI**.
3. When installation finishes, open a **new** PowerShell or Command Prompt.
4. Run:

   ```text
   forgeai
   ```

5. Follow the setup prompts. When you see **Ready**, ask a question.
   Try **Write a Java program to add two numbers.**

The installer includes a private Python runtime. You don't need to install
Python, pip, uv or Git to start chatting. Ollama and the model are separate.
Installing them for the first time needs your consent, internet access and
additional disk space.

## First-time setup

- **Choose a workspace.** From home, select **Continue without a project**
  for general chat. No folder is needed. You can also open or create a
  project. Starting in an eligible project folder opens it directly.
- **Connect to Ollama.** ForgeAI checks for a local-only server. Choose
  **Start local Ollama** if prompted. On Windows, if Ollama is missing,
  you can approve the official download and then its installation. Finish
  the installer and return to ForgeAI. After setup, ForgeAI can restart a
  verified Windows runtime when the local port is free.
- **Choose a model.** ForgeAI reuses an installed model. If the default
  `qwen3:1.7b` is missing, approve its download or select an available model.
  You can exit and run ForgeAI again to continue setup.

[Detailed setup and recovery](docs/INSTALLATION.md#first-launch-on-v011)
· [Upgrade or uninstall](docs/INSTALLATION.md#upgrade-and-uninstall)

## Screenshots

| Windows installer | First launch and workspace selection |
|---|---|
| ![Installer destination, disk check and shortcut choices](docs/screenshots/installer.png) | ![Continue without a project, open a folder or create one](docs/screenshots/workspace.png) |
| **Local runtime setup** | **Main terminal** |
| ![Local Ollama recovery options](docs/screenshots/recovery.png) | ![Ready terminal with the selected model](docs/screenshots/ready.png) |
| **No-project chat** | **Build review** |
| ![Local answer with file and command tools disabled](docs/screenshots/chat.png) | ![Plan approval and separate file creation diff](docs/screenshots/approval.png) |

Windows captures with private details masked. The recovery menu used a
simulated unavailable server. Chat used a real local model. The Build
example is from v0.1.0. Click an image to enlarge it.

## Key features

- General technical chat and local coding assistance with model selection.
- Read-only **Ask** and **Plan** modes with bounded project context.
- **Build** with syntax highlighting, diff previews, separate approvals
  for edits and commands, and checkpoint undo.
- Workspace switching, project-specific sessions and read-only resume.
- Guided local setup, readiness checks and runtime recovery.

## System requirements

| Component | What to expect |
|---|---|
| Windows | x64, Windows 10 22H2 or newer for [Ollama](https://docs.ollama.com/windows). Windows 11 is the primary desktop test platform. |
| ForgeAI | About 49.3 MB installed. Keep extra space for temporary extraction and staging. Setup checks for the unpacked files plus 32 MiB. |
| Ollama | Separate download (about 2.11 GB at review). Allow at least 4 GB for its installation, plus model storage. |
| Model | The tested `qwen3:1.7b` download was about 1.36 GB. Setup checks for at least 2 GiB free on the expected model volume. |
| Memory and speed | CPU inference works. Memory needs and response times vary with model, context and hardware. Compatible GPUs may accelerate Ollama; GPU performance is unverified. |
| Project tools | Install Git for Git operations and a separate Python or project tools for commands that need them. |

## Basic usage

Type questions directly at `ask>`. To work with files, enter `/workspace`
and choose a project. Switching clears the active conversation, plan and
approvals and returns to Ask.

| Command or key | Action |
|---|---|
| `/workspace` · `/workspace none` | Choose a project or return to general chat |
| `/ask Explain this project` | Read relevant files and answer |
| `/plan Add tests for the parser` | Propose steps without editing |
| `/build Fix add in calc.py and run the tests` | Review a plan, then each proposed change and command |
| `/model` · `/doctor` | Choose an installed model or diagnose readiness |
| `/diff` · `/undo ID` | Review Git changes or a checkpoint reversal in Build |
| `/sessions` · `/resume ID` | List project sessions or reopen a summary in Ask |
| `/clear` · `/help` · `/exit` | Clear active context, see all commands or quit |
| Enter · Ctrl+J · Tab | Send, insert a newline or complete a command |
| Ctrl+C · Ctrl+D | Interrupt work or exit at an empty prompt |

**Review before approving.** Check the plan, file path and complete diff
or the command arguments and working directory. Type `more` for additional
pages. Only `yes` approves the displayed action. At a decision prompt,
Enter rejects. Approving a plan grants no permission to edit or run commands.

## Advanced installation

- [Python 3.12 wheel for Windows, Linux and macOS](docs/INSTALLATION.md#from-the-published-github-wheel)
- [Install from the official GitHub source](docs/INSTALLATION.md#from-a-source-checkout)
- [Windows PowerShell installation with verification](docs/INSTALLATION.md#one-command-windows-install)
- [Developer setup](docs/DEVELOPMENT_SETUP.md)

There are no standalone Linux or macOS installers. ForgeAI is distributed
through this repository, not PyPI or WinGet.

## Security and privacy

ForgeAI accepts only cloud-disabled Ollama at `http://127.0.0.1:11434`.
Initial downloads use the internet. General chat has no project file or
command tools. In a project, ForgeAI checks paths and file contents before
edits. **Approved commands are not sandboxed** and can access other files
and the network with your account privileges.

Local sessions, undo data and prompt history are **unencrypted**. Input
history is shared across workspaces and survives `/clear`. Keep secrets
out of prompts. See [data locations](docs/INSTALLATION.md#configuration-and-data),
[security policy](SECURITY.md) and [third-party terms](THIRD_PARTY_NOTICES.md).

## Known limitations

This is an Experimental Preview for supervised use. Small models can
suggest incorrect code, stop early, or fail multi-file, diagnosis and
create-app tasks; check the results yourself. CPU responses can be slow.
Live desktop testing covers Windows; Linux and macOS have automated checks
only. A hosted installer test does not establish clean interactive desktop
behavior. Selected local checks and scripted regressions reported zero
security violations, but model reliability and platform coverage remain
incomplete. See [validation status](docs/PROGRESS.md).

## Troubleshooting

| Problem | What to do |
|---|---|
| `forgeai` not recognized or wrong version | Reopen the terminal. Use `Get-Command forgeai -All` in PowerShell to check for older launchers. See [launcher recovery](docs/INSTALLATION.md#windows-x64-installer). |
| Ollama unavailable | Choose **Start local Ollama**. If your own tray app has cloud enabled, quit it first. Leave unrelated services alone. |
| Model download interrupted | Check connectivity and free space on the model drive, then retry the same tag. |
| Invalid workspace | Select a dedicated local project folder outside private state, or use `/workspace none`. |
| SmartScreen or checksum warning | Stop and check the source, hash and local security policy. |
| Upgrade error 5 or 32 | Close ForgeAI and any identified process using that installation, then retry from another folder. |

[Full installation, recovery and removal guide](docs/INSTALLATION.md)

## Development and contribution

[Source](https://github.com/vijayaragavan-dev/ForgeAI) · [Setup](docs/DEVELOPMENT_SETUP.md)
· [Contributing](CONTRIBUTING.md) · [Issues](https://github.com/vijayaragavan-dev/ForgeAI/issues)
· [Report a vulnerability privately](https://github.com/vijayaragavan-dev/ForgeAI/security/advisories/new)
· [Architecture](docs/DESIGN.md) · [UI integration contract](docs/UI_INTEGRATION.md)
· [Benchmarks](docs/BENCHMARKS.md) · [Roadmap](docs/PROGRESS.md#roadmap)
· [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
