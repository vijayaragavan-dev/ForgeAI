# Changelog

All notable changes to this local ForgeAI project are recorded here. The
project follows semantic versioning once releases are published; while
unpublished, version numbers identify local release candidates only.

## 0.1.0 - 2026-12-26 (local pre-release)

Experimental first local candidate. Windows 11 x64 / Python 3.12 is the only
locally verified platform; the official public GitHub repository exists but is
empty, and hosted CI, package-index publication and the final license are
pending.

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
  pinned lockfile, pinned cross-platform CI workflow (not yet run), starter
  issue templates, release checker and optional setup download path.
- Documentation for installation, configuration, upgrades/removal, security,
  contributing, benchmarks, threat boundaries and the local release checklist.

### Verification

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
  target using 31 version-verified locked dependencies, ran isolated CLI,
  console launcher and non-TTY checks, and passed live setup/doctor checks.

### Known limitations and pending work

- Linux and macOS hosted CI and installs are unverified; the official public
  GitHub repository is empty, so no workflow has run.
- Installation from a published package index (`uv tool install forgeai`) and
  `pipx` were not live-tested; the optional guided model download was
  mock-tested only. Isolated `uv tool install` from the final local wheel with a
  fresh cache passed on Windows.
- Live model evidence remains a small, fixture-informed sample; larger
  multi-file tasks and unattended repair are unsupported.
- Approved commands and tests run with user privileges without an OS or
  network sandbox. Local history is unencrypted and screening is heuristic.
- MIT is proposed for original code pending owner confirmation; no `LICENSE`
  file exists yet. The final package name and publication remain pending
  explicit owner authorization: no push, branch, tag, GitHub release, hosted CI
  run or PyPI upload exists.

## Unreleased

- Nothing yet. Add entries here before the next version.
