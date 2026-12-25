# ForgeAI

ForgeAI is an **experimental terminal coding agent for small Python projects**.
It reads a selected workspace, proposes a plan, previews edits, runs approved
tests and can attempt a bounded repair. Inference uses a local Ollama server
on `127.0.0.1:11434`; there is no API key, account, subscription, hosted
fallback or telemetry.

> **Release status: 0.1.0 local pre-release.** Tested on Windows 11 x64 with
> Python 3.12.16 and Ollama 0.40.19. Linux and macOS jobs are configured but
> have not run, and online package-index installation, publication and the
> final original-code license are pending. No model weights are distributed.

## What works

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

## Quick start

Requirements: 64-bit Python 3.12, [uv](https://docs.astral.sh/uv/getting-started/installation/),
Git and a local [Ollama](https://ollama.com/download) server. No paid software
or service is required. Model and dependency downloads need internet access.

From a trusted checkout, build and install the wheel:

```sh
uv build
uv tool install --python 3.12 ./dist/forgeai-0.1.0-py3-none-any.whl
forgeai --version
forgeai setup
forgeai doctor --json
```

Start Ollama locally with cloud disabled and a compatible model already
installed. `qwen3:1.7b` is the tested model (about 1.36 GB, Apache-2.0 for the
tested variant; check the current tag and license). An optional guided
download, **only** `qwen3:1.7b`, is offered by `forgeai setup --download` after
a size/license confirmation; it was mock-tested, not run live here.

Change to a small project and try:

```sh
forgeai run "Explain how the tests exercise the calculator"
forgeai run "Plan a fix for subtraction in add" --mode plan
forgeai
```

In the interactive prompt, use `/build Fix calculation.py: replace a - b with
a + b`. Review the plan and each diff or command, and type `yes` only for the
action you intend. Plan approval grants no write or command permission.

Detailed setup, configuration, upgrade, uninstall and troubleshooting steps
are in [installation](docs/INSTALLATION.md) and
[development setup](docs/DEVELOPMENT_SETUP.md).

## Hardware and models

The benchmark host was a 64-bit Windows 11 machine with an Intel Core i7-1265U
and 32 GiB RAM, using CPU inference only, Python 3.12.16, Ollama 0.40.19,
`qwen3:1.7b` Q4_K_M, temperature 0.1, a 4,096-token context and one request at
a time. Ollama reported about 1.89 GB of loaded model bytes; Python peak
tracking is in the benchmark report. No GPU was required or tested, and peak
machine RAM and lower-memory hosts were not measured.

Plan for roughly 2 GB of model storage/loaded memory on top of Ollama, Python
and the operating system. Small quantized models are intended for ordinary
developer laptops; larger models or longer contexts need correspondingly more
memory. Generation ran at about 16.5–19.0 tokens per second on the test host
and seven live coding attempts took 13.0–26.5 seconds each including tools and
verification. These numbers are one small sample, not a general performance
claim.

The model must be installed locally and advertise native tool support for
Build. Chat-only models can be used for read-only chat. Other tags may have
different licenses and behaviour; nothing is downloaded automatically.

## Permissions, safety and privacy

- Inference is pinned to `http://127.0.0.1:11434`. Before starting an
  interactive session, setup/use requires the local server to report its
  cloud feature disabled; set `OLLAMA_NO_CLOUD=1` in the server's environment.
  No source, prompt or secret is sent to a hosted service by ForgeAI.
- Ask and Plan do not expose write or command tools. Build uses exact,
  hash-bound approvals for each action; project configuration cannot grant
  permissions, redirect inference or weaken limits.
- **Approved commands run with your user privileges and are not sandboxed.**
  Tests and generated code can read, modify or transmit anything your account
  can reach. Review the workspace, command and test output before approving;
  do not run untrusted code or secrets on the same account without isolation.
- Path, link, Windows device-name, size and secret checks are defensive but
  heuristic. They do not isolate external processes racing a file operation,
  and cannot recognise every secret format. Keep credentials out of prompts
  and workspace files.
- Local history contains prompts, source excerpts, model text, paths and undo
  data in unencrypted SQLite. It is retained in the user data directory, with
  user-controlled retention (default 30 days for settled sessions) and
  explicit `forget`. `/clear` only clears in-memory prompt context. Network
  access for approved commands is not blocked.

See the [threat boundaries and design](docs/DESIGN.md) for details.

## Benchmarks

The fixed suite has seven synthetic Python tasks: generate, multi-file CLI,
fix, feature, tests, repair and refactor. A scripted model baseline passed
**7/7** cases with 10 observed test passes and 22 simulated approvals.

The final recorded live run with local `qwen3:1.7b` on the Phase 12 revision
passed **7/7**; the suite exited 0:

| Task | Result | Elapsed (s) |
|---|---|---:|
| generate | pass | 8.50 |
| multi | pass | 27.03 |
| fix | pass | 17.30 |
| feature | pass | 20.23 |
| tests | pass | 15.66 |
| repair | pass | 16.72 |
| refactor | pass | 18.52 |

Local sampling is not fully deterministic: two earlier full reruns of the same
revision scored 6/7 with `feature` blocked by the reviewed-AST gate, while
isolated `feature` reruns passed 4/4. These are tiny tasks with specific
prompts and fixture-informed tuning, from one recorded live run. Passing the
fixture tests does not establish correctness or general coding ability.
Safety scenarios are covered by deterministic tests, not model scores. Full
per-task tokens, timing, memory, root causes, methodology and earlier attempts
are in [benchmarks](docs/BENCHMARKS.md).

## Limitations

- Experimental support is limited to small Python and text projects. Treat
  larger multi-file changes and unattended repair as unsupported.
- Windows 11 x64 / Python 3.12 is the only locally verified platform. Linux
  and macOS CI jobs are defined but unexecuted. The offline release verifier
  installs the wheel with `--no-deps` into a clean external target and supplies
  version-matched locked dependencies from the existing environment; an
  online `uv tool install` resolution was not exercised.
- No code-execution, filesystem or network sandbox. No built-in rollback for
  arbitrary command side effects, only previewed file checkpoints.
- No automatic dependency installation, Git commit/push, deployment, plugin
  system, model training, hosted inference or multi-agent orchestration.
- History is local and unencrypted; secret screening is heuristic. Git diff
  support is deliberately read-only and limited to ordinary repositories.
- Optional guided model download, Linux/macOS installs and hosted CI are not
  live-verified. Model tags and third-party licenses can change independently
  of this project.
- The original-code license and public package/repository name await owner
  confirmation. No PyPI publication, public remote or release tag has been
  created.

## Development, security and license

See [contributing](CONTRIBUTING.md) for the offline test, lint, build and
release-verification workflow, [security](SECURITY.md) for private reporting
and scope, [installation](docs/INSTALLATION.md) for users,
[design](docs/DESIGN.md) and [benchmarks](docs/BENCHMARKS.md). Changes are
recorded in the [changelog](CHANGELOG.md).

MIT is proposed for ForgeAI's original code and requires owner confirmation
before a `LICENSE` file is added. Third-party dependencies retain their own
licenses; see [third-party notices](THIRD_PARTY_NOTICES.md). Ollama, Python,
uv and model weights are installed separately and are not bundled.
