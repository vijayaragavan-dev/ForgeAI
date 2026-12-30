# Changelog

All notable changes are recorded here. The project follows semantic versioning
once releases are published; while unreleased, version numbers identify
candidate snapshots only.

## 0.2.0 — CyberForge Edition (Experimental Preview, 2026-12-30)

Published as a GitHub prerelease on 2026-12-30 with an unsigned Windows x64
installer, wheel, source archive and `SHA256SUMS.txt`. This is an
Experimental Preview, not production-ready software; genuine clean Windows
x64 interactive acceptance remains pending. The v0.1.1 Windows installer
remains an unpublished, superseded candidate. No PyPI or WinGet package
exists.

- Published annotated tag `v0.2.0` (target commit
  `ebe5df6cff728a9401e03e5d52084fd0b4a3f5ba`) and the
  [ForgeAI v0.2.0 — CyberForge Edition prerelease](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0)
  after explicit owner authorization. All four assets were downloaded and
  verified anonymously against their sizes, SHA-256 values and
  `SHA256SUMS.txt`; the earlier v0.1.0 release and assets remain unchanged.
  The README and release documentation were updated after publication.
- Integrated the CyberForge Textual UI into the v0.2.0 engine and added the
  shared interactive controller used by both interfaces. CyberForge is the
  default on compatible real TTYs; `--ui classic` and `FORGEAI_UI=classic`
  select the classic interface, and plain, ASCII, reduced-color, `NO_COLOR`,
  non-TTY and unsupported terminals keep safe fallbacks.
- Added Textual 8.2.8 with its MIT-licensed transitive dependencies
  `linkify-it-py` 2.2.3 and `mdit-py-plugins` 0.8.0. Existing Rich 15.0.0,
  prompt-toolkit 3.0.53 and the rest of the 42-package lock are unchanged.
  The frozen Windows application includes `cyberforge.tcss`, Textual data and
  metadata, the new license notices and `python312.dll`.
- Bounded controller reliability: deterministic task briefs, capability-aware
  prompts, local reasoning negotiation, context and output budgets, plan
  validation against observed files/imports/tests, targeted multi-file reads
  and edits, exact-fragment and file-hash checks, Python draft syntax and AST
  preflight, and bounded corrective retries. Approvals, protected tests, path
  containment and exact permission boundaries are unchanged.
- Grounded answers and completion evidence: literal search lookups and
  requested context-field verification before emitting answers, completion
  checks requiring unchanged approved bytes and passing post-change tests,
  persisted repair state, bounded tool output and sanitized diagnostics.
- Independent 20-case evaluation harness (`scripts/evaluate.py`) with fixed
  assertions, disposable repositories, separate tool-free transfer variations,
  per-case JSON metrics, offline scripted self-test and opt-in local-only live
  mode. No model downloads or hosted services were added.
- Updated the strict release verifier and Windows packaging for the nested
  TUI sources, stylesheet, dependency licenses and archive checks, plus
  separate variation checks and offline research tests in CI. Documented the
  integration contract and evidence in
  [`docs/UI_INTEGRATION.md`](docs/UI_INTEGRATION.md) and added genuine v0.2.0
  captures to `docs/screenshots/`.
- Verification on Windows 11 x64 / Python 3.12.16: 616 offline tests passed,
  1 skipped, 85.60% coverage; 62 separate offline research tests passed;
  scripted benchmark 7/7; scripted fixed evaluation 20/20 (156/156
  assertions, 19/19 valid tool calls, zero unnecessary calls or security
  violations); separate variations 4/4. The frozen app, unsigned installer
  payload and simulated Windows lifecycle passed local checks, and bounded
  local live checks with `qwen3:1.7b` exercised chat, explanation, planning,
  approved edit/verification, diff, sessions, unsafe rejection and
  cancellation. Start-up overhead and package size were measured and recorded.
- Version metadata updated to `0.2.0`; schema 1 settings and local history,
  the default `qwen3:1.7b` local-only behavior and the approved dependency set
  remain compatible. Known limits: clean Windows installation and fresh
  model download unverified, model reliability on multi-file, diagnosis and
  create-app tasks, unsandboxed approved processes, unencrypted local history,
  unsigned installer and no GPU or Linux/macOS live verification.

## 0.1.1 — Seamless Installation and Runtime Update (unreleased, superseded)

Experimental Preview. Superseded by v0.2.0; never published.

- Added an unsigned, per-user Windows x64 installer with a private runtime,
  disk and launcher checks, staged replacement, repair, shortcut, PATH and
  uninstall support. User data is preserved by default.
- Added resumable first launch, local engine discovery, cloud-disabled
  startup, diagnostics, a verified Ollama installer flow and confirmed model
  pulls with observed progress. Chat opens only after readiness checks.
- Replaced home-directory startup errors with workspace selection and
  general chat. Added `--workspace`, `/workspace`, validated recents and
  confirmed project creation. Switching clears active context and approvals;
  undo uses the selected project.
- Added schema 1 settings, consented migration of v0.1.0 model preferences,
  invalid-file recovery and atomic updates. Existing projects, models and
  session storage are reused.
- Fixed detection of a closed Windows port and recovery when the signed
  local runtime is stopped. Official Ollama setup now requires a matching
  release size, SHA-256 and trusted Windows publisher before launch.
- Fixed a quiet removal hang while Windows held the uninstaller open.
  Added native redistribution notices and verification of the embedded ZIP.
- Added offline tests, Windows packaging and opt-in acceptance jobs, reviewed
  screenshots and setup instructions. A hosted Windows VM installed Ollama
  and reached local-only readiness with an empty catalog. Interactive clean
  Windows validation and a fresh model download remain pending.

## 0.1.0 - 2026-12-26 (ForgeAI v0.1.0 — Experimental Preview)

First supervised-use candidate, published as a GitHub prerelease
[`v0.1.0`](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)
on 2026-12-26 on commit `a91df2d` (hosted CI run `51917982750` passed on
Windows, Ubuntu and macOS). Windows 11 x64 / Python 3.12 is the only locally
live-verified platform. Original code is MIT licensed. No PyPI package is
published and no public announcement was made. The published wheel was
downloaded from the release, checksum-verified and installed cleanly on
Windows 11; installation from the official GitHub source at tag `v0.1.0` also
passed. Live inference on Linux/macOS, GPU performance and package-index
installation are not verified. Final archive SHA-256 hashes and verification
logs are recorded in the external release handoff and the release's
`SHA256SUMS.txt` asset, not in tracked files.

### Added

- Phase 18 terminal workspace: custom wordmark and status welcome panel,
  responsive prompt-toolkit composer with width-aware toolbar truncation,
  dark/light/plain themes and plain/ASCII/reduced-color fallbacks (including
  scoped `--no-color`), numbered `/model` picker from verified local Ollama
  metadata, richer sanitized Markdown, readable plan drafts with optional step
  replacement before approval, paged syntax-highlighted exact diffs, bounded
  tool output, explicit tool lifecycle states, measured token rates,
  human-readable session IDs/context, `/commands`, `/theme`, `/verbose`,
  `/doctor` and `/about` alongside the existing workflow commands.
- Phase 19 preview preparation: `ForgeAI v0.1.0 — Experimental Preview`
  README and release guidance, four genuine masked Windows console screenshots
  included in the source archive, trusted-wheel and upgrade/removal guidance
  including Windows `uv tool` upgrade errors, updated security, contributing
  and development documentation, refined package description, classifiers and
  URLs, and release-verifier coverage for package metadata, console entry point
  and reviewed terminal captures.
- GitHub prerelease publication (2026-12-26, explicitly authorized): annotated
  tag `v0.1.0` on commit `a91df2d`, GitHub prerelease titled
  `ForgeAI v0.1.0 — Experimental Preview` with the wheel, source archive and
  `SHA256SUMS.txt`; published asset downloads, checksums, clean published-wheel
  install/interactive startup/uninstall and source installation from the tag
  were verified. PyPI was not published.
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

### Changed

- Phase 18 terminal behavior: `ui.py` remains presentation-only while `cli.py`
  owns mode/model routing and refreshes cached local status; the Ollama SDK now
  loads on first chat so startup imports are lighter. Plan approval still grants
  nothing beyond the accepted steps; exact writes, commands and undo each keep
  their own approvals, hash/path containment and reviewed-AST gates. Approval
  history recall is disabled. Model replies that look like raw protocol or
  tool calls are rejected before dispatch, and streaming cancellation restores
  signal handlers and terminal state. Ctrl+C cancels the active task where
  possible without promising reversal of prior writes.
- Updated Windows upgrade guidance to exit ForgeAI and close processes holding
  the tool installation before `uv tool install --force`. Reproduced os error 5
  (tool Python running) and os error 32 (working directory inside Scripts) in
  disposable uv 0.13.10 tool installations; documented safe recovery without
  bypassing permissions or security controls.

### Fixed

- Phase 18 console walkthrough fixes: composer/status toolbar truncation at
  narrow widths, numbered model choices in plain and Rich modes, diff parsing
  that ignores header-like text inside open hunks, syntax highlighting that
  preserves source rows, explicit confirmation when `1` is entered at an
  approval, suppression of a misleading `Changes` line when path results
  already provide detail, an indeterminate `Working locally...  Ctrl+C
  cancels` state, token-rate reporting only from measured timed counts, scoped
  `--no-color` through a `ContextVar`, and cleanup of live streams and signal
  handlers in `finally` paths for both `perform` and `execute`.
- Phase 17 acceptance defect: the exact filename-less calculator task failed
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

- Phase 18/19 local Windows 11 x64 / Python 3.12.16 (Ollama 0.40.19, cloud
  disabled): `uv sync --locked`, `uv lock --check`, `uv pip check` (32
  packages compatible), Ruff lint/format, **222 tests passed at 92.16%
  coverage** against the 80% gate (`ui.py` 93%, `cli.py` 89%, `agent.py` 95%,
  `tools.py` 95%, `storage.py` 91%), scripted `benchmark.py` 7/7 and scripted
  `evaluate.py` 11/11 (90/90 assertions) passed on revision `8024b52`.
  Matched measurements on the same host improved `forgeai.cli` import from
  686.92 to 407.92 ms and first plain prompt from 984.12 to 696.18 ms; the
  richer Rich 80-column diff moved from 3.78 to 8.25 ms. Genuine Windows
  console sessions used disposable Git workspaces and installed
  `qwen3:1.7b` at 40/60/80/100/120 columns, covering welcome/status,
  completion, multiline/paste/history, model picker and invalid choice
  recovery, Markdown and measured usage, Plan, Build draft replacement,
  separate plan/write/command/test approvals, an observed passing unittest,
  diff, rejected then approved undo, sessions/resume, clear, confirmed forget,
  Enter rejection, exit/EOF, plain/reduced/`NO_COLOR` paths and real Ctrl+C
  interruption of streaming and an approved script. One forced mid-session
  console-buffer resize left stale text visible; fresh launches at each tested
  width were readable. Live model quality remained variable: alongside the
  successful bounded Build there were a wrong proposed filename, a blocked
  invalid directory request and an incomplete Markdown example. Linux/macOS
  live inference and GPU performance remain unverified.
- Hosted CI run `51907476567` on revision `8024b52` passed all three
  `verify` jobs (Windows, Ubuntu and macOS), including locked sync, Ruff
  lint/format, offline tests with the 80% coverage gate, scripted benchmark and
  evaluation, build, exact archive/release verification and isolated tool
  install, forced reinstall/upgrade and uninstall. Final Phase 19 tree
  verification, artifact hashes and CI run details are recorded in the
  external release handoff rather than tracked files.
- Phase 17 acceptance-defect validation (2026-12-26): `uv sync --locked`, `uv lock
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
  been exercised only on Windows 11 x64. Hosted CI covers offline tests, builds,
  release checks and isolated `uv tool install`/forced reinstall/uninstall on
  Windows, Ubuntu and macOS; live inference on Linux/macOS remains unverified.
  See [progress](docs/PROGRESS.md) and Actions for recorded runs.
- A GitHub prerelease tag `v0.1.0` is published; no PyPI package is published.
  Installation from the published GitHub wheel was verified on Windows 11.
  Installation from a package index (`uv tool install forgeai`) and `pipx`
  were not live-tested; the optional guided model download was mock-tested
  only. Isolated `uv tool install` from freshly built wheels with fresh caches
  passed locally on Windows and in hosted CI on Windows, Ubuntu and macOS.
- Interactive unit tests cover partial-stream recovery, cancellation and
  non-TTY fallback. Genuine Windows console sessions in Phase 18 exercised live
  streaming cancellation and interruption of an approved command. One forced
  mid-session console-buffer resize left stale text visible; fresh launches at
  the tested widths were readable. Interruption cannot undo effects that have
  already occurred, and descendant cleanup is best effort and not verified on
  every OS.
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
