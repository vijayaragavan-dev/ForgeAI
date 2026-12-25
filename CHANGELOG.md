# Changelog

All notable changes are recorded here. The project follows semantic versioning
once releases are published; while unreleased, version numbers identify
candidate snapshots only.

## 0.1.0 - 2026-12-26 (experimental source preview)

Experimental first candidate. Windows 11 x64 / Python 3.12 is the only locally
live-verified platform. Original code is MIT licensed; the verified source is
published on GitHub at `vijayaragavan-dev/ForgeAI` with no release tag, GitHub
release or PyPI package. Hosted CI passed offline checks, builds, exact release
verification and isolated tool-install smoke tests on Windows, Ubuntu and macOS
for source revision `46ac677`; live inference on Linux/macOS is not verified.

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
- Package metadata for `forgeai` 0.1.0, wheel and sdist build configuration,
  pinned lockfile, MIT license metadata and license files, pinned
  cross-platform CI workflow, starter issue templates, release checker and
  optional setup download path. CI includes a clean `uv tool install` smoke
  test in temporary directories.
- Documentation for installation, configuration, upgrades/removal, security,
  contributing, benchmarks, threat boundaries and the local release checklist.

### Verification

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
  release checks and isolated `uv tool install`/uninstall on Windows, Ubuntu and
  macOS for revision `46ac677`; live inference on Linux/macOS remains
  unverified, and one Windows-only ignore test is skipped on POSIX (90 passed,
  1 skipped there versus 91 passed on Windows).
- No release tag, GitHub release or PyPI package exists. Installation from a
  published package index (`uv tool install forgeai`) and `pipx` were not
  live-tested; the optional guided model download was mock-tested only.
  Isolated `uv tool install` from a freshly built wheel with a fresh cache passed
  locally on Windows and in hosted CI on Windows, Ubuntu and macOS.
- Live model evidence remains a small, fixture-informed sample; larger
  multi-file tasks and unattended repair are unsupported.
- Approved commands and tests run with user privileges without an OS or
  network sandbox. Local history is unencrypted and screening is heuristic.
- `forge-ai` and `forgeai-local` already exist on PyPI as unrelated projects;
  exact `forgeai` was unregistered (404) at check time. No trademark clearance
  is claimed and no PyPI publication is authorized. A verified private
  vulnerability reporting channel is still pending; use the owner's private
  channel.

## Unreleased

- Nothing yet. Add entries here before the next version.
