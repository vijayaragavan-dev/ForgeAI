# ForgeAI

> **Experimental preview (0.1.0).** ForgeAI is a local-first, permissioned
> terminal coding agent for small Python and text projects. Original code is
> MIT licensed. The source is published on
> [GitHub](https://github.com/vijayaragavan-dev/ForgeAI); there is no tagged
> release, GitHub release or PyPI package yet.

ForgeAI reads a selected workspace, proposes a plan, previews edits, runs
approved tests and can attempt a bounded repair. Inference uses a local Ollama
server on `127.0.0.1:11434`; there is no API key, account, subscription,
hosted fallback or telemetry.

## Status

ForgeAI is an experimental preview, not production-ready software. Local
validation on Windows 11 x64 with Python 3.12.16 and Ollama 0.40.19 includes:

- 91 passing offline tests with 87.78% measured coverage (80% gate), plus Ruff
  lint and format checks.
- A scripted seven-task benchmark passing 7/7 and repeated live suites with
  local `qwen3:1.7b` passing 7/7 each.
- A built wheel and source archive verified for exact tracked contents,
  license metadata, clean offline wheel installation and isolated CLI startup.
- An isolated clean `uv tool install` and uninstall of the local wheel.

Hosted CI passed on Windows, Ubuntu and macOS for source revision `46ac677`
(run `51836818927`): locked sync and dependency checks, Ruff, offline tests,
scripted benchmark 7/7, wheel/sdist build, exact archive checks and isolated
clean `uv tool install`/uninstall all succeeded. Windows ran 91 tests with
87.78% measured coverage and 31 locked dependencies; Ubuntu and macOS each ran
90 tests with 1 Windows-only ignore test skipped (87.72%, 30 applicable locked
dependencies). See the Actions tab for current results; live Ollama inference
has been verified only on Windows so far. See
[benchmarks](docs/BENCHMARKS.md) for results, variance and limits.

## Features

- **Ask and Plan are read-only.** Ask combines bounded, ignore-aware workspace
  context with optional read tools. Plan proposes steps without editing.
- **Build asks first.** Build requires an approved plan plus approval for each
  concrete file change and each command. Diffs are previewed before approval;
  unrelated edits and stale file hashes are rejected.
- **Native tool calls only.** Tool arguments are validated against strict
  schemas, paths stay inside the workspace, and sensitive or binary files are
  excluded from context. Model prose is treated as untrusted data.
- **Reversible local edits.** Changes are written atomically after a snapshot;
  `forgeai undo CHECKPOINT_ID` previews a reversal and refuses if the file has
  changed since. External processes are not isolated.
- **Tests and bounded repair.** The agent detects unittest or pytest, proposes
  a verification command, feeds observed failures back for a bounded repair,
  and reports final file hashes and observed test results. It never installs
  dependencies or treats its own claims as proof.
- **Durable local sessions.** History lives in SQLite outside the workspace.
  Review with `forgeai sessions`, inspect and continue read-only with
  `forgeai resume`, and remove one session plus undo data with `forgeai forget`.
  Resuming never replays prior actions.
- **Local setup and diagnostics.** `forgeai setup` checks an installed model,
  `forgeai models` lists local tags, `forgeai doctor --json` checks local
  readiness and `forgeai config` prints validated settings.
- **Interactive terminal.** `forgeai` opens a prompt with `/ask`, `/plan`,
  `/build`, `/model`, `/status`, `/diff`, `/undo`, `/clear`, `/help` and
  `/exit`. Plain input works with `--no-color` and in non-TTY sessions; modes
  with side effects are denied without a terminal.

## Architecture

ForgeAI is one Python process using a flat, inspectable package and a separate
local Ollama process. The model never calls tools directly.

```text
CLI / interactive session
  -> Agent controller (modes, step/retry/context budgets, cancellation)
     -> bounded workspace context (ignore-aware, relative paths)
     -> local Ollama adapter (127.0.0.1:11434, native tool calls)
     -> policy and strict tool registry
        -> read/list/search, hash-checked atomic edits and checkpoints
        -> bounded Python, unittest/pytest and Ruff commands
        -> read-only Git status/diff
     -> SQLite session history, undo snapshots and evidence report
```

Key modules in `src/forgeai/`: `cli.py` (terminal entry point), `agent.py`
(controller and verification), `model.py` (loopback Ollama adapter),
`workspace.py` and `context.py` (bounded context), `tools.py`, `changes.py` and
`terminal.py` (validated tools and process limits), and `config.py`/`storage.py`
(settings, SQLite sessions and checkpoints). The threat boundaries and design
contract are in [docs/DESIGN.md](docs/DESIGN.md).

## Requirements and models

- 64-bit Python 3.12, [uv](https://docs.astral.sh/uv/getting-started/installation/)
  and Git. The Python layout is portable; toolchains are installed separately.
- A local [Ollama](https://ollama.com/download) server bound to
  `http://127.0.0.1:11434` with cloud access disabled. ForgeAI requires the
  server's `/api/status` to report `cloud.disabled=true`.
- A compatible local model. The tested model is
  [`qwen3:1.7b`](https://ollama.com/library/qwen3:1.7b) Q4_K_M (about 1.36 GB
  download and 1.89 GB loaded bytes on the test host). The tested variant was
  Apache-2.0; verify the exact installed tag and license. Model weights are not
  included in this repository or its distributions.
- Build requires a model that advertises native tool support. Chat-only models
  can be used for read-only chat; other native-capable tags are not validated.

The benchmark host was Windows 11 x64 with an Intel Core i7-1265U, 32 GiB RAM
and CPU inference only. Plan for roughly 2 GB of model storage and loaded
memory on top of Ollama, Python and the operating system. GPU inference,
lower-memory hosts and other operating systems were not measured for live
inference. No paid software, service, account or API key is required; initial
package and model downloads need internet access and disk space.

## Installation

No package has been published on PyPI. Do not expect `pip install forgeai` or
`uv tool install forgeai` to work yet. See
[installation](docs/INSTALLATION.md) for full setup, upgrade, uninstall and
troubleshooting instructions.

From a trusted source checkout on Windows (verified locally):

```sh
git clone https://github.com/vijayaragavan-dev/ForgeAI.git
cd ForgeAI
uv sync --locked
uv build
uv tool install --python 3.12 ./dist/forgeai-0.1.0-py3-none-any.whl
forgeai --version
```

For an existing checkout used for development, run `uv run forgeai --help`
instead of installing globally. The isolated `uv tool install` path resolves
runtime dependencies from the package index; the CI workflow also exercises a
clean tool install in temporary directories.

Start Ollama locally with cloud disabled and the tested model already
installed. For a dedicated PowerShell terminal:

```powershell
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_HOST = '127.0.0.1:11434'
ollama serve
```

In a second terminal, check readiness:

```sh
forgeai models
forgeai setup
forgeai doctor --json
```

An optional guided download (`forgeai setup --download`) offers only
`qwen3:1.7b`, after explaining size and license and asking for confirmation.
That download path was mock-tested only, not run live in validation. Check
[installation](docs/INSTALLATION.md) before using another model tag.

## Usage

Modes are explicit and never retroactive:

| Mode | Access | Approval behaviour |
|---|---|---|
| **Ask** | Workspace context and read-only tools | Never writes files or runs shell commands |
| **Plan** | Read-only inspection and an editable plan | Plan approval grants no edit or command permission |
| **Build** | Approved plan plus validated edit/command tools | Requires a real terminal and approval for each exact action |

Examples:

```sh
forgeai run "Explain how the tests exercise the calculator"
forgeai run "Plan a fix for subtraction in add" --mode plan
forgeai
forgeai sessions
forgeai resume SESSION_ID
forgeai undo CHECKPOINT_ID
forgeai forget SESSION_ID
forgeai config
```

In the interactive prompt, use `/build Fix calculation.py: replace a - b with
a + b`. Review the plan and each diff or command, and type `yes` only for the
action you intend. Non-TTY Build requests are denied with exit code 4. Exit
codes: `0` completed, `1` task incomplete or execution/history failure, `2`
invalid arguments/configuration, `3` unavailable dependency or local server,
`4` blocked/denied, `130` interrupted.

## Permissions, safety and privacy

- **Local inference only.** The Ollama endpoint is pinned to
  `http://127.0.0.1:11434`; cloud status must be disabled. Project settings
  cannot redirect inference, grant permissions or relax security limits.
- **Exact approvals.** Ask and Plan cannot write or execute commands. Build
  requires an approved plan and an explicit approval bound to each exact path,
  diff or command. Changing an action requires new approval.
- **Files stay bounded.** Path containment, link checks, Windows device-name
  checks, ignore rules, secret/binary exclusions, size limits and content
  hashes are enforced before reads and edits. Approved commands are limited to
  reviewed Python, unittest/pytest and Ruff invocations with bounded output,
  timeouts and temporary files. Git status/diff are read-only.
- **No sandbox.** Approved commands and tests run with your user privileges
  and can access anything your account can reach, including files outside the
  workspace and the network. Review the workspace, command and output before
  approving; do not run untrusted code or secrets on the same account without
  isolation.
- **Heuristic screening.** Path and secret checks are defensive but cannot
  recognise every secret format or stop external processes racing an operation.
  Keep credentials out of prompts, workspace files and logs.
- **Local history is not encrypted.** SQLite sessions and undo snapshots live
  in the per-user data directory and can contain prompts, source excerpts,
  model text and paths. Retention is user-controlled (default 30 days for
  settled sessions); `/clear` clears only in-memory prompt context. Use
  `forgeai forget SESSION_ID` to remove one session and its undo data.
- **No telemetry.** ForgeAI does not send analytics or source to a hosted
  service. The separate Ollama server, Git, Python and approved commands are
  outside ForgeAI's trust boundary; see [SECURITY.md](SECURITY.md) and
  [docs/DESIGN.md](docs/DESIGN.md).

## Benchmarks

The fixed suite has seven synthetic Python tasks: generate, multi-file CLI,
fix, feature, tests, repair and refactor. The Phase 13 scripted baseline passed
**7/7** cases with 10 observed test passes, 8/8 valid calls and 22 simulated
approvals.

Three additional independent full live suites with local `qwen3:1.7b` on
revision `959aa0c` each passed **7/7** on 2026-12-26: 21/21 case runs, 24/24
schema-valid model calls, 66 approvals and 30 observed test passes, with no
error events:

| Task | Result (3 runs) | Elapsed range (s) |
|---|---|---:|
| generate | 3/3 pass | 18.22–28.27 |
| multi | 3/3 pass | 37.77–47.75 |
| fix | 3/3 pass | 24.20–38.70 |
| feature | 3/3 pass | 27.19–38.30 |
| tests | 3/3 pass | 23.72–28.52 |
| repair | 3/3 pass | 23.72–33.44 |
| refactor | 3/3 pass | 19.67–29.36 |

Together with the Phase 12 final run, revision `959aa0c` has four consecutive
full-suite passes. Local sampling is still not fully deterministic: two earlier
Phase 12 reruns of that revision scored 6/7 with `feature` blocked by the
reviewed-AST gate, while isolated `feature` reruns passed 4/4. Generation speed
also varied between runs (5.04–9.73 tokens/s in Phase 13 versus 10.61–18.88 in
the Phase 12 final run). Application source has not changed since `959aa0c`;
Phase 14 changed packaging, licensing, CI and documentation only and did not
rerun live benchmarks. This is a tiny, fixture-informed sample and does not
establish general coding ability. Full per-task tokens, timing, memory,
methodology and earlier attempts are in [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

## Limitations

- Experimental scope is small Python projects and text files. Larger
  multi-file changes and unattended repair are unsupported; passing fixture
  tests is not a general accuracy claim.
- Windows 11 x64 / Python 3.12 is the only platform with live verification.
  Hosted CI passed offline tests, builds, release checks and isolated tool
  installation on Windows, Linux and macOS for revision `46ac677`; live Ollama
  inference on Linux and macOS remains unverified.
- No code-execution, filesystem or network sandbox. Approved commands can
  have side effects beyond checkpoints; rollback covers only previewed file
  edits.
- No automatic dependency installation, automatic Git commit/push, deployment,
  plugin system, model training, hosted inference or multi-agent orchestration.
- Local history is unencrypted and secret screening is heuristic.
- No GitHub release, release tag or PyPI package exists yet; published
  package-index installation (`uv tool install forgeai`, `pipx`) and the
  optional guided model download remain untested live.
- Third-party dependencies, Ollama, and model weights have their own licenses
  and are not bundled. Check [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
  and the exact model tag before use.

## Contributing

Contributions should stay small, offline-testable and within the local-first,
permissioned scope. Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup, test
commands, security rules and pull-request expectations. Report security issues
privately as described in [SECURITY.md](SECURITY.md), never in a public issue
with exploit details or secrets.

## License

ForgeAI's original code is released under the [MIT License](LICENSE),
Copyright (c) 2026 Vijayaragavan. Third-party dependencies retain their own
licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Ollama, Python,
uv, Git and model weights are installed separately and are not distributed
with ForgeAI.
