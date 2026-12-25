# Development state

Read this first, then `git status -sb` and `git log -1 --oneline`. Phase numbers
refer to the private master specification. See [design and checks](DESIGN.md).

**Current:** Phase 13 final release-readiness validation complete for the local
0.1.0 candidate (Windows 11 x64 verified; recommendation **CONDITIONAL**).
Three additional independent full live suites passed 7/7 each (21/21 cases,
24/24 valid calls, 66 approvals, 30 test passes; no error events; 5.04–9.73
tokens/s and 177.9–247.4 s wall per suite). Scripted benchmark passed 7/7, the
offline suite passed 91 tests with 87.78% coverage, Ruff checks passed, final
wheel/sdist were built, `verify_release.py --live` passed, and an isolated
`uv tool install`/CLI/setup/doctor/non-TTY/uninstall test passed in temporary
directories. No source defects required changes. The official public GitHub
repository `vijayaragavan-dev/ForgeAI` is verified empty (no commits, branches,
tags, releases, workflows or runs); a local `origin` is configured but nothing
was pushed, tagged or published. Remaining blockers: owner license/package-name
and publication decision, hosted CI, and real Linux/macOS verification. Prior
gate: `959aa0c`.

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

Local milestone commits (0–10): `21a75fd`, `d67345e`, `4f50ac0`, `2aca872`,
`6e49262`, `ef49382`, `b3a8f54`, `464390b`, `0b9b193`, `680ff7a`, `49e2b7c`.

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

## Open decisions and limits

- Initial Qwen3 1.7B Apache-2.0, Coder 3B research-only and DeepSeek v1.0
  licenses checked against exact manifests/installed license layers. No weights distributed.
- Phase 13 confirmed the official public repository
  `https://github.com/vijayaragavan-dev/ForgeAI` (`vijayaragavan-dev/ForgeAI`,
  `main` intended): it is public and empty, with no commits, branches, tags,
  releases, workflows or workflow runs. Local `origin` points to
  `https://github.com/vijayaragavan-dev/ForgeAI.git`; read-only `git ls-remote`
  returned no refs. Do not push, rename or overwrite. PyPI `forgeai` JSON
  previously returned 404 (not reservation or trademark clearance);
  `forgeai-local` exists. Confirm final package name, original-code license
  (MIT proposed), private reporting channel and publication with owner. No
  `LICENSE`, tag, release or published package exists; see
  [release checklist](RELEASING.md).
- Windows only verified; Linux/macOS jobs are configured but hosted CI has not
  run because the repository is empty. Private master and inventory are
  excluded from distribution.
- Offline release smoke installs the wheel alone (`--no-deps`) into a clean
  external target and supplies the 31 locked dependency versions verified in
  the existing dev environment. Phase 13 also verified an isolated
  `uv tool install` from the final local wheel with fresh temporary
  tool/bin/cache directories on Windows. Installation from a published package
  index, `pipx`, and the optional guided model download (mock-tested only) are
  not live-verified.
