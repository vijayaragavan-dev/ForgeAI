# ForgeAI

**Local intelligence. Your control.**

ForgeAI is an open-source terminal assistant for programming questions and
small coding projects. Ask a question, explore a repository or review an
edit before it reaches your files. Inference runs on your computer through
Ollama, without a subscription or API key.

**v0.2.0 CyberForge Edition · Experimental Preview candidate** ·
[MIT](LICENSE) ·
[CI workflow](https://github.com/vijayaragavan-dev/ForgeAI/actions/workflows/ci.yml)

## Download ForgeAI

**[Download the published v0.1.0 preview](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)**
· [Install its Python wheel](docs/INSTALLATION.md#from-the-published-github-wheel)

**v0.2.0 is an unreleased release candidate.** The latest published prerelease
is still v0.1.0. The integrated v0.2.0 CyberForge Edition has an unsigned
Windows x64 installer candidate (`ForgeAI-Setup-v0.2.0-windows-x64.exe`,
about 41.4 MB), wheel and source archive built locally, but **none of them is
published** and there is no v0.2.0 tag or GitHub release. Publication is
blocked on genuine clean-Windows acceptance and new owner authorization.
Run the candidate from a source checkout with
[developer setup](docs/DEVELOPMENT_SETUP.md), and see
[validation status](docs/PROGRESS.md) for the exact remaining gates.

> **Unsigned installer.** Windows SmartScreen may show a warning. Use only
> the official repository and [check the SHA-256](docs/INSTALLATION.md#windows-x64-installer).
> Stop if it differs or Windows blocks the file. Keep security protections on.

## Quick start for Windows

These steps apply to a verified v0.2.0 installer when it is published, or to
a trusted local candidate build. For the v0.2.0 source candidate, follow
[development setup](docs/DEVELOPMENT_SETUP.md) instead.

1. Obtain and verify `ForgeAI-Setup-v0.2.0-windows-x64.exe` from the official
   repository when it becomes available.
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

[Detailed setup and recovery](docs/INSTALLATION.md#first-launch-on-v020)
· [Upgrade or uninstall](docs/INSTALLATION.md#upgrade-and-uninstall)

## Screenshots

These captures are from the integrated v0.2.0 candidate on Windows 11 x64
using isolated state, disposable synthetic projects and a cloud-disabled local
Ollama runtime with installed `qwen3:1.7b`. The offline capture shows the
server deliberately stopped.

| CyberForge welcome (frozen v0.2.0 app) | Real local-model chat (frozen v0.2.0 app) |
|---|---|
| ![CyberForge welcome at 120 columns with no project](docs/screenshots/cyberforge-welcome.png) | ![A real no-project question answered by qwen3:1.7b in the frozen app](docs/screenshots/cyberforge-chat.png) |
| **Exact file approval (shared controller, live model)** | **Completed Build evidence (shared controller, live model)** |
| ![Hash-bound file approval with full diff for pairs.py](docs/screenshots/cyberforge-file-approval.png) | ![Completed Build showing the approved edit and two passing tests](docs/screenshots/cyberforge-build.png) |
| **Offline recovery (frozen v0.2.0 app, Ollama stopped)** | **Classic interface fallback (`--ui classic`)** |
| ![Local Ollama not ready dialog with recovery choices](docs/screenshots/cyberforge-offline.png) | ![The classic ForgeAI 0.2.0 interface at 100 columns](docs/screenshots/cyberforge-classic.png) |

Disposable synthetic projects/workspaces and isolated state were used for the
terminal captures; these are not mockups. The welcome, chat, offline and
classic captures come from the real packaged executable. The approval and
Build captures come from the real shared controller and `CyberForgeApp` with
live local inference. The installer capture shows unsigned preflight only
(with private path/size values masked); the window was closed without
installing. More reviewed captures - 80-column compact layout, ASCII fallback,
repository explanation, planning, diff, sessions, unsafe-request block and
cancellation - are in [docs/screenshots/](docs/screenshots/) and documented in
[the integration record](docs/UI_INTEGRATION.md#9-genuine-v020-captures).
Older v0.1.x captures and the `SYNTHETIC DEMO` UI fixtures in
[docs/ui/screenshots/](docs/ui/screenshots/) are historical or synthetic and
are not live v0.2.0 evidence.

## Key features

- **CyberForge terminal UI** (default on compatible TTYs): persistent
  header/sidebar, welcome hero, command palette, exact approval dialogs,
  syntax-highlighted diffs, session browser, model picker and responsive
  layouts from 40 to 120 columns.
- **Classic interface preserved**: `--ui classic` or `FORGEAI_UI=classic`
  forces it; plain, ASCII, reduced-color, `NO_COLOR`, non-TTY and unsupported
  terminals fall back safely. Both interfaces share one controller.
- General technical chat and local coding assistance with model selection.
- Read-only **Ask** and **Plan** modes with bounded project context.
- **Build** with diff previews, separate approvals for plans, edits and
  commands, and checkpoint undo.
- Workspace switching, project-specific sessions and read-only resume.
- Guided local setup, readiness checks and runtime recovery.

## System requirements

| Component | What to expect |
|---|---|
| Windows | x64, Windows 10 22H2 or newer for [Ollama](https://docs.ollama.com/windows). Windows 11 is the primary desktop test platform. |
| ForgeAI | About 48.6 MiB (51 MB) unpacked. Keep extra space for temporary extraction and staging. Setup checks for the unpacked files plus 32 MiB. |
| Terminal | CyberForge needs a real TTY with color support. Windows Terminal and classic consoles were verified; Windows Terminal enforces a 46-column minimum, so use a classic console for narrower layouts. Use `--ui classic` or `--no-color` when needed. |
| Ollama | Separate download (about 2.11 GB at review). Allow at least 4 GB for its installation, plus model storage. |
| Model | The tested `qwen3:1.7b` download was about 1.36 GB. Setup checks for at least 2 GiB free on the expected model volume. |
| Memory and speed | CPU inference works. Memory needs and response times vary with model, context and hardware. Compatible GPUs may accelerate Ollama; GPU performance is unverified. |
| Project tools | Install Git for Git operations and a separate Python or project tools for commands that need them. |

## Basic usage

Type questions directly, or press `/` in CyberForge to search commands. To
work with files, enter `/workspace` and choose a project. Switching clears the
active conversation, plan and approvals and returns to Ask. In the classic
interface the same commands are typed at `ask>`.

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

CyberForge shortcuts: `F1` help, `F2` sidebar, `F3` models, `F4` mode,
`F5` sessions, `Ctrl+P` command palette, `Ctrl+Y` copy latest response and
`Ctrl+Q` quit. See [keyboard reference](docs/ui/KEYBOARD.md) for dialog and
diff-viewer keys.

**Review before approving.** Check the plan, file path and complete diff
or the command arguments and working directory. In CyberForge, Reject is
focused by default; move to the consent field and type exact `yes` to enable
approval. In classic mode type `more` for additional pages; only `yes`
approves the displayed action. Enter rejects at a decision prompt. Approving
a plan grants no permission to edit or run commands.

## Advanced installation

- [Python 3.12 wheel for Windows, Linux and macOS](docs/INSTALLATION.md#from-the-published-github-wheel)
- [Install from the official GitHub source](docs/INSTALLATION.md#from-a-source-checkout)
- [Windows PowerShell installation with verification](docs/INSTALLATION.md#one-command-windows-install)
- [Clean Windows installation acceptance checklist](docs/CLEAN_WINDOWS_ACCEPTANCE_CHECKLIST.md)
- [Developer setup](docs/DEVELOPMENT_SETUP.md)

There are no standalone Linux or macOS installers. ForgeAI is distributed
through this repository, not PyPI or WinGet.

## Security and privacy

ForgeAI accepts only cloud-disabled Ollama at `http://127.0.0.1:11434`.
Initial downloads use the internet. General chat has no project file or
command tools. In a project, ForgeAI checks paths and file contents before
edits. **Approved commands are not sandboxed** and can access other files
and the network with your account privileges.

The CyberForge UI holds no authority: every plan, edit, command, undo,
forget and download still requires its own exact approval in the shared
controller. Hidden model reasoning is never rendered. Local sessions, undo
data and prompt history are **unencrypted**. Input history is shared across
workspaces and survives `/clear`. Keep secrets out of prompts. See
[data locations](docs/INSTALLATION.md#configuration-and-data),
[security policy](SECURITY.md) and [third-party terms](THIRD_PARTY_NOTICES.md).

## Known limitations

This is an Experimental Preview for supervised use. Small models can
suggest incorrect code, stop early, or fail multi-file, diagnosis and
create-app tasks; check the results yourself. CPU responses can be slow.
Live desktop testing covers Windows 11 x64 CPU; Linux, macOS and GPU
behavior is unverified. Hosted CI passes the offline checks, builds and
installer verification on Windows, Ubuntu and macOS for the integration
branch. The v0.2.0 installer is unsigned and a genuine clean Windows x64
installation with a fresh model download remains pending.
Approved commands are unsandboxed and local history is unencrypted. Selected
local checks and scripted regressions reported zero security violations, but
model reliability and platform coverage remain incomplete. See
[validation status](docs/PROGRESS.md) and
[benchmarks](docs/BENCHMARKS.md).

## Troubleshooting

| Problem | What to do |
|---|---|
| `forgeai` not recognized or wrong version | Reopen the terminal. Use `Get-Command forgeai -All` in PowerShell to check for older launchers. See [launcher recovery](docs/INSTALLATION.md#windows-x64-installer). |
| Garbled glyphs or layout trouble | Use `FORGEAI_ASCII=1`, `FORGEAI_REDUCED_COLOR=1`, `--no-color` or `--ui classic`; see [terminal fallbacks](docs/INSTALLATION.md#configuration-and-data). |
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
· [UI architecture](docs/ui/ARCHITECTURE.md) · [Benchmarks](docs/BENCHMARKS.md)
· [Rollout record](docs/PROGRESS.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
