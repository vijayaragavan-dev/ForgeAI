# Install and run ForgeAI 0.1.0 locally

Experimental, live-tested on Windows 11 x64 with Python 3.12. Hosted CI passed
offline checks, builds, release verification and isolated tool installation on
Windows, Ubuntu and macOS for source revision `5664c28` (run `51888395580`);
see Actions for the latest revision. Live Ollama inference is verified only on
Windows. The source is published at
[`vijayaragavan-dev/ForgeAI`](https://github.com/vijayaragavan-dev/ForgeAI);
there is no tagged release or PyPI package yet. The steps below cover the
verified local wheel and source-checkout installation.

## From a source checkout

Clone the official repository and build the local wheel (live-tested on
Windows; hosted CI passed build and isolated tool-install smoke tests on
Windows, Ubuntu and macOS for source revision `5664c28`; see Actions for the
latest revision):

```sh
git clone https://github.com/vijayaragavan-dev/ForgeAI.git
cd ForgeAI
uv sync --locked
uv build
uv tool install --python 3.12 ./dist/forgeai-0.1.0-py3-none-any.whl
forgeai --version
forgeai --help
```

For development, use `uv run forgeai --help` instead. To install the wheel
without cloning first, use a trusted copy of `dist/` and the same commands.
The rest of this guide assumes the `forgeai` command is on your PATH.

Check that the tool executable directory reported by uv is on your PATH.
Use `uv tool list` to check for conflicting installations. Installing a wheel
can download Python packages. Git is needed for Git tools. Ollama and its
weights are separate. No service account, cloud inference or API key required.
The local release validator also exercises clean install, the documented
`--force` reinstall/upgrade command, version/help/non-TTY checks and uninstall
in isolated temporary tool directories.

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
metadata. Inside the prompt, `/model` lists the same catalog and
`/model NAME:TAG` selects a model for that session only without changing your
config files.

## Upgrade and uninstall

For an upgrade from a trusted local wheel, substitute its actual filename:

```sh
uv tool install --python 3.12 --force ./dist/forgeai-0.1.0-py3-none-any.whl
forgeai doctor
uv tool uninstall forgeai
```

The last command uninstalls the tool; run it only when removing the tool.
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
