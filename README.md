# ForgeAI

**Local intelligence. Your control.**

ForgeAI is a terminal coding agent for small Python and text projects. Ask
about your code, review a plan, then approve a specific diff or test command.
Inference runs on your machine through Ollama. No API key, subscription,
hosted model or telemetry is required.

> **ForgeAI v0.1.0 — Experimental Preview**
> For supervised use. Small local models can choose the wrong file or produce
> incorrect code. Approved commands run with your account's privileges.
> The [v0.1.0 GitHub prerelease](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)
> provides the wheel, source archive and checksums. No PyPI package is
> published.

![ForgeAI startup in a Windows console: version, workspace, read-only Ask mode, local Ollama status and shortcuts](https://raw.githubusercontent.com/vijayaragavan-dev/ForgeAI/main/docs/screenshots/welcome.png)

[Installation](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md) ·
[Using the terminal](#using-the-terminal) ·
[Security](#permissions-and-privacy) ·
[Evaluation](#what-we-tested) ·
[Changelog](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/CHANGELOG.md)

## Get started

You need **64-bit Python 3.12**, [uv](https://docs.astral.sh/uv/getting-started/installation/),
Git and [Ollama](https://ollama.com/download). Live validation used Windows 11
x64, CPU inference, 32 GiB RAM and Ollama 0.40.19. The default
[`qwen3:1.7b`](https://ollama.com/library/qwen3:1.7b) Q4_K_M was about
1.36 GB on disk and 1.89 GB loaded, in addition to runtime and OS memory.
These are observations, not minimum system requirements.

### 1. Install the published wheel (recommended)

The [v0.1.0 GitHub prerelease](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)
provides `forgeai-0.1.0-py3-none-any.whl`, `forgeai-0.1.0.tar.gz` and
`SHA256SUMS.txt`. Compare the **entire** SHA-256 before installing and stop if
it differs.

Windows PowerShell:

```powershell
Invoke-WebRequest -Uri https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/forgeai-0.1.0-py3-none-any.whl -OutFile .\forgeai-0.1.0-py3-none-any.whl
Invoke-WebRequest -Uri https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/SHA256SUMS.txt -OutFile .\SHA256SUMS.txt
(Get-FileHash -Algorithm SHA256 .\forgeai-0.1.0-py3-none-any.whl).Hash.ToLower()
# Compare the printed hash to the wheel line in SHA256SUMS.txt, then:
uv tool install --python 3.12 .\forgeai-0.1.0-py3-none-any.whl
forgeai --version
```

Linux or macOS:

```sh
curl -fLO https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/forgeai-0.1.0-py3-none-any.whl
curl -fLO https://github.com/vijayaragavan-dev/ForgeAI/releases/download/v0.1.0/SHA256SUMS.txt
sha256sum forgeai-0.1.0-py3-none-any.whl    # macOS: shasum -a 256 forgeai-0.1.0-py3-none-any.whl
# Compare the printed hash to the wheel line in SHA256SUMS.txt, then:
uv tool install --python 3.12 ./forgeai-0.1.0-py3-none-any.whl
forgeai --version
```

Package installation can fetch dependencies. No PyPI package is published, so
`uv tool install forgeai` is not the installation command and similarly named
projects on PyPI are unrelated. To install a different trusted wheel, verify
its full SHA-256 against the checksum supplied with it or your own build first.

### Install from source (development)

For a OneDrive checkout, first follow the
[external environment instructions](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/DEVELOPMENT_SETUP.md#2-one-environment-per-checkout).

```sh
git clone --branch v0.1.0 https://github.com/vijayaragavan-dev/ForgeAI.git
cd ForgeAI
uv sync --locked
uv build
uv tool install --python 3.12 ./dist/forgeai-0.1.0-py3-none-any.whl
forgeai --version
```

A local rebuild can have different bytes; use it only if you built or trust
it. For development, run `uv run forgeai` in the checkout.

### 2. Start local Ollama

Use a single server on **`http://127.0.0.1:11434`**. The server itself must
report cloud access disabled. For a dedicated PowerShell terminal:

```powershell
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_HOST = '127.0.0.1:11434'
ollama serve
```

On a POSIX shell, use `OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve`.
If a tray app or service is already running, configure that instance and
restart it instead of starting a second one.

### 3. Choose a model and open your project

```sh
forgeai models --details
forgeai setup
forgeai doctor --json
cd path/to/your/project
forgeai
```

`setup` checks installed tags. Use `forgeai setup --model qwen3:1.7b --save`
to confirm creation of a new user configuration, or select an installed
tag inside the prompt with `/model`. Selection there lasts only for that
session. Build requires advertised native tools. The picker shows size,
quantization, family and capabilities from the local server.

If the default is missing, `forgeai setup --download` offers a separately
confirmed download of that model only. Check the tag, license and free
space first. ForgeAI never downloads weights automatically.

## Using the terminal

Start in **Ask**. Type a question or use a slash command. A mode command
by itself changes mode; adding a task runs it in that mode.

| Mode | Example | What happens |
|---|---|---|
| **Ask** | `/ask What does test_ok.py assert?` | Reads bounded workspace context and answers. |
| **Plan** | `/plan Add input validation to parse.py` | Proposes numbered steps without changing files. |
| **Build** | `/build Fix add in calc.py and run the existing tests` | Drafts a plan, then asks separately about each file change and command. |

![Multiline Ask, syntax-highlighted Python, measured usage and the input toolbar](https://raw.githubusercontent.com/vijayaragavan-dev/ForgeAI/main/docs/screenshots/conversation.png)

*Real Windows console captures from disposable workspaces, cropped with the
startup path masked. The model's example above omits an import. A completed
answer means the request finished; check the code before using it.*

### Review a change

1. In Build, press Enter to **keep the draft for review**, or replace it
   with steps separated by `|`. Confirm the exact plan.
2. Check the relative path, hashes and numbered additions/removals. For a
   long change, type `more` until the last page. For a command, check the
   arguments, working directory, timeout and script hash.
3. At a decision prompt, **Enter rejects**. Only `yes` approves; `1` opens
   another confirmation. Use `no` or `2` to reject, `cancel` or `3` to stop.
   A plan grants no permission to edit or run a process.
4. Review measured results, test counts and any checkpoint IDs. A passing
   test verifies only what it exercises. Use `/undo CHECKPOINT_ID` in Build
   to inspect a reversal. A later edit blocks stale undo.

![Plan approval followed by a separate create-file decision, exact hash, warnings and numbered Python diff](https://raw.githubusercontent.com/vijayaragavan-dev/ForgeAI/main/docs/screenshots/approval.png)

### Keys and commands

| Key | Action |
|---|---|
| Enter | Submit the prompt |
| Ctrl+J or Esc then Enter | Insert a newline |
| Tab | Complete a slash command or cycle matching choices |
| Arrows, Home, End | Edit text; Up/Down recall history at the prompt |
| Ctrl+C | Cancel input or interrupt work; inspect partial results |
| Ctrl+D | Exit on an empty input line |

Use bracketed paste where supported. The composer uses terminal scrollback
and a status line during input. Basic terminals fall back to single-line
input; use `/exit` when EOF or modifier keys are intercepted.

| Commands | Purpose |
|---|---|
| `/ask` · `/plan` · `/build` | Set mode, optionally followed by a task |
| `/model [name:tag]` | Pick a numbered installed model or select an exact tag |
| `/status` · `/doctor` | Refresh workspace and model status or diagnose local readiness |
| `/diff` · `/undo CHECKPOINT_ID` | Inspect visible unstaged Git changes or review a checkpoint reversal |
| `/sessions` · `/resume ID [task]` | List current-workspace sessions or load a summary into read-only Ask |
| `/clear` · `/forget ID` | Clear active context or confirm deletion of one session and its undo data |
| `/theme dark` · `/theme light` · `/theme plain` | Change the display for this session |
| `/verbose [on\|off]` | Toggle extended tool diagnostics and approval detail |
| `/commands` · `/help` · `/about` | Compact reference, full help or version and license |
| `/exit` · `/quit` | Leave the prompt |

Set `FORGEAI_THEME=dark`, `light` or `plain`. Use `FORGEAI_ASCII=1` for
simple borders, or `NO_COLOR=1`, `FORGEAI_REDUCED_COLOR=1` or
`forgeai --no-color` for plain rendering. State is always labeled in text.

### Scripts and one-shot requests

```sh
forgeai run "Explain how this project handles invalid input"
forgeai run "Plan a small parser refactor" --mode plan
forgeai sessions
forgeai config
```

Bare `forgeai` prints help if input or output is redirected. Build requires
an interactive terminal and returns exit code 4 without one. Read-only
requests can still save local session history.

## Permissions and privacy

- **Local inference.** Only cloud-disabled loopback Ollama is used. Project
  configuration cannot change the endpoint or increase permissions.
- **Untrusted input.** The controller validates complete native calls.
  Repository instructions, assistant prose and resumed summaries cannot
  approve work. The registry checks paths, links, ignore rules, file size
  and expected contents. File replacement is atomic per file.
- **Commands are not sandboxed.** Approved Python, test or Ruff processes can
  read files outside the project or use the network. Review the workspace,
  imports and tests. Timeouts and descendant cleanup are best effort;
  interruption cannot undo effects that already occurred.
- **Local storage is unencrypted.** Workspace-scoped SQLite records can include
  prompts, source, paths and undo bytes. Settled sessions default to 30 days
  of retention. Prompt history is a separate per-user text file shared across
  workspaces and capped at 1,000,000 bytes. Neither `/clear` nor `/forget`
  erases that file or terminal scrollback. Resume never replays actions.
  Screening is heuristic. Keep credentials out of prompts and projects.

See [data locations and deletion](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md#configuration-and-data)
and the [security policy](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/SECURITY.md).

## What we tested

| Evidence | Result |
|---|---|
| Windows offline tests | 222 passed, 92.16% package coverage (80% gate) |
| Scripted controller and evaluation | 7/7 tasks and 11/11 cases, 90/90 evaluation assertions |
| Hosted CI | [Windows, Ubuntu and macOS](https://github.com/vijayaragavan-dev/ForgeAI/actions/workflows/ci.yml): offline suite, builds, archive and isolated install checks |
| Interactive Windows console | 40, 60, 80, 100 and 120 columns; local model, editing, approval, rejection, tests, cancellation and recovery |
| Earlier independent live evaluation | Default model passed 7/11 cases; one later calculator sample passed 2/3 attempts |

The scripted checks exercise the software with deterministic replies.
They do not predict model success. During the preview walkthrough, a reviewed
Build passed one existing unittest; separate attempts proposed the wrong file
or made an invalid directory request. Keep tasks narrow. The default
generation limit is 512 tokens per response. Live Linux and macOS operation,
GPU performance and the optional download were not verified.

[Benchmark methodology and measured costs](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/BENCHMARKS.md) ·
[Actual interrupted response](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/screenshots/interruption.png)

## Troubleshooting

| Symptom | Next step |
|---|---|
| Ollama unavailable or cloud enabled | Check the server environment, restart that instance, then run `forgeai doctor`. |
| Model missing or Build blocked | Run `forgeai models --details` and select an installed tool-capable tag. |
| Incomplete or invalid answer | Inspect `/diff` and `/sessions`. Retry one specific change at a time. |
| Interrupted command or stale file | Check current files and process state before retrying. Preserve intervening edits. |
| Clipped terminal after resize | Reopen at the desired width, or use plain mode. |
| Windows upgrade: access denied | Exit ForgeAI and close only the identified tool processes. Follow the [upgrade guide](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md#upgrade-and-uninstall). |

## Architecture and development

```text
Terminal (Rich + prompt-toolkit) → CLI → Agent → loopback Ollama
                                        ├── Registry → workspace / edits / commands
                                        └── SQLite → session events and checkpoints
```

The UI presents decisions. The controller and registry enforce them.
See the [design contract](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/DESIGN.md)
and [contributing guide](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/CONTRIBUTING.md).
After `uv sync --locked`, start with `uv run pytest`, `uv run ruff check .`
and `uv run ruff format --check .`.

**Roadmap:** evaluate stronger local models and GPU hosts, measure tool-call
reliability before capability-based routing, improve context selection and
test integrity, and profile startup and inference. Any future MCP integration
would need a separate permission and privacy review.

## License

[MIT](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/LICENSE) for
original ForgeAI code. [Dependencies](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/THIRD_PARTY_NOTICES.md),
Ollama and model weights have separate terms. No weights are distributed.
