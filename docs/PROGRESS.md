# Development state

Read this first, then `git status -sb` and `git log -1 --oneline`. Phase numbers
refer to the private master specification. See [design and checks](DESIGN.md).

**Current:** Phase 1 complete; next implement Phase 2 CLI, config and adapter.
Pending: 2–11. Latest verified baseline: `21a75fd`.

| Phase | Changes and actual evidence |
|---|---|
| 0 | Reused external venv. Lock matches inventory; 14 environment checks, 3 tests, Ruff and wheel/sdist passed. |
| 1 | Updated AGENTS and ignores, wrote design map. Local-only model policy, hash-bound approvals and Windows-first test scope confirmed. Verified byte-identical inventory copy under platformdirs data/private; original ignored, awaiting permission to delete. |

## Open decisions and limits

- Initial Qwen3 1.7B Apache-2.0, Coder 3B research-only and DeepSeek v1.0
  licenses checked against exact manifests/installed license layers. No weights distributed.
- PyPI `forgeai` JSON returned 404 (not reservation or trademark clearance);
  `forgeai-local` exists. GitHub has many matches and `gh repo view ForgeAI`
  resolves for the signed-in account. Never overwrite it. Confirm final name,
  original-code license and publication with owner. No remote configured.
- Windows only verified. Private master and inventory excluded from distribution.
