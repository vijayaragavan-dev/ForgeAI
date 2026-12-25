# Development state

Read this first, then `git status -sb` and `git log -1 --oneline`. Phase numbers
refer to the private master specification. See [design and checks](DESIGN.md).

**Current:** Phase 8 complete; next run benchmarks and harden observed failures.
Pending: 9–11. Prior gate: `464390b`.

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

## Open decisions and limits

- Initial Qwen3 1.7B Apache-2.0, Coder 3B research-only and DeepSeek v1.0
  licenses checked against exact manifests/installed license layers. No weights distributed.
- PyPI `forgeai` JSON returned 404 (not reservation or trademark clearance);
  `forgeai-local` exists. GitHub has many matches and `gh repo view ForgeAI`
  resolves for the signed-in account. Never overwrite it. Confirm final name,
  original-code license and publication with owner. No remote configured.
- Windows only verified. Private master and inventory excluded from distribution.
