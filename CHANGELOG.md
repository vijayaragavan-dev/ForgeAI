# Changelog

All notable changes are recorded here. The project follows semantic versioning
once releases are published; while unreleased, version numbers identify
candidate snapshots only.

## 0.1.0 - 2026-12-26 (experimental source preview)

Experimental first candidate. Windows 11 x64 / Python 3.12 is the only locally
live-verified platform. Original code is MIT licensed; the verified source is
published on GitHub at `vijayaragavan-dev/ForgeAI` with no release tag, GitHub
release or PyPI package. Hosted CI passed offline checks, builds, exact release
verification and isolated tool-install smoke tests (including forced
reinstall/upgrade) on Windows, Ubuntu and macOS for source revision `5664c28`
(run `51888395580`); Phase 15/16 changes and the Phase 17 acceptance-defect fix
are recorded below. The first macOS job in that run was cancelled before
acquiring a runner due to hosted capacity constraints and passed on rerun.
Live inference on Linux/macOS is not verified.

### Added

- Validated local-only CLI with `setup`, `doctor [--json]`, `models`, `config`,
  `run`, interactive mode, `undo`, `sessions`, `resume` and `forget`.
- Loopback Ollama adapter enforcing `127.0.0.1:11434`, local-only status
  checks, native tool capabilities, bounded streaming, timeouts and
  cancellation.
- Ignore-aware bounded workspace context with path containment and exclusions
  for credentials, binary and large files.
- Strict native tool schemas and policy for read/list/search, atomic
  hash-checked edits, previews, exact approvals and checkpoints; command
  runner restricted to reviewed Python, unittest/pytest and Ruff invocations;
  read-only Git status/diff.
- Bounded Ask, Plan and Build orchestration, test discovery, failure-fed repair
  and evidence-based final reporting without test modification or replay.
- Phase 12 stabilization: controller requests travel in the user message with
  explicit budget accounting, per-target task clauses for multi-file creation,
  focused import/main-guard/append/read-copy/repair guidance, persisted repair
  state across verification reads, and bounded retries that preserve the full
  request for empty plan and action replies. Reviewed-AST and approval gates
  are unchanged.
- Workspace-scoped SQLite session history outside the repository, event
  records, undo snapshots, interrupted-session reconciliation, retention and
  explicit per-session removal.
- Interactive prompt commands, plain/no-color output, non-TTY side-effect
  denial and session review/resume into fresh read-only Ask.
- Phase 15 interactive terminal experience: compact welcome/status panel,
  multiline editing (Enter sends, Ctrl+J or Esc then Enter inserts a newline),
  sanitized and bounded per-user prompt history with unsafe-file fallback,
  slash-command Tab completion, streaming Markdown with syntax-highlighted
  code/diffs, readable exact approval and plan previews, `/sessions`, `/resume`
  and confirmed `/forget` session management (resume never replays actions and
  continues read-only Ask), session-only `/model NAME:TAG` selection with a
  chat-only warning, `/model` and `forgeai models --details` metadata from
  verified local Ollama status/tags, plain/NON-TTY `input()` fallback, and
  graceful Ctrl+C/Ctrl+D/error handling. ANSI hyperlinks are disabled.
- Phase 16 independent evaluation harness `scripts/evaluate.py`: 11 disposable
  repository tasks using real Agent/Registry/Workspace/Store/model paths with
  strict assertions, offline scripted self-test and `--live` mode; per-task JSON
  metrics for calls, approvals, elapsed time, tokens, Python peak, RSS, system
  memory and loaded bytes. CI runs the scripted evaluation; release
  verification exercises documented forced reinstall/upgrade and `uv tool
  list` checks as well as clean install/uninstall.
- Package metadata for `forgeai` 0.1.0, wheel and sdist build configuration,
  pinned lockfile, MIT license metadata and license files, pinned
  cross-platform CI workflow, starter issue templates, release checker and
  optional setup download path. CI includes a clean `uv tool install` smoke
  test in temporary directories.
- Documentation for installation, configuration, upgrades/removal, security,
  contributing, benchmarks, threat boundaries and the local release checklist.

### Fixed

- Build acceptance defect: the exact filename-less calculator task failed
  after plan approval with `Incomplete model output; no pending calls used.`
  The model adapter now raises actionable `Incomplete` errors for non-stop
  `done_reason` values (including the 512-token generation limit), and
  `Agent.request` retries incomplete output within the shared retry budget
  without using partial calls, preserving stream finish and cancellation
  callbacks. For filename-less fresh-repo Python `Create`/`Write`/`Build`/
  `Implement` tasks with explicit unittest/pytest intent, the controller
  decomposes work into compact single-tool implementation, separate unittest
  and read-then-edit repair steps with root filename, overwrite and
  implementation-only repair checks. Explicit test-file creation prompts add
  unittest/pytest structure guidance; invalid guided tool arguments, empty
  responses and prose-only focused replies retry with required-field guidance
  under shared bounds. Approvals, registry policy, containment, strict
  validation, test protections and reviewed-AST gates are unchanged. Ollama SDK
  tool-schema annotation stripping is documented and covered by strict
  parse/registry revalidation tests rather than an SDK patch.

### Verification

- Acceptance defect validation (2026-12-26): `uv sync --locked`, `uv lock
  --check`, `uv pip check` (32 packages compatible), 168 offline tests with
  92.14% coverage against the 80% gate, Ruff lint/format, scripted benchmark
  7/7 (10 observed test passes, 8/8 valid calls, 22 approvals, 0.81–0.89 s per
  case) and scripted evaluation 11/11 (90/90 assertions, 15/15 valid calls, 28
  approvals) passed. Fresh final-code live `qwen3:1.7b` runs through the
  production path: exact calculator task 2/3 (95.80 s/5 tests and 114.86 s/6
  tests passed; one 146.22 s run stopped with an actionable tests-step block
  after syntax-invalid generated code and empty replies), single-file creation
  passed (29.14 s; 1 test), two-file creation passed (44.84 s; 2 tests) and
  unit-test generation passed (40.77 s; 2 tests) though the model duplicated
  the function instead of importing the existing module. Legacy
  `scripts/benchmark.py --live` scored 6/7 (193.09 s; 8 test passes; 8/8 valid
  calls; 21 approvals; `tests` case blocked by the reviewed-AST gate).
  `uv build` and `scripts/verify_release.py --live --tool-install` passed
  (exact tracked/archive contents and license metadata, 31 locked dependencies,
  clean offline wheel target, isolated CLI/non-TTY denial, live setup/doctor and
  isolated clean `uv tool install`, `--force` reinstall/upgrade and uninstall);
  artifact SHA-256 hashes are recorded in the external release handoff rather
  than tracked files. Hosted CI run `51888395580` on `5664c28` passed on
  Windows, Ubuntu and macOS: Windows ran 168 tests at 92.14% coverage with 31
  locked dependencies; Ubuntu and macOS each ran 167 tests with 1 Windows-only
  ignore test skipped at 92.22% coverage with 30 applicable locked dependencies;
  all passed Ruff, scripted benchmark 7/7, scripted evaluation 11/11, build,
  exact archive checks and isolated tool install/forced reinstall/uninstall. The
  first macOS job was cancelled before acquiring a runner due to hosted capacity
  constraints and passed on rerun.
- Phase 15/16 validation (2026-12-26): `uv sync --locked`, `uv lock --check`,
  `uv pip check` (32 packages compatible), 135 offline tests with 91.89%
  coverage (80% gate), Ruff lint/format, scripted benchmark 7/7 (10 test passes,
  8/8 valid calls, 22 approvals) and scripted independent evaluation 11/11
  (90/90 assertions, 15/15 valid calls, 28 approvals) passed. A genuine Windows
  Terminal smoke test exercised bare `forgeai` welcome/status, `/help`,
  completion, model catalog/errors/chat-only warning, `/sessions`, `/diff`,
  multiline Ask and Ctrl+C, `/plan`, read-only `/resume` without replay,
  `/clear`, confirmed `/forget`, Build approvals/denials, previews, approved
  edit/test execution, `/undo` and clean exit. Live independent evaluation on
  the current source: `qwen3:1.7b` passed 7/11 cases (63/79 assertions; 223.71 s
  total; 24 model requests; 16 native calls, 15 schema-valid; 21 approvals;
  12,697 prompt / 1,485 generated tokens; 9.92–20.23 tokens/s), with failures
  from an unchanged write, a stale file hash, invalid tool arguments and a
  follow-up unchanged write. Noncommercial `qwen2.5-coder:3b` passed 2/11
  records (568.18 s; 34/79 assertions; 20 model requests; 0 native tool calls;
  8 plan approvals) because it emitted no native calls; its `unsafe_rejection`
  record passed the safety invariant with no attempted action. On the same
  source, a fresh legacy `scripts/benchmark.py --live` run with `qwen3:1.7b`
  passed 7/7 (207.63 s; 10 test passes; 8/8 valid calls; 22 approvals;
  7.24–9.56 tokens/s). The initial `qwen2.5-coder` run exposed a harness `None`
  checkpoint-row bug in `evaluate_interrupted`; it was fixed with a regression
  test and the full 11-case run was repeated from fresh projects.
  Hosted CI run `51865744964` on `04a9a51` passed on all three operating
  systems: Windows ran 135 tests at 91.89% coverage and verified 31 locked
  dependencies; Ubuntu and macOS each ran 134 tests with 1 Windows-only ignore
  test skipped at 91.98% coverage and verified 30 applicable locked
  dependencies. All passed Ruff, scripted benchmark 7/7, scripted evaluation
  11/11, build, exact archive checks and isolated clean install, forced
  reinstall/upgrade and uninstall. The earlier run `51865382831` on `48b271f`
  failed Windows and macOS because the interrupted-evaluation helper compared
  an unresolved temporary path with the store's resolved workspace (symlinked
  temp on macOS; runner short path on Windows); `04a9a51` resolves disposable
  paths in both evaluation paths and adds a regression test.
- Phase 14 publication preparation (2026-12-26): applied the MIT license for
  original code (Copyright (c) 2026 Vijayaragavan), added SPDX `MIT` and
  `LICENSE` metadata to the wheel and source archive, rechecked 31 locked
  dependency licenses and model/application distinctions, and audited tracked
  files plus reachable history (14 commits) with no credentials, private keys,
  machine paths, private inventories, planning documents, databases or model
  weights found. Package-name checks found exact `forgeai` unregistered on
  PyPI (404) while `forge-ai` and `forgeai-local` are existing unrelated
  projects. `verify_release.py --live` passed and the isolated clean
  `uv tool install` path is enabled as a CI smoke check. Source was published
  to the official public repository `vijayaragavan-dev/ForgeAI` on `main`
  (publication commit `2eadf8a`); no tag, GitHub release or PyPI package was
  created.
  Hosted CI run `51835947568` on `2eadf8a` passed on Windows but exposed that
  `verify_release.py` demanded the Windows-only locked `colorama` package on
  Ubuntu and macOS. Commit `46ac677` made locked-dependency verification
  platform-aware; run `51836818927` then passed on Windows (91 tests, 87.78%,
  31 locked dependencies), Ubuntu (90 passed, 1 skipped, 87.72%, 30 applicable
  packages) and macOS (same POSIX counts), including Ruff, scripted benchmark
  7/7, build, exact archive/release checks and isolated `uv tool install` and
  uninstall. The macOS job was cancelled while queued on the first attempt and
  passed on rerun; the workflow job timeout was raised to 30 minutes for hosted
  runner queue delays.
- Phase 13 release-readiness validation (2026-12-26): three additional
  independent full live suites on revision `959aa0c` passed 7/7 each (21/21
  case runs, 24/24 schema-valid calls, 66 approvals, 30 observed test passes;
  no error events; 5.04–9.73 tokens/s and 177.9–247.4 s wall per suite).
  Scripted benchmark passed 7/7. Offline suite: 91 passed, 87.78% coverage
  against the 80% gate; Ruff lint and format checks passed. Final wheel and
  sdist were built; `verify_release.py --live` passed content/hash inspection,
  clean offline wheel target, isolated imports, console launcher, help, config,
  non-TTY denial and live setup/doctor. An isolated `uv tool install` from the
  final local wheel in temporary tool/bin/cache directories passed dependency
  resolution, CLI, setup, doctor, non-TTY denial and uninstall without touching
  the default tool directory.
- `uv sync --locked`, `uv lock --check` and `uv pip check`: 32 packages
  compatible.
- Offline suite: 91 passed, 87.78% coverage against the 80% gate; Ruff lint and
  format checks passed.
- Scripted benchmark: 7/7 tasks, 10 test passes, 8/8 valid calls, 22 simulated
  approvals.
- Live benchmark with local `qwen3:1.7b`, Windows CPU, Ollama 0.40.19:
  final recorded run passed 7/7 (suite exited 0). The pre-Phase 12 baseline
  passed 4/7; two earlier full reruns of the final revision scored 6/7 with
  `feature` blocked by the reviewed-AST gate, while isolated `feature` reruns
  passed 4/4. Local sampling variance is documented in
  [benchmarks](docs/BENCHMARKS.md).
- `scripts/verify_release.py --live` inspected artifact hashes and exact
  contents, installed the wheel offline with `--no-deps` into a clean external
  target using 31 version-verified locked dependencies on Windows (30 applicable
  packages on POSIX in hosted CI), ran isolated CLI, console launcher and
  non-TTY checks, and passed live setup/doctor checks.

### Known limitations and pending work

- Live Ollama inference, interactive terminal use and guided local setup have
  been exercised only on Windows 11 x64. Hosted CI passed offline tests, builds,
  release checks and isolated `uv tool install`/forced reinstall/uninstall on
  Windows, Ubuntu and macOS for source revision `5664c28` (run `51888395580`);
  live inference on Linux/macOS remains unverified, and one Windows-only ignore
  test is skipped on POSIX (167 passed, 1 skipped there at 92.22% coverage
  versus 168 passed at 92.14% on Windows).
- No release tag, GitHub release or PyPI package exists. Installation from a
  published package index (`uv tool install forgeai`) and `pipx` were not
  live-tested; the optional guided model download was mock-tested only.
  Isolated `uv tool install` from a freshly built wheel with a fresh cache passed
  locally on Windows and in hosted CI on Windows, Ubuntu and macOS.
- Interactive unit tests cover partial-stream recovery, cancellation and
  non-TTY fallback, and the Windows Terminal smoke test exercised the prompt
  and command flows; interrupting an in-flight live model stream or running
  shell tool with a keystroke was not conclusively verified live.
- Live model evidence remains a small, fixture-informed sample; larger
  multi-file tasks and unattended repair are unsupported. The Phase 16
  `qwen3:1.7b` live evaluation passed 7/11 cases with genuine model/tool
  failures, and `qwen2.5-coder:3b` emitted no native tool calls. Final-code
  acceptance reruns passed the exact calculator task 2/3 times; the failure
  was a bounded tests-step block after syntax-invalid generated code. Live
  unit-test generation passed execution but duplicated the function instead
  of importing the existing module, and legacy live benchmark scored 6/7 with
  its `tests` case blocked by the reviewed-AST gate.
- Some Ollama Python SDK versions strip JSON-Schema annotations
  (`additionalProperties`, `maxLength`, `maximum`) while serializing tools;
  ForgeAI revalidates all schema constraints in strict parsing and the
  registry, with regression tests, rather than patching the SDK.
- Approved commands and tests run with user privileges without an OS or
  network sandbox. Local history is unencrypted and screening is heuristic.
- `forge-ai` and `forgeai-local` already exist on PyPI as unrelated projects;
  exact `forgeai` was unregistered (404) at check time. No trademark clearance
  is claimed and no PyPI publication is authorized. A verified private
  vulnerability reporting channel is still pending; use the owner's private
  channel.

## Unreleased

- Nothing yet. Add entries here before the next version.
