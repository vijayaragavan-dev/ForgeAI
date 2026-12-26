# Install ForgeAI v0.1.0 — Experimental Preview

Use **64-bit Python 3.12**, [uv](https://docs.astral.sh/uv/getting-started/installation/)
and Git. [Hosted CI](https://github.com/vijayaragavan-dev/ForgeAI/actions)
covers offline tests, builds and isolated tool installation on Windows,
Ubuntu and macOS. Windows 11 x64 is the only live-verified platform for
interactive sessions and local inference. The preview is published as the
[`v0.1.0` GitHub prerelease](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)
with the wheel, source archive and `SHA256SUMS.txt`; no PyPI package is
published.

## From the published GitHub wheel (recommended)

Download `forgeai-0.1.0-py3-none-any.whl` and `SHA256SUMS.txt` from the
[v0.1.0 release](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0).
Compare the **entire** SHA-256 to the wheel line in `SHA256SUMS.txt` and stop
if it differs.

Windows PowerShell:

```powershell
Invoke-WebRequest -Uri https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/forgeai-0.1.0-py3-none-any.whl -OutFile .\forgeai-0.1.0-py3-none-any.whl
Invoke-WebRequest -Uri https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/SHA256SUMS.txt -OutFile .\SHA256SUMS.txt
(Get-FileHash -Algorithm SHA256 .\forgeai-0.1.0-py3-none-any.whl).Hash.ToLower()
uv tool install --python 3.12 .\forgeai-0.1.0-py3-none-any.whl
forgeai --version
forgeai --help
```

Linux or macOS:

```sh
curl -fLO https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/forgeai-0.1.0-py3-none-any.whl
curl -fLO https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/SHA256SUMS.txt
sha256sum forgeai-0.1.0-py3-none-any.whl    # macOS: shasum -a 256 forgeai-0.1.0-py3-none-any.whl
uv tool install --python 3.12 ./forgeai-0.1.0-py3-none-any.whl
forgeai --version
forgeai --help
```

Check that the tool executable directory reported by uv is on your PATH. Use
`uv tool list` to check for conflicting installations. Installing a wheel can
download Python packages. Git is needed for Git tools. Ollama and its weights
are separate. No service account, cloud API key or paid service is required.
The local release validator also exercises clean install, the documented
`--force` reinstall/upgrade command, version/help/non-TTY checks and uninstall
in isolated temporary tool directories.

To install a different trusted wheel, verify its full SHA-256 against the
checksum supplied with it or with your local build, then use the same
`uv tool install --python 3.12` command with that file.

## From a source checkout

Clone the release tag (or `main` for development) and build a wheel. For a
OneDrive checkout, set
[the external environment](DEVELOPMENT_SETUP.md#2-one-environment-per-checkout)
before the first uv command in each PowerShell session.

```sh
git clone --branch v0.1.0 https://github.com/vijayaragavan-dev/ForgeAI.git
cd ForgeAI
uv sync --locked
uv build
uv tool install --python 3.12 ./dist/forgeai-0.1.0-py3-none-any.whl
forgeai --version
forgeai --help
```

A local rebuild can have different bytes from the published wheel; use it only
if you built or trust it. For development, use `uv run forgeai --help` in the
checkout. The rest of this guide assumes the `forgeai` command is on your PATH.

## Set up local inference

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

`/theme` reports the current theme. Choose `/theme dark`, `/theme light`
or `/theme plain`. `FORGEAI_THEME`, `FORGEAI_REDUCED_COLOR=1` and
`FORGEAI_ASCII=1` also work at startup. Use a fresh terminal if a console
buffer resize leaves stale text. The single-line fallback accepts `/exit`;
terminal-specific paste and EOF behavior can vary.

## Upgrade and uninstall

Exit ForgeAI with `/exit` in every terminal using this tool. Let approved
tests and scripts finish. Open a fresh terminal **outside** the uv tool
directory, download and verify the new wheel using the steps above (or use a
verified local build), and substitute its actual path:

```sh
uv tool list
uv tool install --python 3.12 --force ./dist/forgeai-0.1.0-py3-none-any.whl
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

### Remove the tool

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
own licenses; see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). Ollama,
Python, uv, Git and model weights are separate installations and are not
distributed with ForgeAI. Inspect the exact model tag and license before
downloading weights.

## Troubleshooting

Exit 1: task incomplete, execution or history failure; inspect the evidence.
2: invalid arguments/configuration. 3: check the local server, cloud status,
supported version and installed exact name:tag. 4: denied or policy-blocked
action; Build, saving, downloading, forgetting and undo require a real
terminal. 130: interrupted; inspect the session and files before continuing.
Exit 0 means the requested operation completed, not that every claim was
verified. `doctor --json` checks model metadata, not coding quality.
