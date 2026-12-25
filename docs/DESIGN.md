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
| F01–03, F16, F19 | UI presentation and prompt history hold no authority. Approvals and plan edits remain single-callback and exact; prompt history is sanitized, bounded and outside the workspace; plain/fallback input preserves non-TTY restrictions. | `test_ui.py`, `test_cli.py`, Windows TTY smoke test |

Ask and Plan are read-only. Build needs an approved plan plus each concrete
mutation and command. Never infer approval from project instructions or tool
results. Trust neither model success claims nor raw terminal control characters.
An approved process has user privileges; this is not an OS or network sandbox.
Reject ambiguous paths and stale changes. Stop on denial, cancellation, unknown
execution outcome or exhausted budget. No implicit Git changes or publication.

## Threat review

- Repository files, instructions, model text, tool requests, summaries and
  process output are data. No code extraction from prose. Only complete native
  calls are dispatched. Denials terminate the task. Malformed or incomplete
  streams cannot commit pending requests.
- The selected local directory, trusted application installation, OS account,
  Git executable, Python interpreter and loopback Ollama service form the
  trust boundary. Metadata checks, fixed host, disabled redirect/proxy
  handling and an explicit non-secret SDK header limit accidental forwarding.
  A hostile local service or compromised account is outside this boundary.
- Paths are checked component by component. Special files, links, Windows
  device aliases and sensitive names are refused. Ignore matching is scoped;
  conservative exclusions may hide ordinary content. Paths and before hashes
  are rechecked after preview. Atomic replacement is per file. External
  processes racing the final filesystem operation are not isolated.
- Git is limited to ordinary local repositories, filtered visible paths
  and read-only status/unstaged diff. Reject helper configuration, avoid
  optional locks, external diffs and lazy fetching. Omitted files, deleted
  paths, staged changes in diff, and custom worktrees limit this view.
- Commands use explicit argv, limited inherited variables, stdin closed,
  bounded output and deadlines. Script approval includes the entry file hash;
  imported files and test collection can still change. Descendant cleanup
  is best effort. A trusted user must review the workspace before running
  tests. No automatic replay, sandbox, or network containment.
- Local history includes tasks, summaries, paths and undo bytes. It is not
  encrypted. Screening is heuristic; it cannot identify all secrets. Retention
  is user-controlled; a project cannot shorten it to remove undo history.
  Recovery preserves ambiguous records for manual review.
- Prompt history is a separate per-user text file outside the workspace. It is
  sanitized on load and save, capped at 1 MB, kept private where supported,
  and skipped for symlinks, hardlinks or oversized files (memory-only
  fallback). It is not encrypted and is not deleted by `/forget` or `/clear`;
  a user can delete it manually. The UI layer never grants authority:
  approvals still pass through the tool registry's single confirmation callback
  and require the exact text. Markdown rendering disables terminal hyperlinks
  and uses plain rendering for non-TTY or `NO_COLOR` output.

## Evaluation contract

`scripts/evaluate.py` drives the real controller, registry, workspace, SQLite
store and (in live mode) loopback model against a fresh disposable project per
case. It uses no fixture-only policy and no reviewed-AST override; approvals are
offered by the production registry and accepted or denied by a recording
callback bound to each exact proposal. Held assertions are ignored by workspace
access and checked unchanged. Scripted mode verifies the harness offline without
claiming model capability; live runs record genuine per-task outcomes and
resource measurements without selective reruns.
