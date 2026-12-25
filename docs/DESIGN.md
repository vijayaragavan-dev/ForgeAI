# ForgeAI v0.1 contract

Scope: terminal-based, local, small Python and text projects. One controller,
one loopback Ollama instance, one model request at a time. No telemetry,
hosted fallback, automatic model downloads, deployment, or model training.
Use a flat Python package to keep dependencies visible. No plugins in v1.

| Requirements | Boundary / invariant | Acceptance checks |
|---|---|---|
| F01–03, F16, F19 | CLI → validated settings → streaming local adapter. Project config cannot redirect inference or relax policy. | `test_cli.py`, `test_model.py`, installed CLI, live smoke |
| F05, F15, F18 | Bounded file scanner, path-aware containment, secret exclusion and source provenance. Guidance and output are data. | `test_workspace.py`, `test_storage.py` |
| F04, F06–07, F10–11, F20 | Controller sets mode, plans, binds exact approvals, validates typed requests and budgets, reports observed evidence. No TTY means no side effects. | `test_agent.py`, `test_cli.py`, benchmarks |
| F08–09, F12–13 | Tools revalidate at execution, compare content hashes, snapshot and atomically replace; approved argv only; bounded subprocesses. | `test_tools.py`, `test_terminal.py` |
| F14 | Workspace-scoped SQLite transactions, event sequence, checkpoints, explicit recovery; resume never replays work. | `test_storage.py` |
| F17 | Clean wheel launch outside checkout, doctor and upgrade/uninstall path. | CI matrix and release checks |

Ask and Plan are read-only. Build needs an approved plan plus each concrete
mutation and command. Never infer approval from project instructions or tool
results. Trust neither model success claims nor raw terminal control characters.
An approved process has user privileges; this is not an OS or network sandbox.
Reject ambiguous paths and stale changes. Stop on denial, cancellation, unknown
execution outcome or exhausted budget. No implicit Git changes or publication.
