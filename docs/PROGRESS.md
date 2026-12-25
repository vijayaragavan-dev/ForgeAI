# Development state

Read this first, then `git status -sb` and `git log -1 --oneline`. Phase numbers
refer to the private master specification. See [design and checks](DESIGN.md).

**Current:** Phase 14 GitHub publication and hosted CI verification complete.
The MIT license was applied to ForgeAI original code (`LICENSE`, Copyright (c)
2026 Vijayaragavan), package metadata and archive license checks were added,
and the reviewed source was published to the official public repository
`https://github.com/vijayaragavan-dev/ForgeAI` on `main` (publication commit
`2eadf8a`, platform-aware release-verification fix `46ac677`). The
pre-publication and final tracked-tree/reachable-history audits found no
credentials, keys, machine paths, private inventory, planning documents,
databases, environments or model weights; only expected synthetic test
markers, ignore/scanner patterns and documentation references were present.
Local pre-push gates passed (91 tests, 87.78% coverage, scripted benchmark 7/7,
Ruff, build and release verification); the Phase 13 live evidence remains
applicable because application source did not change. Hosted CI run
`51836818927` on
`46ac677` passed on all three operating systems: Windows ran 91 tests (87.78%,
31 locked dependencies), while Ubuntu and macOS each ran 90 tests with the one
Windows-only ignore test skipped (87.72%, 30 platform-applicable locked
dependencies). All three passed Ruff, scripted benchmark 7/7, build, exact
archive/release checks and isolated `uv tool install`/uninstall. No tag, GitHub
release or PyPI package was created.

| Phase | Changes and actual evidence |
|---|---|
| 0 | Reused external venv. Lock matches inventory; 14 environment checks, 3 tests, Ruff and wheel/sdist passed. |
| 1 | Updated AGENTS and ignores, wrote design map. Local-only model policy, hash-bound approvals and Windows-first test scope confirmed. Verified byte-identical inventory copy under platformdirs data/private; original ignored, awaiting permission to delete. |
| 2 | Added cli/config/model, entry point and tests. `uv run pytest` 7 passed, Ruff and build passed. Live Ask streamed LOCAL; missing model exit 3, invalid command 2. |
| 3 | Added workspace/context and tests; Ask includes bounded untrusted snippets. 25 tests and Ruff passed, including Windows link, traversal, nested ignores, binary and paging checks. |
| 4 | tools/changes/terminal/storage plus policy tests. 51 tests passed. SQLite snapshots precede mutation; commands restricted to reviewed Python, pytest and Ruff. Read-only Git rejects custom helpers. No OS isolation. |
| 5 | Added agent, CLI wiring and scripted tests. 58 tests passed; approved fixture wrote code and ran a real unittest. Live Qwen3 Ask read 43 from a synthetic file. |
| 6 | Agent/tools: detect unittest or pytest, propose verification, feed failure evidence back and check final file hashes. 60 tests passed including real failing pytest → scripted edit → passing pytest → rollback. Live coding evaluated separately in Phase 9. |
| 7 | storage/agent/cli plus test_storage: 63 tests passed. Outside-repo schema v1, single-writer lock, transactional events, interrupted reconciliation, retention, confirmed deletion, resume into fresh Ask without replay. |
| 8 | cli/test_cli interactive modes, model selection, session review, undo, no-color, interrupt paths. 66 tests passed (86% coverage); installed CLI denied non-TTY Build with exit 4. |
| 9 | `uv run pytest -q --cov=forgeai --cov-fail-under=80`: 80 passed (86.70%). Ruff lint/format passed. `uv run python scripts/benchmark.py` passed 7/7 scripted cases; `--live` exited 1, Qwen3 passed 4/7. Two syntax-gated programs not run, one empty reply. [Benchmarks](BENCHMARKS.md). |
| 10 | 0.1.0 metadata/lock; `uv sync --locked`, `uv lock --check`, `uv pip check` (32 compatible); 83 tests passed (86.57%); Ruff lint/format and scripted benchmark 7/7 passed. Added `setup`, private `doctor --json`, install docs and pinned CI workflow (not run). `verify_release.py --live` checked artifact hashes/contents, offline isolated wheel target with locked deps, console launcher, non-TTY denial and live Ollama setup/doctor on Windows. |
| 11 | Completed README (features, hardware, privacy, benchmark evidence, limitations), MIT-pending license status, CHANGELOG, CONTRIBUTING, SECURITY, release checklist/notes and issue templates. Final docs staged before rebuild; `verify_release.py --live` passed and a tracked/archive review found no private paths, credentials or private files. Pending: owner name/license confirmation, hosted Windows/Linux/macOS CI, online install, optional live download and publication authorization. |
| 12 | Diagnosed all live benchmark failures as model-output errors (not gate bugs) and an empty-reply retry that dropped the focused request. Controller request moved into the budgeted user message after task/untrusted context; per-target clauses and focused create/edit prompts added; repair guidance preserved after reads; empty plan/action retries bounded and request-preserving. No approval, containment, command or AST gate weakened. `uv sync --locked`, `uv lock --check`, `uv pip check` (32 compatible), 91 tests passed (87.78% coverage), Ruff lint/format and scripted benchmark 7/7 passed. Final recorded live `qwen3:1.7b` benchmark 7/7 exit 0 (two earlier same-revision reruns 6/7, `feature` AST gate; isolated feature 4/4: local sampling variance documented). Wheel/sdist rebuilt and `verify_release.py --live` passed. |
| 13 | Final release-readiness validation on revision `959aa0c`; no source changes required. Three additional independent full live suites (sequential, fixed logging wrapper around unmodified `scripts/benchmark.py`, no fixture/prompt/sampling changes) each passed 7/7: 21/21 case runs, 24/24 schema-valid calls, 66 approvals, 30 observed test passes, no error events, every non-read dispatch preceded by an approved approval; 5.04–9.73 tokens/s, wall 177.9–247.4 s per suite. Scripted benchmark 7/7; locked sync/lock/pip check (32 compatible), 91 tests at 87.78% coverage, Ruff lint/format passed. Final wheel/sdist built; `verify_release.py --live` passed; isolated `uv tool install` (fresh temporary cache/tool/bin dirs) CLI/setup/doctor/non-TTY/uninstall passed without touching default tool dirs. Supply-chain/privacy audit and protected inventory check passed (inventory unchanged; ignored/untracked private files excluded). Official `vijayaragavan-dev/ForgeAI` repository verified public and empty; local `origin` configured (read-only `ls-remote` empty), no push/tag/release/CI/publication. Recommendation: **CONDITIONAL** pending owner license/name/publication authorization, hosted CI and Linux/macOS verification. |
| 14 | Owner authorized MIT licensing of original code and source publication to `vijayaragavan-dev/ForgeAI`. Added `LICENSE` (Copyright (c) 2026 Vijayaragavan), SPDX/`license-files` metadata, versioned project URLs, updated release/license docs and third-party notices, and added `--tool-install` isolated clean tool-install smoke coverage to `verify_release.py` and CI. Pre-push `uv sync --locked`, `uv lock --check`, `uv pip check` (32 compatible), 91 tests at 87.78% coverage, Ruff lint/format, scripted benchmark 7/7, build, and `verify_release.py --live --tool-install` passed. Security audit of 44 tracked files and 14 reachable commits found no secrets, private paths, inventory, planning documents, databases or weights; existing private files remained ignored. PyPI checks: exact `forgeai` 404 (unregistered); existing `forge-ai` and `forgeai-local` projects noted; no PyPI publication. Source was published on `main` at `2eadf8a`. Hosted CI run `51835947568` passed Windows but failed Ubuntu/macOS because the release verifier required the Windows-only locked `colorama`; `46ac677` made locked-dependency verification platform-aware without weakening any check. Run `51836818927` then passed Windows (91 tests, 87.78%, 31 locked dependencies), Ubuntu (90 passed, 1 skipped, 87.72%, 30 applicable) and macOS (same POSIX counts), including Ruff, scripted benchmark 7/7, build, exact archive validation and isolated `uv tool install`/uninstall. A macOS job cancelled during runner queueing passed on rerun; the follow-up raised the workflow job timeout to 30 minutes for hosted queue delays and records these results. No tag, GitHub release or PyPI publish. |

Local milestone commits (0–13): `21a75fd`, `d67345e`, `4f50ac0`, `2aca872`,
`6e49262`, `ef49382`, `b3a8f54`, `464390b`, `0b9b193`, `680ff7a`, `49e2b7c`,
`3555d96`, `959aa0c`, `f07fff8`. Phase 14 publication commits on `main` and
`origin`: `2eadf8a` (MIT license, public docs, initial publication) and
`46ac677` (platform-aware release verification); the documentation/CI-record
follow-up is committed after them.

## Decisions

- Use native calls only. Limit tool offerings for explicit filenames, validate
  all requested paths and require approval for each creation. Only retry an
  empty response when there were no calls. A test repair cannot edit common
  test files. Refresh the Python bytecode search prefix to prevent stale tests.
- Reviewed [threat boundaries](DESIGN.md) and [dependency notices](../THIRD_PARTY_NOTICES.md).
  Tightened Git, script-hash and test-argument checks, Windows ignores, paging
  and split-token redaction. User-only retention prevents project-directed
  deletion of local undo data.
- On 2026-12-25, PyPI version JSON for the 31 locked third-party packages and
  Hatchling 1.33.0 reported no non-withdrawn advisories or yanked releases.
  A point-in-time metadata check cannot establish absence of vulnerabilities.
- Phase 14 applied MIT to original ForgeAI code using the verified GitHub owner
  identity (`Vijayaragavan` / `vijayaragavan-dev`). Original-code licensing is
  separate from third-party dependencies, Ollama and model weights. The
  tested `qwen3:1.7b` Q4_K_M variant was previously recorded as Apache-2.0;
  no model weights or model licenses are redistributed.
- Phase 14 PyPI checks: exact `forgeai` returned 404 (not a reservation);
  `forge-ai` exists (another AI coding agent) and `forgeai-local` exists
  (unrelated local learning/forecasting package); `forgeai-cli` and
  `forgeai-agent` returned 404. No trademark clearance is claimed and no PyPI
  publication was attempted. Evaluate naming before any future PyPI release.
- Phase 14 hosted CI showed that `colorama` is locked only for Windows
  (`sys_platform == 'win32'`). `verify_release.py` now compares installed
  metadata against the 31 locked registry packages on Windows and the 30
  applicable packages on POSIX, preserving exact version checks without
  weakening tests, coverage, packaging or security gates. After a macOS runner
  queue delay cancelled a queued job at 15 minutes, the workflow job timeout
  was raised to 30 minutes; the rerun passed.

## Open decisions and limits

- Official repository: `https://github.com/vijayaragavan-dev/ForgeAI`
  (`vijayaragavan-dev/ForgeAI`, `main`). Source is published and hosted CI
  passed for `46ac677`; no tags, GitHub release or PyPI package exists. Push
  was authorized, but release tags, GitHub releases, PyPI trusted publishing
  and public announcements still require explicit owner authorization.
- License: MIT applied to original code; `LICENSE` is present and package
  metadata/archives were verified. Third-party package notices remain in
  [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- Live inference is verified only on Windows 11 x64. Hosted CI passed offline
  checks, builds, release validation and isolated tool installation on Windows,
  Ubuntu and macOS for `46ac677`; Linux/macOS live inference and real-host
  Ollama setup are still unverified. Private local planning/inventory files are
  ignored and excluded from distribution.
- Offline release smoke installs the wheel alone (`--no-deps`) into a clean
  external target and supplies the applicable locked dependency versions
  verified in the existing dev environment (31 on Windows; 30 on POSIX because
  `colorama` is Windows-only). `verify_release.py --tool-install` and CI also
  test `uv tool install` of the wheel in temporary tool/bin/cache directories.
  Installation from a published package index (`uv tool install forgeai`),
  `pipx`, and the optional guided model download (mock-tested only) are not
  live-verified.
- A verified private vulnerability reporting channel is pending; use the
  owner's private channel until `SECURITY.md` names another process.
