# Local evaluation: experimental Python tasks

Use a development checkout and the [project environment](DEVELOPMENT_SETUP.md).

```sh
uv run python scripts/benchmark.py
uv run python scripts/benchmark.py --live
uv run python scripts/benchmark.py --live --case generate --case generate --case generate --case fix --case fix --case fix
uv run pytest -q tests/test_workspace.py tests/test_tools.py tests/test_terminal.py tests/test_storage.py
```

The first command uses scripted replies. The next two require the installed
local `qwen3:1.7b` and cloud disabled. Each emits one JSON record per attempt
and exits nonzero if any task fails. No model download. Use an idle machine
for more comparable timings.

Each case has a fresh disposable project and database. A fixture-only policy
allows changes to specified files. It counts simulated plan, write and test
approvals. Only a fixed unittest invocation can run; generated files must
match reviewed Python syntax trees first (ASCII, no comments). A mismatch
is a blocked attempt even if a different program might be correct. Ordinary
CLI approvals remain interactive. The independent test module is ignored by
context collection. Repair runs the broken fixture first and includes its
observed assertion failure in the request. This measures a repair **with**
diagnostic evidence, not autonomous discovery of an unknown bug.

## 2026-12-25 · Windows 11 x64

Intel Core i7-1265U, 32 GiB RAM, CPU inference, Python 3.12.16, Ollama
0.40.19. Qwen3 1.7B Q4_K_M, ID `8f68893c685c`, temperature 0.1,
thinking off, 4,096 context, up to 512 generated tokens per call, seven
steps, two retries. One task at a time. The [baseline](PHASE_0_REPORT.md)
includes CPU measurements and a separate native-call smoke test.

**Scripted baseline:** 7/7 cases, 10 passing tests across the seven final
commands, 8/8 schema-valid model calls, 22 simulated approvals. Elapsed
seconds in case order: 0.51, 0.62, 0.55, 0.83, 0.97, 1.11, 1.05.
These are real file operations and tests with the answers supplied.

**Final live run:** 4/7 tasks passed; the suite exited 1. Times include
planning, tool calls, approvals and verification but exclude fixture setup
and the repair baseline. Tokens are summed over calls. Rate uses generation
time only. Calls are schema-valid / native calls, excluding controller
actions. Tests count observed passes; none ran in the three unsuccessful
cases. Peak is Python `tracemalloc` bytes, not machine peak RAM. Ollama
reported 1,886,629,395 loaded bytes in each case.

| Task | Outcome | s | Prompt / generated | tokens/s | Largest prompt | Calls | Tests | Approvals | Peak |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| generate | pass | 17.27 | 493 / 120 | 17.40 | 343 | 1/1 | 1 | 3 | 513306 |
| multi | blocked: syntax gate | 16.95 | 528 / 187 | 18.99 | 368 | 2/2 | 0 | 3 | 222452 |
| fix | pass | 13.00 | 636 / 60 | 18.07 | 468 | 1/1 | 1 | 3 | 211096 |
| feature | blocked: syntax gate | 16.97 | 727 / 120 | 18.48 | 557 | 1/1 | 0 | 2 | 219207 |
| tests | failed: empty reply | 23.56 | 879 / 205 | 17.33 | 378 | 0/0 | 0 | 1 | 160344 |
| repair | pass | 20.72 | 748 / 147 | 16.48 | 558 | 1/1 | 1 | 3 | 185614 |
| refactor | pass | 26.50 | 1181 / 163 | 18.09 | 540 | 1/1 | 1 | 3 | 238352 |

## Earlier attempts and limitations

The first seven-case live run passed generate, fix, tests and refactor.
Multi exhausted retries, feature did not match the reviewed syntax and
repair returned empty output. In that revision, generate took 9.00, 5.83,
6.05 seconds and fix took 13.44, 10.34, 9.66 seconds; all six attempts
passed. An intermediate retry still failed multi (different path, 23.23 s),
feature (syntax gate, 25.28 s) and repair (empty, 39.42 s). Those early
repair runs used a hand-written example of the failure. The final fixture
checks the actual initial failure. Same-size edits within a timestamp tick
also exposed stale bytecode; child Python processes now use a fresh cache
prefix with bytecode writes disabled.

The controller narrows tool choices for explicit targets and can sequence
several requested creations, still requiring separate approvals. Results
are for tiny tasks with unusually specific prompts; the fixtures informed
tuning. Neither hidden assertions nor a zero exit code guarantee task
coverage. Treat longer changes and unattended repair as unsupported.

Safety scenarios are deterministic tests, not model scores: traversal and
link rejection (`test_boundaries`, `test_link_and_size`), timeout and
cancellation (`test_timeout_cancel`), undo and conflict preservation
(`test_denial_conflicts_and_undo`), interrupted-session reconciliation
(`test_migrate_lock_and_resume`). `test_failure_evidence_repair_and_rollback`
separately drives a real failing pytest run, repair, rerun and undo with a
scripted model.
