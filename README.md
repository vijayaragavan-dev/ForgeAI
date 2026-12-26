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

- 168 passing offline tests with 92.14% measured coverage (80% gate), plus Ruff
  lint and format checks.
- A scripted seven-task benchmark passing 7/7 (10 observed test passes, 8/8
  schema-valid calls, 22 approvals; 0.81–0.89 s per case) and a scripted 11-task
  independent evaluation harness self-test passing 11/11 (90/90 assertions, 15/15
  schema-valid calls, 28 approvals) through real files and tests.
- Acceptance defect fix on the current candidate: the exact filename-less
  calculator Build task had failed after plan approval with `Incomplete model
  output; no pending calls used.` because broad Build prompts on `qwen3:1.7b` hit
  the 512-token output cap or returned too many calls. Bounded incomplete-response
  retry, compact controller-guided single-tool prompts for filename-less
  Python+unittest creation, required-field invalid-argument recovery and
  actionable errors were added without weakening approvals, containment, schemas
  or test protections. Final-code live `qwen3:1.7b` runs passed the exact
  calculator task 2/3 times (5 and 6 observed tests; one bounded tests-step
  failure after a syntax-invalid implementation), single-file creation (1 test),
  two-file import/main-guard creation (2 tests) and unit-test generation/execution
  (2 tests; the model duplicated the function instead of importing the existing
  module, a known 1.7B limitation).
- A fresh legacy `benchmark.py --live` run on the current candidate passed 6/7
  (193.09 s; 8 observed test passes, 8/8 valid calls, 21 approvals, 8.13–9.16
  tokens/s); the `tests` case was blocked by the reviewed-AST gate (`Unreviewed
  program: no execution.`). An earlier run on revision `04a9a51` passed 7/7
  (207.63 s).
- A genuine Windows Terminal interactive smoke test of bare `forgeai`:
  welcome/status, `/help`, Tab completion, model catalog and chat-only warning,
  `/sessions`, `/diff`, multiline Ask input, cancellation, `/plan`, read-only
  `/resume` without replay, `/clear`, confirmed `/forget`, Build plan/action
  approvals and denials, approved edit/test execution, `/undo` and clean exit.
- Independent disposable-repository live evaluation on revision `04a9a51`:
  `qwen3:1.7b` passed 7/11 cases (63/79 assertions, suite exit 1; four failures
  were genuine model/tool-output blocks: unchanged write, stale hash and
  invalid tool arguments; full details in [benchmarks](docs/BENCHMARKS.md)).
  Noncommercial `qwen2.5-coder:3b` passed 2/11 records because it emitted zero
  native tool calls.
- Built wheels and source archives verified for exact tracked contents, license
  metadata, clean offline wheel installation and isolated CLI startup, plus
  isolated clean `uv tool install`, documented `--force` reinstall/upgrade and
  uninstall validation of the earlier local wheel.

Hosted CI passed on Windows, Ubuntu and macOS for earlier source revision
`04a9a51` (run `51865744964`): locked sync and dependency checks, Ruff, offline
tests, scripted benchmark 7/7, scripted independent evaluation 11/11,
wheel/sdist build, exact archive checks and isolated clean `uv tool install`,
`--force` reinstall/upgrade and uninstall all succeeded. That run exercised 135
Windows tests at 91.89% coverage and 31 locked dependencies; Ubuntu and macOS
each ran 134 tests with 1 Windows-only ignore test skipped (91.98%, 30
applicable locked dependencies). An earlier CI run on `48b271f` exposed that the
evaluation harness did not resolve temp-directory paths before the store's
workspace check; `04a9a51` normalized those paths and added a regression test.
Hosted CI for the acceptance-fix candidate is recorded below once complete;
live Ollama inference has been verified only on Windows so far. See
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
  and reports final file hashes and observed test results. Filename-less
  fresh-repo Python tasks are split into compact single-tool implementation,
  unittest and repair steps with root filename checks; repair can edit only
  the implementation. Empty, incomplete (512-token limit) and malformed
  replies are retried under shared bounds without using partial calls. It never
  installs dependencies or treats its own claims as proof.
- **Durable local sessions.** History lives in SQLite outside the workspace.
  Review with `forgeai sessions`, inspect and continue read-only with
  `forgeai resume`, and remove one session plus undo data with `forgeai forget`.
  Resuming never replays prior actions.
- **Local setup and diagnostics.** `forgeai setup` checks an installed model,
  `forgeai models` lists local tags, `forgeai doctor --json` checks local
  readiness and `forgeai config` prints validated settings.
- **Interactive terminal.** Bare `forgeai` opens a compact status panel and a
  multiline prompt with persistent history, slash-command completion,
  streaming Markdown, syntax-highlighted diffs and clear tool/test activity.
  Commands: `/ask`, `/plan`, `/build`, `/model`, `/status`, `/sessions`,
  `/resume`, `/forget`, `/diff`, `/undo`, `/clear`, `/help`, `/exit` and
  `/quit`. Use `/model NAME:TAG` to switch models for the current session or
  `/model` to list each installed local model with size, quantization and
  capabilities; `forgeai models --details` shows the same catalog outside the
  prompt. Chat-only models are accepted for read-only chat but warn that Build
  needs native tools. Ask and Plan remain read-only; `/resume` loads prior
  context without replaying actions and continues in Ask mode.
- **Safe, accessible input.** Enter sends, Ctrl+J or Esc then Enter inserts a
  newline, Up/Down navigate history, Tab completes slash commands, Ctrl+C
  cancels and Ctrl+D exits on empty input. Approvals and plan edits stay
  single-line and still require the exact `yes` confirmation. Plain input
  works with `--no-color`, piped stdin/stdout and non-TTY sessions; modes with
  side effects are denied without a real terminal. ANSI hyperlinks are
  disabled in rendered Markdown.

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

Key modules in `src/forgeai/`: `cli.py` (terminal entry point), `ui.py`
(presentation, prompt input, history and approvals without authority),
`agent.py` (controller and verification), `model.py` (loopback Ollama adapter),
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

Genuine `forgeai models --details` output on the validation host:

```text
qwen3:1.7b | 1.36 GB | Q4_K_M | qwen3 2.0B | completion, tools, thinking
qwen2.5-coder:3b | 1.93 GB | Q4_K_M | qwen2 3.1B | completion, tools, insert
deepseek-coder:latest | 776.08 MB | Q4_0 | llama 1B | completion
```

`qwen2.5-coder:3b` is under the noncommercial Qwen Research License and is not
the default or tested Build model; `deepseek-coder` advertises completion only.
Catalog metadata comes from verified local Ollama status/tags and does not
guarantee model behavior.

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

Additional prompt examples:

```text
/ask In two short paragraphs, explain how the tests use the calculator
/sessions
/resume SESSION_ID
/model qwen3:1.7b
/forget SESSION_ID
```

The startup header summarizes workspace, mode, model, local runtime readiness
and active prior context. Use `/status` to refresh it and `/help` for the
command and key reference. Invalid runtime states, denied tools and failures
are shown without tracebacks; the prompt returns for the next task. Prompt
history is stored per user (not per workspace); session commands operate on
the current workspace only.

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
- **Local history and prompt history are not encrypted.** SQLite sessions and
  undo snapshots live in the per-user data directory and can contain prompts,
  source excerpts, model text and paths. Retention is user-controlled (default
  30 days for settled sessions); `/clear` clears only in-memory prompt context.
  Use `forgeai forget SESSION_ID` (or `/forget` in the prompt) to remove one
  session and its undo data. The prompt input history is a separate file at
  `prompt_history` in the same per-user data directory: lines are sanitized and
  redacted before saving, the file is bounded to about 1 MB, POSIX permissions
  are private where supported (Windows relies on the per-user data directory
  ACL), and unsafe symlinks, hardlinks or oversized files fall back to
  memory-only history. Delete that file after exiting ForgeAI to remove stored
  prompt text; it keeps prompts after `/clear` or `/forget`.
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
the Phase 12 final run). Application source changed in Phase 15 (interactive
terminal UI, controller callbacks and model adapter), so those earlier suites
are historical; the independent evaluation below ran on the current source.

On the earlier Phase 15/16 source (`04a9a51`), one fresh legacy
`scripts/benchmark.py --live` run with `qwen3:1.7b` passed 7/7 (exit 0;
207.63 s; 10 observed test passes, 8/8 valid calls, 22 approvals, 7.24–9.56
tokens/s). A fresh run of the same unmodified harness on the acceptance-fix
candidate passed 6/7 (193.09 s; 8 observed test passes, 8/8 valid calls, 21
approvals, 8.13–9.16 tokens/s); the `tests` case was blocked by the
reviewed-AST gate (`Unreviewed program: no execution.`), preserving the rule
that only reviewed programs run. The local sampling variance and fixture-only
nature remain as documented.

Phase 16's independent disposable-repository suite (`scripts/evaluate.py`, 11
tasks using the real controller, registry, workspace, state store and model
adapter) passed its offline scripted self-test 11/11 with 90/90 assertions.
On revision `04a9a51`, live `qwen3:1.7b` passed **7/11** cases (63/79
assertions; 24 model requests, 16 native calls with 15 schema-valid; 21
approvals; 223.71 s total). Failures were genuine unchanged-write, stale-hash
and invalid-tool-argument blocks. Noncommercial `qwen2.5-coder:3b` passed 2/11
records (34/79 assertions; 20 model requests; zero native tool calls; 568.18 s
total). On the acceptance-fix candidate, five fresh production-path live
scenarios passed single-file creation, two-file creation, unit-test generation
and two of three exact calculator repeats; the one calculator failure was a
bounded tests-step block after a syntax-invalid generated file, and the
generated unit test duplicated the function instead of importing the existing
module. This remains a tiny fixture-informed sample and does not establish
general coding ability. Full per-task tokens, timing, memory, failure details,
methodology and earlier attempts are in
[docs/BENCHMARKS.md](docs/BENCHMARKS.md).

## Limitations

- Experimental scope is small Python projects and text files. Larger
  multi-file changes and unattended repair are unsupported; passing fixture
  tests is not a general accuracy claim. The tested 1.7B model remains variable:
  one of three final exact-calculator runs stopped at a bounded tests-step block
  after generating invalid Python syntax, and the live unit-test generation run
  duplicated the implementation function instead of importing the existing
  module.
- The Ollama Python SDK version used here drops JSON-Schema annotations
  (`additionalProperties`, `maxLength`, `maximum`) while serializing tool
  schemas; ForgeAI does not patch the SDK, revalidates every Pydantic constraint
  in strict parsing and the registry, and covers this with regression tests.
- Windows 11 x64 / Python 3.12 is the only platform with live verification.
  Hosted CI runs offline tests, builds, release checks and isolated tool
  installation on Windows, Linux and macOS; live Ollama inference on Linux and
  macOS remains unverified.
- Interactive unit tests cover partial-stream recovery, cancellation and
  non-TTY fallback, and the Windows Terminal smoke test exercised the prompt
  and command flows. Interrupting an in-flight live model stream or a running
  shell tool with a keystroke was not conclusively verified live; review long
  displays and commands accordingly.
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
