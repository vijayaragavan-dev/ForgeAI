# Development state

Read this first, then `git status -sb` and `git log -1 --oneline`. Phase numbers
refer to the private master specification. See [design and checks](DESIGN.md).

**Current:** Phase 12 local release-candidate stabilization complete (0.1.0,
Windows verified). Focused controller prompts, per-target task clauses, repair
state retention and bounded empty-reply retries fixed the diagnosed live
failures without relaxing reviewed-AST or approval gates. Final recorded live
benchmark passed 7/7; two earlier full reruns of the same revision scored 6/7
with `feature` blocked at the reviewed-AST gate (local sampling variance).
Hosted CI, other operating systems, final name/license and publication await
owner authorization; no remote, tag or package publication. Prior gate:
`3555d96`.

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
- PyPI `forgeai` JSON returned 404 (not reservation or trademark clearance);
  `forgeai-local` exists. GitHub has many matches and `gh repo view ForgeAI`
  resolves for the signed-in account. Never overwrite it. Confirm final name,
  original-code license and publication with owner. No LICENSE file, remote,
  tag or published package exists. MIT is proposed only; see
  [release checklist](RELEASING.md).
- Windows only verified; Linux/macOS jobs are configured but hosted CI has not
  run. Private master and inventory excluded from distribution.
- Offline release smoke installs the wheel alone (`--no-deps`) into a clean
  external target and supplies the 31 locked dependency versions verified in
  the existing dev environment. Online `uv tool install` resolution and the
  optional guided model download (mock-tested only) are not live-verified.
