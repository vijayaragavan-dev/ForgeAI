# Install and run ForgeAI 0.1.0 locally

Experimental, tested on Windows 11 x64 with Python 3.12. Linux and macOS are
CI targets; hosted results are pending. The official public GitHub repository
`vijayaragavan-dev/ForgeAI` exists but is empty, and no package has been
published or reserved on PyPI by this project.

## Use a wheel

Use a trusted copy of the wheel, [uv](https://docs.astral.sh/uv/getting-started/installation/)
and a 64-bit Python 3.12 interpreter. A tool installation is for end users.
In an existing development checkout use `uv run forgeai` instead; see
[development setup](DEVELOPMENT_SETUP.md). To build a wheel from a trusted
checkout run `uv build` there first. From the directory containing `dist`:

```sh
uv tool install --python 3.12 ./dist/forgeai-0.1.0-py3-none-any.whl
forgeai --version
forgeai --help
```

Check that the tool executable directory reported by uv is on your PATH.
Use `uv tool list` to check for conflicting installations. Installing a wheel
can download Python packages. Git is needed for Git tools. Ollama and its
weights are separate. No service account, cloud inference or API key required.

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
`%LOCALAPPDATA%\ForgeAI\config.toml` and
`%LOCALAPPDATA%\ForgeAI\state\history.sqlite3`. The latter can contain
source, prompts, model text and undo data. It is not encrypted. Completed,
failed, blocked and cancelled sessions expire when the workspace is next
opened after the retention interval; unknown outcomes and checkpoint
conflicts are preserved for review. In that workspace use `forgeai sessions`
and `forgeai forget SESSION_ID` to confirm removal of an individual session,
including its undo snapshots. `/clear` only clears prompt context.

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

## Troubleshooting

Exit 1: task incomplete, execution or history failure; inspect the evidence.
2: invalid arguments/configuration. 3: check the local server, cloud status,
supported version and installed exact name:tag. 4: denied or policy-blocked
action; Build, saving, downloading, forgetting and undo require a real
terminal. 130: interrupted; inspect the session and files before continuing.
Exit 0 means the requested operation completed, not that every claim was
verified. `doctor --json` checks model metadata, not coding quality.
