# Install ForgeAI — Experimental Preview

**v0.2.0 — CyberForge Edition** is published as an Experimental Preview
GitHub prerelease: [release notes and downloads](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0).
It includes an unsigned Windows x64 installer, wheel, source archive and
`SHA256SUMS.txt`. Genuine clean Windows interactive acceptance remains
pending, so use it for supervised testing only. The earlier
[v0.1.0 prerelease](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)
remains available. Use only the official repository and verified files.
There is no ForgeAI PyPI or WinGet release.

The Windows installer bundles CyberForge as the default on compatible real
TTYs and keeps the classic interface via `--ui classic`. It needs no separate
Python, uv, Git, OpenCode or development dependency installation to launch
and chat; project commands and tests may need optional tools you install
separately. Do not expect the superseded v0.1.1 installer to install v0.2.0.
For validation on a clean computer, use the
[clean Windows installation acceptance checklist](CLEAN_WINDOWS_ACCEPTANCE_CHECKLIST.md).

## Windows x64 installer

1. Get `ForgeAI-Setup-v0.2.0-windows-x64.exe` (41,398,476 bytes, about
   41.4 MB) and `SHA256SUMS.txt` from the same
   [official v0.2.0 release](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0)
   (direct asset:
   <https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/ForgeAI-Setup-v0.2.0-windows-x64.exe>).
   In the download folder run:

   ```powershell
   Get-FileHash -Algorithm SHA256 -LiteralPath .\ForgeAI-Setup-v0.2.0-windows-x64.exe
   ```

   Compare **all 64 hexadecimal characters** with the installer's trusted
   SHA-256 shown in `SHA256SUMS.txt` and the release notes:
   `6bf2530f40f8ee4df52a91a7290fc53e984edad3a32512318f1435ac0fc498f7`.
   Stop if the file, digest or release is missing, ambiguous or different.
   This is an **unsigned** preview; a checksum alone cannot authenticate a
   publisher. SmartScreen or organization policy may block the file. Do not
   disable protections, unblock by script, elevate or bypass policy.
2. Review the [runtime terms](../THIRD_PARTY_NOTICES.md#windows-native-components)
   before installing. Open the verified installer. Check the version, location,
   free space and any existing launcher. Keep the default folder or choose
   a dedicated local folder outside projects, private data and system
   locations. Spaces and Unicode are supported. Do not use the home folder,
   a drive root, network share or linked folder. The preflight checks for
   the unpacked app plus 32 MiB of working space; allow additional space for
   temporary extraction, Ollama and models.
3. Choose whether to create a Start Menu shortcut and launch after setup.
   Click **Install ForgeAI**. The installer stages files next to the target,
   registers an uninstaller in your account and places the app folder at
   the front of your **user** PATH. It does not edit the machine PATH.
   Cancel during copying to discard staging. If setup fails, read the
   reported status, inspect any remaining backup and retry after resolving
   the cause. Recovery from OS or power failures is best effort.
4. Open **ForgeAI** from Start or a **new** terminal. Run `forgeai --version`
   (expected `0.2.0`), then `forgeai`. If the launcher isn't found, try
   `& "$env:LOCALAPPDATA\Programs\ForgeAI\forgeai.exe"` for the default install.

![v0.2.0 installer upgrade preflight with private values masked](screenshots/installer-v0.2.0.png)

The installer capture above shows the genuine v0.2.0 unsigned preflight with a
registered v0.1.1 installation present; private path and size details are
masked. The earlier v0.1.x capture remains at `installer.png` for history.
Local packaging checks verified the embedded payload and a simulated Windows
lifecycle, but not a genuine clean Windows installation. The published
v0.2.0 prerelease is therefore experimental and still awaits genuine clean
Windows x64 interactive acceptance.

### One-command Windows install

Paste the following **single PowerShell command** as a normal user. Read it
first. It trusts the official repository's release metadata over HTTPS and
checks the exact uploaded asset, URL, size and GitHub SHA-256 digest. It does
not execute downloaded script text. It asks before downloading the binary and
again before opening the installer.

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $repo = 'vijayaragavan-dev/ForgeAI'
    $tag = 'v0.2.0'
    $name = "ForgeAI-Setup-$tag-windows-x64.exe"
    $url = "https://github.com/$repo/releases/download/$tag/$name"
    $r = Invoke-RestMethod -UseBasicParsing -MaximumRedirection 0 -TimeoutSec 30 -Uri "https://api.github.com/repos/$repo/releases/tags/$tag"
    $a = @($r.assets | Where-Object { $_.name -ceq $name })
    if ($r.tag_name -cne $tag -or $r.draft -ne $false -or $a.Count -ne 1) { throw 'Release or asset unavailable' }
    $asset = $a[0]
    if ($asset.state -cne 'uploaded' -or $asset.browser_download_url -cne $url -or $asset.size -le 0 -or $asset.digest -cnotmatch '^sha256:[0-9a-f]{64}$') { throw 'Untrusted asset metadata' }
    if ((Read-Host "Download unsigned $name ($($asset.size) bytes) from GitHub? Type yes") -cne 'yes') { return }
    $dir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
    $file = Join-Path $dir.FullName $name
    try {
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 -Uri $url -OutFile $file
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()
        if ((Get-Item -LiteralPath $file).Length -ne $asset.size -or "sha256:$hash" -cne $asset.digest) { throw 'Installer integrity check failed' }
        if ((Read-Host "SHA-256 $hash verified. Open the unsigned installer? Type yes") -ceq 'yes') {
            Start-Process -FilePath $file -Wait
        }
    } finally {
        if (Test-Path -LiteralPath $file -PathType Leaf) { Remove-Item -LiteralPath $file }
        Remove-Item -LiteralPath $dir.FullName -ErrorAction SilentlyContinue
    }
}
```

If the API is unavailable or rate limited, stop and use the manual
verification steps with a trusted checksum. The command changes no execution
policy. The installer still presents its normal choices.

## First launch on v0.2.0

On a compatible real terminal, `forgeai` opens the **CyberForge** interface:
a header and sidebar show workspace, model and readiness; the composer accepts
multiline input (`Ctrl+J`); `F1` help, `F2` sidebar, `F3` models, `F4` mode,
`F5` sessions, `Ctrl+P` command palette and `Ctrl+Q` quit. Use `--ui classic`
or set `FORGEAI_UI=classic` for the classic `ask>` interface. An explicit
`--ui` value other than `cyberforge` or `classic` exits with code 2.

From home, choose **Continue without a project**, **Open an existing
project**, **Create a new project** or **Exit**. Recent projects appear only
when valid. A normal project directory opens directly. Use `/workspace` to
choose again, including the current directory when allowed.

![CyberForge welcome at 120 columns with no project](screenshots/cyberforge-welcome.png)

- `forgeai --workspace none` starts general chat. Ask for explanations or code
  examples without giving file or command access. Plan, Build, project
  sessions, Git, edits and undo require a project.
- `forgeai --workspace "D:\Projects\Example app"` selects an existing folder.
  Inside ForgeAI use `/workspace D:\Projects\Example app` (without shell
  quotes), `/workspace` for the menu or `/workspace none` for chat. Relative
  paths start at the launch directory. New folders need an existing parent
  and your confirmation. Use a dedicated local project, including an ordinary
  folder under a redirected Desktop. Keep OneDrive files available locally.
  Links, junctions and reparse points can be refused.
- Switching returns to Ask and clears active context, plans and approvals.
  Each project's saved sessions and checkpoints remain scoped to it.
- ForgeAI checks **local Ollama and the selected model** before entering the
  composer. It records completion only on readiness and checks again next time.
  Exit or cancel to resume setup later.

### If Ollama isn't ready

![CyberForge local Ollama not ready dialog](screenshots/cyberforge-offline.png)

After setup, if nothing is listening, ForgeAI tries once to start an
officially signed Windows Ollama executable with local-only settings.
Choose **Start local Ollama** to reuse or start a local-only engine, **Retry
check** after correcting a problem, **Diagnostics** to inspect readiness,
or **Exit**. A conflicting listener, enabled cloud or missing status support
must be addressed before continuing. ForgeAI never stops another server.
An app-started server may remain available after the terminal exits.

If Ollama isn't installed, ForgeAI offers the [official download page](https://ollama.com/download).
On Windows you can approve downloading `OllamaSetup.exe` to the private runtime
folder. Allow space for both the download (about 2.11 GB at review) and
[Ollama itself](https://docs.ollama.com/windows) (at least 4 GB), plus
models. ForgeAI compares the download with the official GitHub release
size and SHA-256 and checks its Windows Authenticode signature and publisher.
If these checks fail, retry later or use the official download page. Never
run a rejected file.

The separate **Run** confirmation also creates `%USERPROFILE%\.ollama\server.json`
with `disable_ollama_cloud` set to `true` **only if that file is missing**.
This affects Ollama for your Windows account and remains if you cancel the
Ollama installer. Existing settings are preserved. Finish the official
installer, return to ForgeAI and choose **Start local Ollama**. If your own
Ollama tray app has cloud enabled, quit it and choose **Start local Ollama**
again. A managed server uses local-only settings for that process. No manual
environment setup is needed for this route. Do not close someone else's server.

### If the selected model is missing

Choose an already installed model for the session, retry, exit or approve
the displayed tag's download from Ollama's registry. Check its license,
internet access, storage location and available space. The default
`qwen3:1.7b` was about 1.36 GB; a 2 GiB free-space check is a floor, not a
guarantee for other tags. Progress comes from Ollama and can refer to one
layer. Some steps report only a status. Ctrl+C interrupts the request.
The server may retain partial data. Check installed models and retry; ForgeAI
verifies the result before chat and never removes models or fetches a substitute.
The frozen v0.2.0 application was verified to decline an unapproved model
download on Enter without changing model inventory or writing `setup.json`.

![No-project question answered by qwen3:1.7b in the frozen app](screenshots/cyberforge-chat.png)

The captures above are genuine Windows 11 captures of the v0.2.0 release
with isolated state and disposable synthetic projects. The welcome, chat and
offline-recovery screens come from the frozen unsigned v0.2.0 executable. The
offline screen used a controlled unavailable-server state; chat used the real
installed local model. Older v0.1.x captures (`workspace`, `recovery`, `ollama`,
`model`, `ready`, `chat`, `installer`) remain in `docs/screenshots/` for
history and do not establish clean installation or fresh model pull evidence.

## From the published GitHub wheel

For this route use **64-bit Python 3.12** and
[uv](https://docs.astral.sh/uv/getting-started/installation/). This is a
separate path from the Windows installer; it is not a PyPI package. Download
`forgeai-0.2.0-py3-none-any.whl` (223,526 bytes) and `SHA256SUMS.txt` from
the [v0.2.0 prerelease](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0).
Compare the **entire** SHA-256 with the wheel line in `SHA256SUMS.txt` (or
the published checksum
`467dead272602c2cb61276cca4263d903c650d3e25240b111b9f5453a5ece751`) and stop
if it differs. Linux and macOS live Ollama behavior is unverified; Windows
11 x64 is the tested live platform.

Windows PowerShell:

```powershell
Invoke-WebRequest -Uri https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/forgeai-0.2.0-py3-none-any.whl -OutFile .\forgeai-0.2.0-py3-none-any.whl
Invoke-WebRequest -Uri https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/SHA256SUMS.txt -OutFile .\SHA256SUMS.txt
(Get-FileHash -Algorithm SHA256 .\forgeai-0.2.0-py3-none-any.whl).Hash.ToLower()
uv tool install --python 3.12 .\forgeai-0.2.0-py3-none-any.whl
forgeai --version
forgeai --help
```

Linux or macOS:

```sh
curl -fLO https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/forgeai-0.2.0-py3-none-any.whl
curl -fLO https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.2.0/SHA256SUMS.txt
sha256sum forgeai-0.2.0-py3-none-any.whl    # macOS: shasum -a 256 forgeai-0.2.0-py3-none-any.whl
uv tool install --python 3.12 ./forgeai-0.2.0-py3-none-any.whl
forgeai --version
forgeai --help
```

Check that the tool executable directory reported by uv is on your PATH. Use
`uv tool list` to check for conflicting installations. Installing a wheel can
download Python packages. Git is needed for Git tools. Ollama and its weights
are separate. No service account, cloud API key or paid service is required.
The local release validator also exercises clean install, the documented
`--force` reinstall/upgrade command, version/help/non-TTY checks and uninstall
in isolated temporary tool directories. The earlier
[v0.1.0 release](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)
remains available for its original wheel and manual Ollama setup.

To install a different trusted wheel, verify its full SHA-256 against the
checksum supplied with it or with your local build, then use the same
`uv tool install --python 3.12` command with that file.

## From a source checkout

Clone the release tag (or `main` for development) and build a wheel. For a
OneDrive checkout, set
[the external environment](DEVELOPMENT_SETUP.md#2-one-environment-per-checkout)
before the first uv command in each PowerShell session.

```sh
git clone --branch v0.2.0 https://github.com/vijayaragavan-dev/ForgeAI.git
cd ForgeAI
uv sync --locked
uv build
uv tool install --python 3.12 ./dist/forgeai-0.2.0-py3-none-any.whl
forgeai --version
forgeai --help
```

A local rebuild can have different bytes from the published wheel; use it only
if you built or trust it. For development, use `uv run forgeai --help` in the
checkout. The rest of this guide assumes the `forgeai` command is on your PATH.
See [development setup](DEVELOPMENT_SETUP.md) for source development details.

## Set up local inference

**For v0.1.0 or v0.2.0 with a manually managed server.** With the Windows
v0.2.0 installer, follow [first launch](#first-launch-on-v020) instead.

Install [Ollama](https://ollama.com/download) if needed. Use one local server,
bound to `127.0.0.1:11434`. Before starting it set `OLLAMA_NO_CLOUD=1`.
For a dedicated PowerShell terminal with **no other server running**:

```powershell
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_HOST = '127.0.0.1:11434'
ollama serve
```

An existing tray app or service needs that setting in **its** environment and
a restart. See [development setup](DEVELOPMENT_SETUP.md#3-local-inference).
In a second terminal:

```sh
forgeai models
forgeai setup
forgeai doctor --json
```

`setup` checks the local runtime and in a terminal lets you select an
installed tag. It does not persist settings by default. `forgeai setup
--model qwen3:1.7b --save` offers to create a user config if none exists.
On v0.2.0 it can also update an existing valid file with explicit consent.
To switch later, edit the file, use `--model` with `run` or `/model` in
the prompt. Chat-only models cannot Build.

If missing, **optional** `forgeai setup --download` offers a network download
of **only** `qwen3:1.7b` via Ollama. Review the
[variant](https://ollama.com/library/qwen3:1.7b), license and storage before
typing `yes`. Tested: approximately 1.36 GB, Apache-2.0. Tags can change.
Setup checks for at least 2 GiB free at the local `OLLAMA_MODELS` location
or default model directory; confirm that this is the server's actual volume.
It cannot detect a separate service account's environment. If an operation
is interrupted, check `forgeai models` before trying again. Setup does not
install server software or change system settings.

## Configuration and data

Precedence: defaults, user `config.toml`, project `.forgeai.toml`, CLI
overrides. `forgeai config` prints effective options. Example user file:

```toml
model = "qwen3:1.7b"
context = 4096
temperature = 0.1
steps = 10
retries = 2
command_timeout = 60
model_timeout = 120
retention_days = 30
color = true
```

v0.2.0 accepts the v0.1.0/v0.1.1 format above as schema 1. Saving writes
`schema_version = 1` to the user file, preserving validated settings but
reformatting the file and dropping comments. Keep a backup if you plan to
return to an earlier version. Interactive recovery can move an invalid config
aside with permission. Inspect the backup privately. An unsafe file or invalid
project configuration needs manual correction.

| Windows location | Contents |
|---|---|
| `%LOCALAPPDATA%\Programs\ForgeAI` | Default standalone app, private runtime, licenses and uninstaller |
| `%LOCALAPPDATA%\ForgeAI` | `config.toml`, `setup.json`, `workspaces.json`, `prompt_history` |
| `%LOCALAPPDATA%\ForgeAI\state` | Workspace history and locks |
| `%LOCALAPPDATA%\ForgeAI\logs` | Installer and managed Ollama logs; can include local paths |
| `%LOCALAPPDATA%\ForgeAI\runtime` | Runtime lock, ownership record and approved installer downloads |
| `%TEMP%` | Temporary setup and uninstaller extraction |
| `%USERPROFILE%\.ollama\server.json` | Ollama's own settings, preserved on ForgeAI removal |
| `%USERPROFILE%\.ollama\models` | Typical Ollama store; server `OLLAMA_MODELS` can override it |
| A project directory you choose | Project files; keep app and private state outside this tree |

Use a flat UTF-8 TOML file under 8 KiB. Unknown keys fail. Project settings
cannot increase context, step/retry limits or timeouts, alter history
retention, redirect inference or grant tool permission. Choose a workspace
with `cd` or `run --workspace`. Keep credentials out of prompts and settings.

Locations are platformdirs user config/data paths for `ForgeAI` without an
author prefix. On Windows the default files are
`%LOCALAPPDATA%\ForgeAI\config.toml`, `%LOCALAPPDATA%\ForgeAI\state\history.sqlite3`
and `%LOCALAPPDATA%\ForgeAI\prompt_history`. On Linux/macOS the equivalent
files live under the platformdirs user data directory for `ForgeAI`, for
example `~/.local/share/ForgeAI/prompt_history` on Linux. `history.sqlite3` can
contain source, prompts, model text and undo data; it is not encrypted.
Completed, failed, blocked and cancelled sessions expire when the workspace is
next opened after the retention interval; unknown outcomes and checkpoint
conflicts are preserved for review. In that workspace use `forgeai sessions`
and `forgeai forget SESSION_ID` (also `/sessions`, `/resume`, `/forget`) to
review or confirm removal of an individual session, including its undo
snapshots. `/clear` only clears prompt context.

`prompt_history` is the separate Up/Down input history shared across
workspaces for the current user. It stores sanitized prompt and slash-command
lines in a human-readable plain text file, is capped at 1,000,000 bytes, and
gets private permissions on POSIX; Windows relies on the per-user data
directory ACL. It is not encrypted and is not removed by `/clear` or `/forget`.
Delete the file after exiting ForgeAI to erase it; if it is a symlink, hardlink
or too large, ForgeAI keeps history in memory for that session only. Set
`NO_COLOR=1` or pass `--no-color` for plain rendering, or pipe stdin/stdout for
non-TTY behavior.

Use `forgeai models --details` to print installed local model name, size,
quantization, family/parameters and capabilities from verified local Ollama
metadata. Inside the prompt, `/model` opens a numbered picker; Enter keeps
the current model. `/model NAME:TAG` selects one for that session only.
`/status` refreshes local metadata. `/doctor` includes terminal and workspace
details; `forgeai doctor --json` is the compact CLI diagnostic.

`/theme` reports the current theme. In the classic interface choose
`/theme dark`, `/theme light` or `/theme plain`. In CyberForge, `/theme`
accepts `copper`, `cyan`, `violet`, `mono`, `contrast` or `light` for the
session.
`FORGEAI_THEME`, `FORGEAI_ASCII=1`, `FORGEAI_REDUCED_COLOR=1`,
`FORGEAI_REDUCED_MOTION=1` and `NO_COLOR` also affect startup. CyberForge is
used only on a real TTY with color allowed and available `textual`; plain
settings, `NO_COLOR`, `FORGEAI_REDUCED_COLOR`, `FORGEAI_THEME=plain`,
`TERM=dumb`, redirected streams and non-TTY runs use the classic or plain
fallback. `FORGEAI_ASCII=1` switches branding and symbols to ASCII in either
interface. Use a fresh terminal if a console buffer resize leaves stale text.
The single-line fallback accepts `/exit`; terminal-specific paste and EOF
behavior can vary.

## Upgrade and uninstall

**Standalone Windows installer.** Close ForgeAI and run a verified installer
against the registered folder. The same version repairs it; a newer one
upgrades it. Downgrades, unrecognized files or a different registered folder
stop the operation. Running the v0.2.0 installer over a registered v0.1.1
installation upgrades it in place, preserves settings, sessions, projects
and local models, and registers version 0.2.0. Move your own files out of
the application folder before retrying. For removal use **Settings → Apps →
Installed apps → ForgeAI → Uninstall**. The per-user entry is under
`HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\ForgeAI`.
Removal targets managed app files, the owned shortcut, matching registration
and the PATH entry added by the installer. By default it preserves settings,
sessions, history, projects, Ollama and model weights. Optional deletion of
known ForgeAI data files needs separate confirmation and discards undo history.
Check remaining backups and unrelated files yourself.

A local simulated-backend check covered v0.1.1 installation, v0.2.0 upgrade,
v0.2.0 repair, fresh v0.2.0 installation and removal with preserved user-data
and model sentinels. It is not a genuine Windows installation; genuine clean
Windows x64 interactive acceptance remains pending for this experimental
prerelease. GPU, Linux and macOS live behavior remain unverified.

**Moving from v0.1.0 or v0.1.1.** Run `Get-Command forgeai -All` and
`uv tool list`. The preview wheel and source checkout aren't managed Windows
installations. Keep them separate. Setup asks before proceeding past a
conflicting launcher; it does not delete that launcher, source, sessions or
weights. Decline to leave it in place without installing. If you continue,
check the resolved command and version (`0.2.0`) in a fresh terminal. A shell
alias or machine PATH entry can still take precedence. Remove the old uv tool
only if you choose to.

**Wheel upgrades.** The following uses the published wheel as an example.
Exit ForgeAI with `/exit` in every terminal using this tool. Let approved
tests and scripts finish. Open a fresh terminal **outside** the uv tool
directory, download and verify the new wheel using the steps above (or use a
verified local build), and substitute its actual path:

```sh
uv tool list
uv tool install --python 3.12 --force ./forgeai-0.2.0-py3-none-any.whl
forgeai --version
forgeai doctor
```

### Windows: `failed to remove directory ...\forgeai\Scripts` (os error 5)

In a disposable Windows tool installation with uv 0.13.10, keeping the
tool's `Scripts\python.exe` running reproduced **Access is denied (os error
5)**. A process with its working directory inside `Scripts` instead produced
**os error 32**. Both upgrades succeeded after the respective process exited.
This identifies reproducible causes, not the original lock holder.

1. Check `Get-Command forgeai -All`, `uv tool list` and `uv tool dir`.
   Verify that the failing path belongs to that user tool installation.
2. Close the corresponding ForgeAI session, test runner or editor task
   normally. Move any shell out of the tool directory. In Resource Monitor,
   search **CPU → Associated Handles** for the specific tool path if needed.
   Preserve unrelated Python jobs and unsaved work.
3. Retry the verified `--force` command above from a fresh terminal. A
   failed upgrade can leave a partial installation, so verify the launcher,
   version and doctor again. If the error persists, check file ownership
   and local security policy with the system administrator. Do not bypass
   security software, change permissions or manually delete tool directories.

### Remove the uv tool

Only when you intend to remove the installation:

```sh
uv tool uninstall forgeai
```

Review and forget unwanted sessions before uninstall. The command does not
remove projects, user state, Ollama or shared weights. Do not remove an
entire application directory that may also hold development or private data.

## License and model terms

ForgeAI's original code is licensed under the [MIT License](../LICENSE),
Copyright (c) 2026 Vijayaragavan. Third-party Python dependencies retain their
own licenses; see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). The
Windows installer carries a private Python runtime plus the bundled Python
libraries (including Textual, `linkify-it-py` and `mdit-py-plugins`, all MIT),
without a Python command, uv, Git, Ollama or model weights. Install project
tools separately only for commands you need. Inspect the exact model tag and
license before downloading.

## Troubleshooting

- **Home directory or private state error:** check `forgeai --version` and
  `Get-Command forgeai -All`. On v0.2.0 use `forgeai --workspace none` or a
  separate project. On v0.1.0 change to the project first.
- **CyberForge display or input issues:** try `--no-color`, `FORGEAI_ASCII=1`,
  `FORGEAI_REDUCED_COLOR=1` or `--ui classic`. Windows Terminal enforces a
  46-column minimum; use a classic console for 40-column layouts. If a console
  resize leaves stale cells, reopen the terminal at the desired width.
- **Engine not ready:** check the actual server, port and cloud setting.
  Don't start a second server on an occupied port. Use `forgeai doctor --json`
  after fixing the issue. For a failed download, check network access and
  available space; a model stored by a different user may not be visible.
- **Offline:** once the local server and model are installed you can use them
  without a hosted account. If a dependency is missing, choose an installed
  model or exit and complete setup when online. The guided Windows download
  also requires access to GitHub release metadata and Windows certificate trust.
- **PATH or permission errors:** reopen your shell, review the user PATH and
  [upgrade guidance](#upgrade-and-uninstall), and inspect the private installer
  log. Leave processes and security controls you don't own alone.

Exit 1: task incomplete, execution or history failure; inspect the evidence.
2: invalid arguments/configuration. 3: check the local server, cloud status,
supported version and installed exact name:tag. 4: denied or policy-blocked
action; Build, saving, downloading, forgetting and undo require a real
terminal. 130: interrupted; inspect the session and files before continuing.
Exit 0 means the requested operation completed, not that every claim was
verified. `doctor --json` checks model metadata, not coding quality.
