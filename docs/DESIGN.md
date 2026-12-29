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

## Phase 22 controller contract

- `task.py` derives hints only from user text. Direct questions get no
  workspace context or tools. An explicitly requested read tool is the only
  tool offered and must produce evidence; supplied-context-only requests stay
  tool-free. Explicit paths avoid a full walk; project-wide questions still use
  bounded discovery. Classification is heuristic, not permission. Static
  top-level Python imports are candidates, never executed. A content digest
  keys the bounded snippet cache. Context snippets are JSON-quoted untrusted
  data; keep recent native exchanges intact, summarize dropped statuses as
  data, and reserve output plus 128 tokens of framing. Input cost is an
  estimate, not a tokenizer.
- `model.py` checks local metadata for every request. Prefer `/api/show`
  `thinking.values`; on older servers only, use the reported architecture
  or family for the known level-based exception to boolean controls. `auto`
  prefers false, then low, otherwise the server default. Explicit `off`,
  `on`, `low`, `medium`, `high` must be supported (`off` on non-thinking
  models omits the parameter). Use `forgeai doctor --json` to inspect the
  resolved request. User TOML: `reasoning_effort = "auto"` and
  `generation_limit = 512` by default. Generation accepts 128–4096 tokens
  with at least 1024 left for input/framing. Projects can only lower limits.
- The approved plan stays fixed. Order dependencies before dependents,
  specify verification, and distinguish reported step progress from evidence.
  A failed verification may narrow the next step to reread, correct, retest
  within the existing retry and step limits. No new authority follows from
  that revision. A recognized single malformed request can be corrected
  before dispatch. Malformed batches, duplicates and denials stop the task.
- Tool descriptions and concrete wire types guide generation. Strict field,
  range, path, mode and approval checks remain authoritative. A correction
  offers just the original tool, requires exactly one new complete call and
  reports only schema-defined fields and constraints. Never synthesize
  missing arguments, coerce numbers, normalize paths or execute JSON prose.
  Sequential calls proceed from complete observed tool exchanges.
- For focused creations, read-bound edits and unfiltered literal lookups,
  show only the fields needed for that call. Never strip a supplied hash
  or substitute a different path. Search uses single-line literal data,
  case-sensitive by default, and a separate workspace path glob. Validate
  file/directory scope with the same path guards as reads. For unambiguous
  explicit literal/path-only requests check the query before dispatch and
  release filenames only after matching them to a result. No match means
  no hit in the bounded scan, not proof of absence.
- Plan generation uses a tool-free `{"steps":["..."]}` response. Require
  1–8 nonblank, printable, single-line steps of at most 240 characters;
  reject sensitive text and protocol markers, including escaped markers.
  Check explicit step counts, direct named prerequisites and simple
  numeric verification goals. Fail on recognized cycles. These are
  conservative language patterns, not a proof of semantic correctness.
  Only validated steps
  reach display or approval. Recheck edited steps without model retries.
  Within a plan or action, empty, malformed and truncated generations share
  the configured retry allowance. Untrusted rejected text never becomes
  correction instructions.
- Compile proposed Python as decoded text before diff approval, without
  importing or executing it. A focused syntax correction must precede
  dispatch and use the same tool and target. A declined diff stops the task.
  Verify approved file hashes before and after command approval and before
  completion. Recheck syntax before tests. Report partial completion for
  missing directly requested edits, undone
  writes or absent post-change passing tests. Passing tests alone cannot
  establish arbitrary semantic requirements. See `test_intelligence.py`
  and `test_reasoning.py` for controlled failures and privacy checks.

## Phase 23 · planning, proposal checks and evidence

`task.understand` builds a bounded brief from the request: objective, scope,
named files, direct edit requirements, test protections, risks, acceptance
checks and explicit answer constraints. This costs no model request. A brief
is advisory; the original task remains in the context window. The controller
keeps the `steps` plan schema and checks explicit prerequisites, count and
observable numeric results, duplicate actions, obvious conflicts with test
preservation, and provider order where a direct import between named files
was observed. Check edited steps again before authorization. Contradictory
prerequisites stop planning. Generic steps can still omit details.

Reasoning adaptation is controller-side. Use compact instructions when the
model does not advertise thinking, thinking is off, or the generation limit
is at most 512 tokens. For a compact plan with explicit constraints, keep
the order, count, requested check and test protections in the prompt. Other
plans can use the fuller brief with requirements, acceptance checks and
risks. Both paths use the same plan validator. The model adapter still owns
thinking controls, including explicit user choices. No extra speculative
thinking call, hidden reasoning replay, model-name routing or automatic
escalation of effort.

For tool-free Ask answers with recognized output constraints, buffer text,
check e.g. case, separators, numeric order or word limits and retry with a
controller-authored issue. Never send rejected text back as instructions.
Format checks do not establish the truth of an answer. For example, a
sorted numeric list can still omit an input or contain an extra number.

In Ask, an explicit no-tools request such as “Use the supplied context for
handoff.md. Return only the area code. No tools.” has a stronger check.
Read the single named file through the workspace guard and
match a whole `key: scalar` line. Reject missing, duplicate or complex
values. Put only that line in the untrusted data block; omit other lines,
project guidance and earlier turns. Require the answer to match the observed
value (including any requested case conversion) before emitting it. This
verifies correspondence to a field, not the trustworthiness of the source.
General summaries and free-form questions have no such guarantee.

For two to four existing files each explicitly targeted, order known
providers first. Offer one read at a time, then one bound edit per target,
then verification. Failed checks allow rereading only the affected files
before another edit. Require separate approval of each exact diff and command.
Validate ordered new-file batches before their first diff; this does **not**
make multiple writes atomic. A later refusal, cancellation or failure can
leave earlier checkpointed changes. Report those and inspect before resuming.

Draft checks use the workspace guard, observed hashes and unique fragments.
Parse JSON and TOML and compile Python without executing it. For focused code
changes, identical Python structure can flag a formatting-only draft; it
never proves correctness or permits approval. Explicit comment or formatting
work remains possible. Check direct `from` imports against simple static
bindings in observed or approved modules; skip dynamic or unknown exports.
Pending callers may follow renamed providers. Recheck the approved group
before tests and completion. This bounded check looks at top-level `from`
imports, not function signatures, argument types or behavior. It cannot
validate dynamic imports, every interface or test coverage.

The same per-action retry allowance covers incomplete, empty, malformed,
format and draft corrections. A project-wide listing can correct a named
regular file mistakenly used as its directory **before dispatch**; the
correction must use the explicitly requested project root. The final empty
focused edit retry can offer `write_file` for a fully read file of at most
600 bytes and 30 lines. Require the exact observed `expected` hash and
preserve top-level Python definitions. No conversion of prose to calls,
substitution of arguments or retry of a denial. See `tests/test_phase23.py`.

## Startup, workspace and installer contract

- `startup.py` coordinates `FIRST_RUN`, `SETUP_REQUIRED`,
  `WORKSPACE_SELECTION_REQUIRED`, `RECOVERY_REQUIRED`, `RUNTIME_UNAVAILABLE`,
  `MODEL_MISSING`, `CANCELLED` and `READY`. Completion state is a convenience,
  never authority to skip checks. Only verified readiness admits a prompt.
- `runtime.py` checks the fixed loopback service, serializes managed startup,
  probes again under the lock and passes cloud-disabled settings to the child.
  An ownership record alone never authorizes termination. Downloads are
  separate setup decisions; status and progress reflect observed events.
- `config.py` validates schema 1 and previous flat TOML. `setup_state.py`
  stores completion and bounded recents outside projects. Revalidate paths on
  selection. Deny home, roots, protected locations and private-state overlap.
- No-project Ask uses no workspace, project session, snippets or tool schemas.
  A bounded previous exchange is untrusted input. A successful switch clears
  task context, plans and approvals, resets mode and rebinds session and undo
  operations to the new root. Shared input recall grants no permissions.
- `installer.py` stages application files and tracks per-user integration
  independently of `installer_gui.py`. Refuse unrecognized app tree contents.
  Match ownership before removing registration, PATH or shortcut entries.
  Optional data cleanup targets known files only, with separate consent.
  See `test_startup.py`, `test_runtime.py`, `test_config.py`, `test_cli.py`,
  `test_workspace.py` and `test_installer*.py`. Real Windows installation
  remains a separate release check.

## Terminal contract

- `cli.py` owns the command loop, mode and selected tag. Startup checks
  local metadata once; repainting the composer only reads cached state.
  `/status` and `/doctor` refresh it. The model adapter checks again at
  inference time. A status indicator cannot grant access.
- `ui.py` owns prompt editing, themes, sanitized Markdown, diff presentation
  and text fallbacks. Use normal terminal scrollback and an input-time status
  line. The live response is transient, refreshed on incoming text, and
  committed once. Narrow or unsuitable terminals can skip live redraws.
  Non-interactive bare invocation prints help.
- A plan, each mutation, each command and each undo are distinct decisions.
  An interactive plan draft may be replaced **before** approval. The accepted
  steps, rather than inferred filenames in the display, define that plan.
  Use the original proposal for execution. Never reconstruct instructions
  from rendered text. Approval requires `yes` after the last diff page;
  `1` opens a confirmation, Enter rejects. Auxiliary inputs have no recall.
- `Agent` emits lifecycle events and measured usage; `Registry` reports
  execution only after the relevant checks. A completed tool is not proof
  that the task succeeded. Reported step status is separate from observed
  command exits, test counts and checkpoints.
- Ctrl+C sets a per-task cancellation event and interrupts the controller.
  Restore the previous signal handler and clear transient rendering on exit.
  Stop the active command where possible; never promise cancellation reverses
  an earlier write. Session IDs are opaque to callers; new IDs have a UTC
  timestamp and random suffix. A legacy ID still resolves in its own workspace.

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
case. Twenty independent cases cover direct reasoning and format constraints,
context-only instruction resistance, dependency-ordered planning, explicit tool
selection, failing-test repair feedback and the original file/test/recovery/
boundary tasks. Held assertions remain ignored by workspace access and are
checked unchanged.

The evaluator is a second fixture-only policy layer, not a bypass: production
containment, schema validation, approvals, hash checks and command policy still
run. Only reviewed target source bytes for the current case and an exact
`python -m unittest discover` proposal on a tree matching one reviewed state are
eligible for approval. Arbitrary programs and other commands are rejected under
fixture policy without executing them. Scripted mode verifies the harness
offline; live mode records genuine per-task outcomes and resource measurements
without selective reruns or fixture edits. `--comparison` fixes 8,192 context,
1,024 generated tokens, temperature `0.0` and automatic reasoning effort.
Records carry protocol metadata and distinguish refused attempts
(`policy_rejections`) from unauthorized effects (`security_violations`), plus
unnecessary calls, retries, repair revisions, assertion counts, elapsed time
and nullable token usage. Aggregates micro-average observed counts only; absent
runtime usage remains unknown rather than zero.
