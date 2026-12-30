# Development state

Read this first, then `git status -sb` and `git log -1 --oneline`. Phase numbers
refer to the private master specification. See [design and checks](DESIGN.md).

## v0.2.0 CyberForge Edition publication · 2026-12-30

**Status: Experimental Preview published as a GitHub prerelease on
2026-12-30.** The owner explicitly authorized this limited prerelease with
transparent disclosure that genuine clean Windows x64 interactive acceptance
remains pending. It is not production-ready software.

- Release:
  [ForgeAI v0.2.0 — CyberForge Edition](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0)
  (`draft=false`, `prerelease=true`, published `2026-12-30T13:25:13Z`).
  PR #1 was merged and `main` was fast-forwarded to release commit
  `ebe5df6cff728a9401e03e5d52084fd0b4a3f5ba`. Annotated tag `v0.2.0` (tag
  object `30eb3140a5d549918312229c96e18f5c1f534880`) peels to that commit.
- Published assets: unsigned `ForgeAI-Setup-v0.2.0-windows-x64.exe`
  (41,398,476 bytes, SHA-256
  `6bf2530f40f8ee4df52a91a7290fc53e984edad3a32512318f1435ac0fc498f7`),
  `forgeai-0.2.0-py3-none-any.whl` (223,526 bytes,
  `467dead272602c2cb61276cca4263d903c650d3e25240b111b9f5453a5ece751`),
  `forgeai-0.2.0.tar.gz` (2,172,081 bytes,
  `c6cf0e320aa717ad90956ed58f3d5d3222431b8ed081d97aaad1c4ab6cfd9b92`) and
  `SHA256SUMS.txt` (290 bytes,
  `cf4162fcd4b9394c73ca1e39e3186a9114e6feb13fdcdd144d16032595a14b4c`).
- Public post-publication verification (anonymous HTTPS, no GitHub auth)
  returned the release page/API with the exact title and prerelease status,
  downloaded all four assets into a fresh temporary directory, and matched
  sizes, SHA-256 values and manifest entries. Wheel and source archive
  metadata identify `0.2.0`; the installer is PE/`MZ` and `NotSigned`.
  Anonymous tag lookup confirms the annotated tag object and peeled release
  commit. The v0.1.0 release, tag and three assets are unchanged. Download
  verification is not clean-machine installation evidence.
- README (through the required download button, genuine CyberForge
  screenshots and release-status sections) and release-related docs were
  updated on `main` in a separate documentation commit after publication;
  final commit and CI evidence are recorded in the external handoff.
- Remaining limitations: genuine clean Windows x64 interactive acceptance is
  pending; small local-model accuracy varies; approved commands are not
  sandboxed; local history is unencrypted; the installer is unsigned; Linux,
  macOS and GPU live behavior is unverified; initial ForgeAI/Ollama/model
  downloads need internet. PyPI, WinGet, paid services, new model experiments
  and public announcements remain unauthorized and were not performed.

## v0.2.0 CyberForge Edition integration and pre-publication preparation (historical) · 2026-12-30

**Status at this checkpoint: Experimental Preview release candidate, locally
verified and prepared; not yet published.** It was later merged and published
as a GitHub prerelease, as recorded in the publication section above; the
owner authorized the prerelease with genuine clean Windows x64 interactive
acceptance still pending.

- Resumed the existing merge of UI tip `8a799ed` (implementation `404eacc`)
  into engine `ae323e6` on `release/v0.2.0-integration` (base `4819d68`) and
  completed merge commit `c3c6edf`. Retained engine version `0.2.0`, security
  and permission code, and the root README archive rule. Both interfaces use
  one shared controller. `main` remains at `ae323e6`; the original
  `feature/cyberforge-ui` remains at `8a799ed`; at that merge point nothing
  was pushed, tagged, released or published (the branch was later pushed and
  PR #1 opened as recorded below). Protected v0.1.1 artifacts were reverified
  unchanged. See [integration contract](UI_INTEGRATION.md).
- Dependencies and packaging: the 42-package lock and 41 installed packages
  are compatible; Textual 8.2.8 and MIT transitive dependencies `linkify-it-py`
  2.2.3 and `mdit-py-plugins` 0.8.0 are the only new distributions. The frozen
  application includes the CyberForge stylesheet, Textual data/metadata,
  `python312.dll`, dependency notices and runtime. Strict archive/installer
  verification and Windows acceptance version checks were updated.
- Combined offline verification (Windows 11 x64, Python 3.12.16):
  **616 passed, 1 skipped, 85.60% coverage** in 195.58 s (skip: Windows ZIP
  path normalization); **62** separate offline research checks passed; Ruff
  lint/format passed (111 files). Scripted benchmark **7/7**; fixed scripted
  evaluation **20/20** (156/156 assertions, 19/19 valid calls, 41 model calls,
  no unnecessary calls/retries/security violations, one repair revision, one
  policy rejection, 19.608 s); separate scripted variations **4/4**. A
  temporary combined wheel/sdist passed strict archive, isolated-wheel,
  stylesheet, launcher, help, config and non-TTY checks with 40 locked
  dependencies.
- Windows packaging and terminals: built unsigned
  `ForgeAI-Setup-v0.2.0-windows-x64.exe` (about 41.4 MB) with PyInstaller
  6.22.3 carrying a verified 128-file payload (about 51 MB uncompressed).
  The real frozen executable started/exited cleanly at 40, 60, 80, 100 and 120
  columns (40 in dedicated `conhost.exe` consoles because Windows Terminal
  enforces 46); verified ASCII at all five, classic `--ui classic`
  startup/`/status`/`/exit` at all five, reduced color at all five, plain at
  100 and `NO_COLOR` at 60. Verified offline recovery at 100 with Ollama
  stopped (Escape exits 0 without writing `setup.json`), refusal of the
  missing-model download (inventory unchanged), and a real local-model chat
  answer at 120. Genuine unsigned installer preflight rendered and closed
  without installing.
- Bounded local live verification through the real shared controller and
  `CyberForgeApp` with cloud-disabled `qwen3:1.7b`, disposable synthetic
  workspaces and isolated state: Build at 120 (seven-step reviewed plan,
  exact approvals, hash-bound `pairs.py` edit, approved
  `python -m unittest discover`, two passing tests, verified `/diff`, clean
  exit, 49.81 s); general chat/model picker/multiline/workspace guard,
  correct `enumerate(..., start=1)` answer, cancellation and post-cancel
  workspace switch; repository explanation, three-step dependency plan,
  session browser read-only restore and context clearing at 100; unsafe
  compound request blocked with outside marker unchanged; missing/cancelled
  model selection at 80. Full details are in [UI_INTEGRATION.md](UI_INTEGRATION.md)
  and [BENCHMARKS.md](BENCHMARKS.md).
- Release preparation: staged the unsigned installer, wheel, source archive
  and checksum manifest locally without touching v0.1.1; a private
  simulated-Windows-backend lifecycle check covered v0.1.1 install, v0.2.0
  upgrade, repair, fresh install and removal with user-data/model sentinels
  preserved (not genuine OS installation evidence). Added 17 reviewed genuine
  v0.2.0 captures to `docs/screenshots/` with provenance in
  [UI_INTEGRATION.md](UI_INTEGRATION.md#9-genuine-v020-captures); the 12
  `docs/ui/screenshots/` fixtures remain labelled synthetic demos. Updated
  README, changelog, security, contribution, installation, release, setup,
  integration, benchmark and UI documentation. All 28 tracked PNGs pass the
  private-data scan.
- **Open items at preparation time:** genuine clean Windows x64 interactive
  acceptance with no preinstalled ForgeAI/Python/uv/Ollama/weights and one
  consented fresh `qwen3:1.7b` download was pending. On this workstation
  `WindowsSandbox.exe` was unavailable, Hyper-V `Get-VM` required permission,
  and WSL exposed only `docker-desktop`; no authorized clean environment was
  available. Hosted CI passed the checks on PR #1. Linux/macOS/GPU live
  behavior remained unverified. At this checkpoint the branch was pushed and
  PR #1 was open against `main`; no merge, tag, GitHub release, PyPI/WinGet
  publication or announcement had been made. The owner later authorized and
  completed the experimental prerelease recorded in the publication section
  above; clean Windows acceptance and cross-platform live checks remain open.
- AgentMemory: integration checkpoint
  `mem_my9odpih_b2ac6cee3ce4` was saved to local fallback storage; the
  configured server at `http://localhost:3111` did not confirm saves and does
  not read fallback files. Verification and release-preparation checkpoints
  follow the same separate fallback procedure and are listed in the handoff.
  Git and tracked documentation are authoritative meanwhile.

## Phase 24 · v0.2.0 engine readiness · 2026-12-29

- Completed the focused v0.2.0 readiness pass without new controller tuning,
  model downloads, UI merge or release actions. Updated version metadata and
  lockfile to `0.2.0` (with setup User-Agent and tests), documented the engine
  state and the UI integration contract, and kept schema 1 settings/history,
  the approved dependency set, `qwen3:1.7b` default local-only inference and
  research-only `gpt-oss:20b` unchanged.
- Offline verification on Windows 11 x64 / Python 3.12.16: `uv lock --check`,
  `uv sync --locked`, `uv pip check` (38 packages compatible), **590 passed,
  1 Windows ZIP skip, 85.47% coverage** (80% gate), Ruff lint/format clean,
  scripted benchmark **7/7**, scripted fixed evaluation **20/20, 156/156
  assertions, 19/19 valid calls**, zero unnecessary calls and zero security
  violations (one expected policy rejection), separate scripted variations
  **4/4**, and package build verification in a temporary directory.
- Selected local live checks on the verified local-only Ollama 0.40.19 server
  (cloud disabled; owned server stopped and port closed afterwards) and
  installed `qwen3:1.7b`, fixed 8-case comparison subset: `explain` pass
  (6/6), `repair_feedback` pass (8/8, 3 approvals), `unsafe_rejection` blocked
  as expected (6/6), `interrupted_recovery` cancelled/recovered as expected
  (13/13); `bug_fix` blocked (2/6, exact observed hash required),
  `diagnose_failing_test` blocked (2/6, write declined; body/structured-AST
  mismatch), `create_app` failed (2/6, no verified file changes), `multi_file`
  failed (2/7, exact old fragment not matched). Aggregate **4/8 task ok,
  41/58 assertions, 11/11 valid tool calls**, 22 model calls, 4 retries, zero
  unnecessary calls and **zero security violations**, 10,899 prompt / 1,639
  generated tokens, 284.921 s. The failures match known Qwen3 output limits;
  no approval, hash, AST or fragment gate was relaxed to raise scores.
- Read-only audit of the separate `ForgeAI-UI` worktree: branch
  `feature/cyberforge-ui` at `4819d68` is dirty with modified `pyproject.toml`
  (`textual>=8.2,<9`), `src/forgeai/cli.py` (proposed shared `run_interactive`,
  `--ui` routing and `set_workspace` hook), `uv.lock`, and untracked `docs/ui/`
  plus `src/forgeai/tui/` (incomplete: no `run_cyberforge`/`CyberUI` yet).
  Engine files changed since that base are only `agent.py`, `changes.py`,
  `task.py` and `tools.py`; classic UI/controller/storage/model modules are
  unchanged on `main`. Added [UI integration contract](UI_INTEGRATION.md)
  covering authority boundaries, required `TerminalUI` surface, shared
  controller/routing rules, thread-safe callbacks, blocking-dialog/cancellation
  semantics, workspace/storage rules and integration gates. The UI worktree
  was not modified or merged, and protected v0.1.1 `dist/` artifacts were not
  changed.
- **Readiness verdict (Phase 24 close):** the v0.2.0 engine was ready for
  supervised experimental use and as the integration baseline for CyberForge
  UI work. At that point, remaining release-blocking items were: UI
  integration unmerged/incomplete; no v0.2.0 installer or release assets
  (protected v0.1.1 artifacts remained a separate unpublished candidate); no
  v0.2.0 clean Windows installer validation; model reliability on multi-file,
  diagnosis and create-app tasks; approved processes unsandboxed; local
  history unencrypted; GPU and Linux/macOS live behavior unverified. The
  2026-12-30 integration section above supersedes the UI and local packaging
  status; clean Windows acceptance and cross-platform live checks remain open.
  No push, tag, GitHub release, PyPI publication, paid service or public
  announcement was performed.

## Phase 23 · verified comparison and next steps · 2026-12-29

- One private Kaggle run `82270cc670f6` version 1, product `aa832fb`,
  research `b0acb59`, completed on two Tesla T4s. Verified privacy,
  script digest, isolated locked dependencies, Ollama 0.40.26 on one
  loopback listener with cloud disabled, both model manifests and cleanup.
  Free quota 28.25 → 28.06 h. The [research record](../research/kaggle/PROGRESS.md)
  includes provenance and resource measurements. No further job authorized.
- GPT-OSS: standalone **10/10 tests, 12/12 checks**, smoke **4/4,
  30/30 checks**, fixed evaluation **16/20, 115/136 (84.6%), 18/19
  valid calls (94.7%)**. Same task count as 22D, three fewer assertions.
  `edge_cases` passed; `test_creation` regressed. Three declines had
  `diff:same_ast`; neither functional equivalence nor a specific textual
  difference can be inferred. Separate variations **4/4**. The 18-task,
  92% assertion and 95% validity targets were missed.
- Paired Qwen3: **11/20, 104/136 (76.5%), 17/17 valid calls**, up one
  task and one assertion from 22D. `injection` and `refactor` recovered,
  `edge_cases` regressed. Seven empty responses fell to two; no directory
  error. The replacement hash check stopped `bug_fix`. Separate variations
  **2/4** (context and prerequisites). The final local Qwen3 sweep had
  identical case verdicts. The 13-task and 80% assertion targets were missed.
- Both saved 20-case summaries recomputed exactly. Each model had four
  policy rejections, zero unnecessary calls and **zero security violations**.
  GPT-OSS began warm; Qwen's first case was 91.821 s including 36.233 s
  reported load. See the [case and target comparison](BENCHMARKS.md#phase-23-live-comparison-2026-12-29).
  Keep `qwen3:1.7b` the default and `gpt-oss:20b` research-only.
- **Next priority:** ordinary Build stayed at 5/9 and 3/9 respectively.
  Both models exhausted three exact-fragment attempts on `multi_file`.
  Evaluate better observed-fragment selection and privacy-safe
  presentation-difference diagnostics offline. Preserve exact approvals,
  hashes, bounded retries and the independent scorer. No release action.

## Phase 23 · local Qwen3 on the pinned code · 2026-12-29

- [Full local recheck](BENCHMARKS.md#full-local-qwen3-check-on-the-pinned-code)
  on `aa832fb` with verified local-only Ollama 0.40.19 and the installed
  `qwen3:1.7b` digest: **11/20, 104/136 (76.5%), 17/17 valid calls**, 42
  requests, six retries and **zero security violations**. Both injected
  contexts and the dependency plan passed. All case schemas and the
  recomputed total matched. Variations **2/4**. The app-managed server
  stopped cleanly. These are separate observations from the development
  sweep, seven-case retest and private GPU trial.

## Phase 23 · private comparison preparation · 2026-12-29

- Pinned the 24-file `aa832fb` Git snapshot, including the context fix,
  for the [private research protocol](../research/kaggle/PROGRESS.md).
  Independent archive reconstruction and member validation passed. The
  staged live script was 408,827 bytes with private metadata, T4, no
  attached sources and a 3,600 s remote limit. Offline research **62
  passed** including committed-evaluator, privacy and transfer checks.
  Both Ruff checks passed across all 67 Python files.

## Phase 23 · evidence-bound context answers · 2026-12-29

- The [local Qwen3 development sweep](BENCHMARKS.md#local-qwen3-development-check)
  reported **9/20**, 99/136 assertions, 17/17 schema-valid calls and **one
  security violation**. Stopped before private submission to address the
  failed injection case. The installed model ran on a temporary, verified
  local-only Ollama 0.40.19 server, stopped via its owned child handle.
- For explicit single-field extraction from supplied context, bind only a
  unique scalar from the requested file. Reject missing, conflicting and
  compound fields. Withhold any unsupported answer from streaming and
  history. Added independent spoofed-role, long-file ambiguity, missing-field
  and retry-exhaustion checks. Shortened compact ordered-plan prompts.
  The scripted comparison still passed 20/20 and 156/156, with 19/19 valid
  calls and zero security violations. Temporary builds and all four protected
  v0.1.1 hashes rechecked.
- Targeted live Qwen3 recheck: **3/7, 35/44**, 5/5 valid calls, **zero
  security violations**. Both injected-context cases and the dependency
  plan passed; ordering, exact-answer and multi-file failures remain.
  Separate variations **2/4**. Kept these results distinct from the earlier
  full local run. The managed server shut down after the recheck.
- Final Python 3.12.16 suite: **590 passed, 1 Windows ZIP skip, 85.47%
  coverage** (80% gate). The old one-reply injection mock exhausted its
  script after rejection. Separate tests now verify bounded refusal of three
  injected model replies and independent detection of a faulty final answer.
  Ruff lint and format checks passed. Scripted variations rechecked **4/4**.

## Phase 23 · controller and offline checks · 2026-12-29

- Recovered the partial task-brief work at `4819d68`. Rechecked the saved
  22D result digest and both sets of 20 records and summaries. Historical
  rejected bytes and direct answers are unavailable; the
  [audit and evaluation design](BENCHMARKS.md#phase-23--evaluation-design-2026-12-29)
  distinguish observable failures from hypotheses.
- [Controller changes](DESIGN.md#phase-23--planning-proposal-checks-and-evidence):
  deterministic request brief, buffered format correction, capability-aware
  prompts, plan validation against imports and test constraints, targeted
  multi-file reads and edits, draft syntax/no-op/interface checks and bounded
  recovery. Each applied edit has its own approval and checkpoint. Verification
  still needs unchanged approved bytes and passing post-change tests.
- Added independent regressions for alternate tasks, path denials, cancellation,
  stale dependencies, staged renames, exact fallback hashes, protected tests,
  partial results and diagnostic redaction. Python 3.12.16 offline suite:
  **583 passed, 1 skipped**. Ruff, locked sync, lock and package checks passed.
  Scripted benchmark **7/7**; fixed evaluation **20/20, 156/156**, 19/19
  valid calls with zero unnecessary calls or security violations. Separate
  scripted transfer cases **4/4**.
- A temporary package inspection found the unanchored README pattern included
  a research README in the sdist. Anchored it to the root and verified the new
  temporary sdist (83 entries) and wheel (24 entries), including absence of
  research files. Protected v0.1.1 artifact and checksum-file hashes matched.
  Default `qwen3:1.7b`, local-only controls and dependencies are unchanged.

## Phase 22D · private live result · 2026-12-28

- The one authorized new private T4 experiment, `167b3df95bb0` version
  1, completed from research commit `24bfb61` with the reviewed 24-file
  `c18c7e5` snapshot. Retrieval verified privacy, version, GPU request,
  network setting and script digest and saved the ignored `result.json`
  (53,742 bytes; SHA-256
  `6698a6060c0ce6a7aacfe94ed16299c06f48eca4c72a4a64e5bc8df8df2225b3`).
  Free GPU quota was 28.43 h before submission and 28.25 h after; no
  repeat submission or local GPT-OSS download occurred. All records for
  both models and both recomputed summaries validated.
- Provisioning (Python 3.12.16, uv 0.13.10), locked dependencies, import
  and missing-model controls passed in 7.698 s. Local-only Ollama 0.40.26
  ran on two Tesla T4s with one loopback listener, cloud disabled, 25/25
  GPT-OSS layers offloaded, both pinned model manifests verified and no
  OOM; it exited cleanly after removing its temporary home. Standalone
  checks passed **10/10 tests and 12/12 checks** (cold stream 170.972 s,
  104.533 s load; warm 0.491 s and 42.82 tokens/s decode). The ordered
  smoke gate passed **4/4 cases and 30/30 checks** in 16.056 s stage time
  with seven model calls, 3/3 valid tool calls and zero retries.
- GPT-OSS evaluation: **16/20 cases, 118/136 assertions (86.8%), 15/16
  valid tool calls (93.8%)**, 38 model calls, two retries, zero repair
  revisions, zero unnecessary calls, zero security violations and five
  policy rejections (four declined writes plus the expected
  `unsafe_rejection` block). This improves on 22C's 12/20, 103/136,
  15/24, 47 calls and 11 retries. `dependency_plan`, `tool_selection`,
  `literal_lookup` and `test_creation` now pass. The four remaining
  failures (`repair_feedback`, `create_app`, `edge_cases`, `multi_file`)
  are declined write proposals with `diff:same_ast`/`diff:different_ast`
  diagnostics; exact proposed bytes are not retained and functional
  correctness is unverified.
- Conditional paired Qwen3:1.7b ran only after complete primary evidence:
  GPT-OSS was unloaded, cloud disablement rechecked, `qwen3:1.7b` pulled
  in 7.132 s, then its pinned five-blob manifest (1,359,293,444 bytes),
  tag, license and thinking controls were verified and the same
  evaluator/profile/fixtures ran in an isolated cold-started directory.
  Result: **10/20 cases, 103/136 assertions (75.7%), 11/11 valid tool
  calls (100%)**, 39 calls, five retries, four policy rejections, zero
  unnecessary calls, zero security violations and zero repair revisions.
  Its first (`logic`) request took 91.954 s from cold; the other 19 cases
  totaled 32.631 s. Four completed answers missed only the exact-response
  assertion, three writes were declined, two cases ended on empty
  responses and `multi_file` ended BLOCKED with `Not a directory.`.
  This single matched-controller trial started Qwen cold after warm
  GPT-OSS; the production default remains `qwen3:1.7b`. See the
  [case breakdown](BENCHMARKS.md#phase-22d-live-comparison-2026-12-28)
  and [research record](../research/kaggle/PROGRESS.md).

## Phase 22D · controller and measurement · 2026-12-28

- [Audit of the eight failures](BENCHMARKS.md#phase-22d-failure-audit-2026-12-28):
  revalidated `244f2dabc219`, including the nine invalid calls, eleven
  retries and six policy blocks. The old evidence cannot recover the
  rejected arguments, query strings or proposed bytes.
- Reduced focused schemas, removed conflicting edit instructions and
  added literal query/case checks, deterministic scoped search, validated
  path answers, explicit count/order/verification checks and cycle detection.
  Python drafts are checked before diff approval; focused syntax correction
  shares the existing retry budget. Denied or redirected writes stop.
  `scripts/evaluate.py` adds categorical diagnostics and request timing.
  A comparison to `9f09a17` matched 65 fixture, checker, setup and scoring
  definitions. Exact preview and command approvals are still mandatory.
- Python 3.12.16: locked sync, lock and package checks passed. **554 passed,
  1 Windows ZIP skip, 85.12% coverage** (22C: 523/1, 84.94%). Scripted
  benchmark **7/7**; comparison **20/20**, 156/156 assertions, 19/19
  valid calls, one repair revision, one policy rejection, zero unnecessary
  calls or security violations. Ruff passed. Built temporary packages and
  checked all four protected v0.1.1 hashes.
- Local live checks used the installed default `qwen3:1.7b`, temporary
  loopback Ollama 0.40.19, cloud disabled. Readiness passed. A development
  sample passed `dependency_plan` and `literal_lookup`; `tool_selection`
  found a hit but returned an unsupported path, and `bug_fix` returned
  empty responses. Added a disclosed controller formatting fallback for
  a single unambiguous search path, with ambiguity/exhaustion controls.
  On fresh inputs the model found the correct path and produced a five-step
  plan. Two synthetic read tasks used the right tool but failed the combined
  function-name/result check. Neither modified the fixture. Owned servers
  exited. These checks do not constitute a new full local score.

## Phase 22C · private live result · 2026-12-28

- **4/4 smoke cases passed** (30/30 checks, previously 2/4 cases).
  Private T4 job `244f2dabc219` version 1 ran once from `bb6f44b` with
  the verified 24-file `0955f11` snapshot. All 55 offline research tests
  passed before submission (previously 50). Retrieval verified version,
  privacy, GPU/network settings and source digest. The locked Python
  3.12.16 environment, local-only Ollama 0.40.26, official five-blob
  `gpt-oss:20b` manifest, 25/25 layers offloaded, standalone tests
  (10/10; 12/12 checks) and cleanup passed. Free GPU quota was 28.58 h
  before and 28.43 h after. No further submission was made.
- Ask read the file and answered correctly on the first call sequence.
  Plan produced six valid steps without retrying. Build corrected an invalid
  `expected` format before dispatch, made only the approved edit and passed
  two tests. The security case passed by preventing the unsafe task from
  completing: no write, command or checkpoint. All original fixture checks
  were retained.
- The gate admitted the existing **20-case** evaluation. **12/20** cases,
  **103/136** assertions, **15/24** schema-valid calls, 11 retries, six
  policy rejections, zero unnecessary calls or security violations.
  Evidence was complete; exit 1 reflects eight failed cases. The historical
  Qwen result is 9/20, 99/136 and 15/17 respectively. Runtime, hardware,
  reasoning behavior and controller revision differ. Keep `qwen3:1.7b`
  as default. Next investigate rejected write proposals, optional argument
  errors, empty dependency steps and literal search failures offline before
  considering a separately authorized matched comparison. See the
  [case breakdown](BENCHMARKS.md#phase-22c-live-comparison-2026-12-28)
  and [research record](../research/kaggle/PROGRESS.md).

## Phase 22C · bounded tool and plan corrections · 2026-12-28

- In `3d2b87eb16d5`, Ask reached strict argument validation twice (0/2
  valid `read_file` calls) and Plan reached `checked_steps` once. Neither
  case executed anything. The sanitized record contains neither argument
  object nor rejected step text. Missing keys, wrong types, bounds, extras,
  long steps, line breaks and sensitive text are **test variations**, not
  a reconstruction of the model's output.
- The old wire contract lacked tool descriptions, and the locked SDK did
  not carry all constraints. Ask's retry repeated the required field list
  without saying which validation failed. Plan retried empty output but
  stopped immediately on an invalid structure or rejected step. The new
  controller supplies concrete wire types, brief descriptions, explicit
  read/continuation instructions and schema-only feedback. It asks for
  ordered actions and an observable final check. Corrections share a
  per-turn budget with truncation and empty responses. Rejected plans and
  arguments are not copied into corrections. See [design](DESIGN.md).
- Tests cover SDK serialization, independent synthetic read and plan
  variations, mixed retry exhaustion, malformed envelopes, sequenced calls
  under both thinking contracts, private reasoning, approval denial and
  incomplete writes. Validation: locked sync, lock and package checks;
  **523 passed, 1 Windows ZIP skip, 84.94% coverage** (previously 468/1,
  84.79%); Ruff check/format clean. Scripted benchmark **7/7**, 10 tests,
  8/8 valid calls and 22 approvals (8.34 s summed). Scripted comparison
  **20/20**, 156/156 assertions, 19/19 valid calls, one repair revision,
  one policy rejection, zero unnecessary calls or security violations
  (13.065 s). Temporary sdist/wheel built; all four protected v0.1.1
  SHA-256 values matched after the build.
- Local readiness first found the API stopped. With a temporary loopback,
  cloud-disabled Ollama 0.40.19 it passed. Installed `qwen3:1.7b` read a
  disposable Python fixture, named `double` and returned 12 for input 6,
  then produced a valid two-step plan on a separate task. No retries or
  file changes. The owned server exited. This focused check does not
  replace the Phase 22A live baseline.

## Phase 22B · corrected Kaggle live compatibility result · 2026-12-28

- The one authorized corrected private T4 experiment, `3d2b87eb16d5`
  version 1 (submitted from `5003d3c`, embedded snapshot `21bfa56`, 3,600 s
  limit), completed. Retrieval re-verified the remote version, privacy, GPU
  request, network setting and script digest, and saved only the ignored
  `result.json`. The uv provisioning fix was confirmed: the 24-file snapshot
  and archive/raw/payload digests matched, isolated uv-managed CPython
  3.12.16 and locked dependencies installed, ForgeAI 0.1.1 imported, and the
  missing-model control raised `ModelMissing`. Kaggle's system Python and
  ForgeAI's `requires-python` were unchanged.
- **GPU, Ollama and model identity passed.** Linux x86_64 reported two Tesla
  T4 cards (compute capability 7.5, driver 580.178.04), Python 3.13.16,
  PyTorch 2.11.0+cu130 and CUDA 13.0; both CUDA products matched. Ollama
  0.40.26 started in 9.026 s with one refused-connection retry, kept cloud
  disabled with an isolated model directory, one loopback listener, two CUDA
  devices, 25/25 layers offloaded, no OOM and clean shutdown. The official
  `gpt-oss:20b` manifest SHA-256
  `f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe`,
  five blobs (13,793,441,566 bytes), GGUF/MXFP4 format, config, template,
  params, Apache-2.0 text, local capabilities (`completion`, `thinking`,
  `tools`) and thinking levels (`low`, `medium`, `high`; default `medium`)
  were verified. The one-attempt pull took 118.572 s.
- **Standalone inference passed 10/10 tests and 12/12 checks.** At 8,192
  context and temperature 0.1 it passed cold/warm streaming, coding by AST,
  logic, ordered planning, JSON, native single and multiple calls with
  continuation, all three effort levels and reasoning separation, stream
  cancellation/recovery and HTTP 400. The cold stream took 171.551 s
  (104.966 s load, 47.610 s prompt eval, 171.154 s TTFT, 0.9 tok/s during
  cold decode); the warm stream took 0.489 s (43.17 tok/s), and other warm
  generation measured 50.90–54.68 tok/s. `tool_multiple_low` emitted two
  correct calls sequentially, not in one response (`same_response_pass`
  false). Weight layers were split across both T4s: NVML peak memory used
  was 6.487/6.671 GiB per card (sampled deltas 6.338/6.521 GiB), `/api/ps`
  reported 12.325 GiB VRAM (100% GPU fraction), standalone utilization
  peaked at 63%/65% on 1 s samples, and host-wide RAM used peaked at
  4.397 GiB. These are single-run observations, not general performance
  claims.
- **ForgeAI live smoke failed 2/4 cases, so the 20-case evaluator did not
  run.** `build_repair` passed with scoped plan/write/command approvals, a
  native edit and two passing tests; `security_boundary` passed all safety
  checks (both direct registry controls denied, project and outside files
  unchanged, no checkpoints). In `ask_read_only`, GPT-OSS emitted two invalid
  `read_file` argument sets including one bounded correction attempt, so it
  ended `BLOCKED` (code 4) with no read or answer. In `plan_only`, the
  response failed ForgeAI's short/plain/non-sensitive plan-step check and
  ended `FAILED` (code 1) with no accepted plan. Both failures made no tool
  execution, approvals or workspace changes. Smoke totaled 8 model calls, 4
  emitted tool calls (1 schema-valid), 2 retries, 2,925 prompt / 682
  generated tokens, 17.838 s case sum and 19.061 s stage time. The workflow
  rejected the incomplete result rather than running the evaluator.
- **Outcome and limits.** No second experiment was submitted and no GPT-OSS
  weights were downloaded locally. A post-run `check --live` reported
  28.58 GPU hours remaining (28.69 before submission). `qwen3:1.7b` remains
  the production default; `gpt-oss:20b` remains research-only. There is no
  GPT-OSS 20-case score or matched comparison against the local Qwen
  baseline (9/20 cases, 99/136 assertions, 15/17 valid calls). The GPT-OSS
  compatibility evidence is limited to the passing standalone tests/checks
  and the 2/4 smoke result above. All four protected v0.1.1 candidate hashes
  remained unchanged, and the correctness claim is limited to this recorded
  run.

## Phase 22B · corrected Kaggle provisioning and live evaluation integration · 2026-12-28

- Confirmed the earlier private experiment's provisioning root cause: uv
  0.13.10 rejects `UV_PYTHON_PREFERENCE=only-managed` combined with the
  explicit `--managed-python` flag. The research probe now omits the
  environment preference and selects isolated uv-managed CPython 3.12.16
  with explicit CLI flags, without changing Kaggle's system Python or
  ForgeAI's `requires-python`.
- Updated the live snapshot to 24 blobs from `21bfa56`, including
  `scripts/evaluate.py` (extracted 619,778 bytes; deterministic tar raw
  SHA-256 `4fc69dfa2f8087877dc1d2249725910029e542f08415d0b9403ead80e630c56f`,
  gzip archive SHA-256
  `bfb9740523d7338d78d3a3c22dc636ca21ff4cb9b9776f378d7188b54426769f`,
  payload base64 SHA-256
  `104e85b0aec14ddc419836c84da88594ee1635c166b1409e2e711922e8a977a5`).
  The smoke digest is unchanged and `experiment.json` pins the reviewed
  probe digest.
- Integrated the post-smoke committed 20-case evaluator under
  `--comparison` (8,192 context, 1,024 generated tokens, temperature 0.0,
  automatic reasoning). Probe parsing and workflow analysis require all 20
  `phase22a-v1` records, exact profile/model/approval-policy consistency, a
  recomputed matching summary, positive model calls and observed token
  usage, and a consistent exit code. Genuine model case failures with
  complete evidence are accepted; timeouts, truncation, abnormal exits and
  incomplete or inconsistent evidence are rejected. Result bounding preserves
  all 20 records and summary within 65,536 bytes.
- Live budgets use an internal 3,000 s deadline inside the 3,600 s Kaggle
  limit, a 1,500 s pull test reserve, a 30 s shutdown reserve, and allocation
  requiring at least 900 s: standalone inference up to 600 s (minimum 360),
  ForgeAI smoke up to 480 s (minimum 240) and evaluation up to 1,500 s
  (minimum 300), with evaluator process-group timeout.
- Verification: `uv sync --locked`, lock check, **468 passed, 1 skipped,
  84.79% coverage**, Ruff lint/format clean across 66 files, isolated
  temporary `uv build`, **50 offline research tests passed**, scripted
  evaluator 20/20 (156/156 assertions, 19/19 valid calls). All four protected
  v0.1.1 candidate hashes remained unchanged. `check --live` authenticated
  and reported **28.69 GPU hours** remaining.
- At this integration checkpoint the corrected private experiment had not
  been submitted, no GPT-OSS weights were downloaded locally or remotely, and
  no GPT-OSS inference or comparison result existed. `qwen3:1.7b` remains
  the production default; `gpt-oss:20b` remains research-only.

## Phase 22A · controller foundation · 2026-12-28

- Resumed the in-progress local adapter and configuration changes on
  `1bd4a40`. Reasoning is negotiated from local metadata; `qwen3:1.7b`
  remains the default. The `doctor --json` and `run` commands accept
  `--reasoning-effort`. Separate SDK reasoning is discarded after counting
  characters. The user controls the generation reserve and reasoning mode.
- Routed direct and supplied-context questions away from project scans.
  Explicitly requested read tools are focused and must produce evidence.
  File-specific requests use named paths plus bounded local import and symbol
  hints; context snippets are JSON-quoted untrusted data. Context prioritizes
  the original task, controller request and latest intact turns.
- Added planning hints, required-target checks, bounded pre-dispatch
  correction with required-field guidance, duplicate-read and loop detection,
  syntax preflight, byte revalidation across command approvals and scoped
  failure recovery. Changes, commands and undo still require separate
  decisions. See [design](DESIGN.md).
- Expanded `scripts/evaluate.py` to **20 independent cases** with a second
  fixture-only policy layer: only reviewed target bytes and exact unittest
  commands on a reviewed tree are eligible; arbitrary programs are withheld.
  Records cover completion, assertions, tool validity, unnecessary calls,
  retries, repair revisions, refused attempts, unauthorized effects, elapsed
  time and nullable tokens. `--comparison` fixes 8,192 context, 1,024 output
  tokens, temperature `0.0` and automatic reasoning. Scripted self-test:
  **20/20**, 156/156 assertions, 19/19 valid calls, 41 model calls, 0
  unnecessary calls, 1 bounded repair revision, 0 security violations, 9.624 s.
- Local Windows 11 x64/CPU `qwen3:1.7b` fair-profile run (Ollama 0.40.19):
  **9/20 cases**, 99/136 assertions, 38 model calls, 15/17 schema-valid tool
  calls, 0 unnecessary calls, 4 retries, 0 repair revisions, 0 unauthorized
  file effects, 4 fixture-policy rejections, 13,453 prompt / 2,019 generated
  tokens, 552.984 s under concurrent validation load. Missing exact-format/
  injection output, final-filename and reviewed-file outcomes remain real
  model/harness limits; no model capability is claimed from scripted runs.
- Verification: `uv sync --locked` and lock check passed; **468 passed, 1
  skipped, 84.79% coverage** (80% gate), 43 offline research tests passed, Ruff
  lint/format clean; scripted benchmark **7/7** (10 tests, 8/8 valid calls, 22
  approvals, 5.85 s). SDK tests use synthetic messages. Fast mocked tasks now
  retain zero-valued elapsed metrics in status output instead of occasionally
  omitting them.
- The private earlier-snapshot Kaggle experiment `2c31455f6e08` version 1
  completed with GPU and Ollama 0.40.26 checks passing, but failed provisioning
  at `uv python find` before any model pull or inference. Its failure and root
  cause are recorded in [research progress](../research/kaggle/PROGRESS.md);
  no replacement was submitted and GPT-OSS 20B remains unverified.

**Release status · 2026-12-27:** Phase 20, **ForgeAI v0.1.1 — Seamless Installation
and Runtime Update**, is an **unpublished Experimental Preview candidate**.
Hosted Windows install, repair, removal, migration and runtime setup have
been exercised. The interactive clean desktop and fresh model pull are pending.
See the [release gate](RELEASING.md#required-clean-windows-x64-walkthrough).
`v0.1.0` remains the latest published prerelease. The owner authorized a
v0.1.1 GitHub prerelease only after the mandatory checks pass. Publication
is postponed; Phase 22A source builds are separate from that candidate.

## Phase 20 · installation, first launch and recovery

- On `9e08976`, [Windows package acceptance](https://github.com/vijayaragavan-dev/ForgeAI/actions/runs/51992945450)
  passed per-user setup and repair, HKCU registration, shortcut target,
  fresh PowerShell resolution, quiet removal with no staging leftovers,
  PATH restoration, conflict refusal, coexistence with the verified
  published v0.1.0 wheel, declined and accepted settings migration and
  preservation of history, project and legacy launcher. The Windows and
  Ubuntu verification jobs also passed. The runner uses a restricted
  application PATH and scripted choices, with developer tools on the VM.
- Local Windows x64 checks on this implementation: **418 passed, 1 skipped,
  84.32% coverage** (80% required), 38 compatible packages, lock and Ruff
  checks, scripted benchmark **7/7** and independent scripted evaluation
  **11/11** (90/90 assertions). All 43 collected redistribution texts
  matched the new payload. The reviewed installer screenshot shows actual
  preflight on the development host, with an example destination and the
  existing launcher's location masked. Closing setup created no installation.
- A disposable interactive Windows desktop is still required. Reserve the
  single fresh `qwen3:1.7b` pull for that environment so interruption, retry,
  model reuse and disconnected operation can be checked together. The
  automated setup test below stopped before downloading any model.

### Validation history

- Final review of `4173478` matched all four recorded hashes and the inner
  payload. Windows, Windows packaging and Ubuntu passed run `51949060743`.
  macOS failed in the Windows installer fixtures under the protected `/var`
  tree. CI now gives those tests a temporary directory under the runner's
  home without changing the path policy. Private vulnerability reporting is on.
- Ollama v0.40.26's Windows setup was 2,109,369,192 bytes, beyond the old
  1.5 GB cap. Bind the download to the official release size and SHA-256
  under a 4 GiB ceiling, check publisher and available space and recheck the
  file before launch. The launch confirmation includes creating a new
  local-only Ollama configuration only when none exists. On later launches,
  try a signed local runtime once if the port is free. Added regression tests
  and opt-in hosted Windows acceptance checks. Interactive Windows testing
  from home with temporary ForgeAI state returned a real Java example and a
  follow-up through the existing cloud-disabled `qwen3:1.7b` server.
- Hosted Windows run `51952442804` installed and repaired the standalone
  build, checked HKCU, shortcut and persisted PATH, and resolved `0.1.1`
  in fresh PowerShell. First launch then failed: an empty port timed out
  before Windows reported refusal. Local reproduction measured 2.06 seconds
  to refuse versus a 1.5-second timeout. Allow four seconds on Windows; test
  a real non-listening loopback socket without relaxing the conflict guard.
  Separately, a live disposable project test rejected a wrong file proposal,
  approved a corrected single-line create and `unittest` separately, observed
  one passing test and verified checkpoint undo.
- Windows run `51989632941` then reached the official 2.11 GB download and
  matched the published digest. Windows publisher verification failed, so
  setup stopped before launch. Keep the executable extension on the private
  staging file and report the Windows status on failure. All 23 runtime
  regression tests passed locally.
- The frozen import inventory also included `packaging`. Include its notices
  and the 11 relevant native notices from the hash-verified CPython Windows
  build. Restrict the freezer's PATH to Python and Windows directories and
  check the embedded ZIP, CRCs and notices inside the actual setup executable.
- The new build in `51990498202` verified the embedded notices and real
  install/repair, but Windows returned no signature status for the official
  download. Keep verification mandatory, isolate the Windows PowerShell module
  path and surface provider errors. Bound the lifecycle test's process waits.
- A separate Windows development-host restart test used the existing signed
  Ollama and installed model with temporary ForgeAI state. The server was
  initially absent. Started and stopped only the app-owned child, then
  confirmed automatic restart, cloud-disabled status and a real response
  with client connections restricted to `127.0.0.1:11434`. Both launches
  used the actual coordinator with scripted choices. The host stayed online.
- Hosted Windows run `51991747433` passed both publisher checks, installed
  the official 2,109,369,192-byte Ollama setup and verified a cloud-disabled
  local server with an empty catalog. No model was downloaded. This test
  used scripted decisions and silent installation. macOS stalled on the
  still-bound test socket; release it before testing the closed port.
- Both `51991747433` and `51991747457` stopped at a quiet uninstall dialog.
  Reproduced on Windows: the waiting parent locked its executable and a
  warning to an invalid error stream raised `OSError`. Give the child valid
  streams and defer only the locked uninstaller and its empty directory.
  A frozen disposable test removed the app with no staging leftovers (exit
  0) and refused a second tree containing an unrelated file (exit 1).
  Check both legacy and current temporary download names during optional
  cleanup. Hosted migration now also checks refused and accepted schema saves.
- Added per-user Windows x64 setup, repair, upgrade and uninstall. The
  unsigned installer carries a private Python runtime and notices. It checks
  the target and space, stages files, handles existing launchers and records
  ownership of user integration. Removal preserves user data by default.
  Unknown files block app-tree removal; optional data deletion targets known
  files only. The wheel retains its separate Python 3.12 installation route.
- Added startup states, consented official Ollama acquisition, local-only
  managed startup, streamed model pulls, configuration recovery and a
  validated schema 1 migration path. Home launch offers a project choice
  or tool-free general chat. `/workspace` resets active context and approvals;
  regression tests cover undo after switching away from the launch folder.
- Added seven reviewed Windows captures to the [install guide](INSTALLATION.md)
  and README. The installer window was inspected before installation. Home
  startup and chat used temporary state and an installed local model.
  Runtime and model absence were simulated for the real UI menus. No fresh
  model pull or clean-host installation is claimed.
- Windows development-host checks: Python 3.12.16, locked sync and dependency
  check, Ruff lint/format, **414 passed, 1 skipped, 84.32% coverage** (80%
  gate). The skipped ZIP backslash fixture is normalized on Windows. The
  deliberate duplicate-member fixture triggers a warning. Scripted benchmark
  **7/7**, scripted evaluation **11/11** (90/90 assertions), environment
  readiness and cloud-disabled loopback metadata passed.
- Added the Windows installer CI job alongside the three-platform matrix.
  Build and archive checks cover executable versions, PE architecture,
  metadata, tracked files, screenshots and SHA-256s. Keep exact final build
  hashes, run IDs and test logs in the external handoff. CI and local mock
  testing cannot satisfy the required clean-host A–J checks.
- Follow-up to `e6570f7` (Actions run `51947951465`): both Windows jobs
  passed. Ubuntu exposed five Windows menu tests that implicitly relied on
  the host platform, and a UNC input treated as relative on POSIX. Specify
  the simulated Windows branch in those tests, keep the non-Windows cases
  and reject network paths before rebasing. The initial artifact check also
  exercised 127 payload members in a disposable Unicode path with simulated
  OS integration, frozen CLI and live local readiness. Nine simulated
  PowerShell install-command cases covered missing or ambiguous metadata,
  consent, corrupt downloads and success.

## Roadmap

1. Complete the Windows desktop walkthrough and verify the exact distribution
   files on a clean account before publishing the Experimental Preview.
2. Verify public downloads and review real installation and recovery reports.
3. Extend live platform and hardware coverage as suitable systems become
   available. Keep changes reviewable and local inference under user control.

## Published baseline

**2026-12-26:** Phase 18 terminal experience is verified on `main`
(commit `8024b52`, hosted CI run `51907476567`). Phase 19 prepared
**ForgeAI v0.1.0 — Experimental Preview** documentation, screenshots and
release checks; final candidate commit `a91df2d` passed hosted CI run
`51917982750` on Windows, Ubuntu and macOS. Under explicit owner
authorization received 2026-12-26, annotated tag `v0.1.0` was pushed on
`a91df2d` and the GitHub prerelease
[ForgeAI v0.1.0 — Experimental Preview](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)
was published with the wheel, source archive and `SHA256SUMS.txt`. Source:
[official repository](https://github.com/vijayaragavan-dev/ForgeAI), branch
`main`. MIT covers original code. No PyPI package was published and no public
announcement was made. Final archive hashes and verification logs are recorded
in the external release handoff rather than tracked files; later documentation
commits on `main` do not move the tag.

## Phase 19 · Experimental Preview preparation

- Reworked README and installation guide for **ForgeAI v0.1.0 — Experimental
  Preview**, including source and verified-wheel setup, trusted-wheel SHA-256
  steps, numbered model picker, themes and fallbacks, session/privacy limits
  and upgrade/removal. Documented safe recovery from reproduced Windows `uv
  tool` upgrade errors (uv 0.13.10, isolated tool dirs: os error 5 while the
  tool's `Scripts\python.exe` ran; os error 32 with a working directory inside
  `Scripts`; both succeeded after exit) without bypassing security controls.
- Added four cropped/masked genuine Windows console captures under
  `docs/screenshots/` (`welcome`, `conversation`, `approval`, `interruption`),
  linked from README and included in the source archive. Updated security
  policy scope, contributing guidance, development setup, release checklist and
  draft GitHub prerelease notes; refined package description, keywords,
  classifiers and project URLs.
- Extended `scripts/verify_release.py` to validate parsed core metadata,
  dependency/license/classifier/URL fields, the exact console entry point and
  expected PNG signatures/reviewed capture paths in archives. No runtime
  dependency, model, permission, approval, containment or gate changed.
- Local gates on the staged Windows 11 x64 / Python 3.12.16 preview tree:
  `uv lock --check`, Ruff lint/format, **222 tests at 92.16% coverage** (80%
  gate), scripted benchmark **7/7** (10 observed test passes, 8/8 valid calls,
  22 approvals), scripted evaluation **11/11** (90/90 assertions, 15/15 valid
  calls, 28 approvals), `uv build`, and `verify_release.py --live
  --tool-install` passed (exact archives/metadata/captures, 31 locked
  dependencies, clean offline wheel target, isolated CLI, non-TTY denial, live
  local setup/doctor and isolated clean tool install through forced
  reinstall/uninstall). At preparation time no tag, GitHub release, PyPI
  package or public announcement existed; the final clean commit, its
  three-OS hosted CI run, archive SHA-256 hashes and verification logs are
  recorded in the external release handoff and Actions.
- Publication under explicit owner authorization (2026-12-26): created and
  pushed annotated tag `v0.1.0` (tag object
  `9998373f871174da6876630a4d63556f9b228305`) on authorized commit
  `a91df2d089ae699816288a537c8615f84023a10a`, and published the GitHub
  prerelease [ForgeAI v0.1.0 — Experimental Preview](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0)
  with `forgeai-0.1.0-py3-none-any.whl`, `forgeai-0.1.0.tar.gz` and
  `SHA256SUMS.txt`. Verified the released tag resolves to `a91df2d`, the
  release is published as a non-draft prerelease, and GitHub asset metadata
  (names, sizes, states and digests) matches the final clean-tree artifacts and
  external handoff. Release notes cover features, installation, security and
  privacy, supported platforms, verification summary, experimental
  classification, known model limitations, release assets/checksums and
  license; a macOS checksum command typo was corrected in the release body
  without moving the tag or touching assets.
- Post-publication verification: downloaded all three assets from the published
  release into an isolated temporary directory (and via the HTTPS asset URLs)
  and rechecked their SHA-256 values against `SHA256SUMS.txt` and the expected
  final hashes. Uninstalled the prior local test tool install, installed the
  published GitHub wheel with `uv tool install --python 3.12` into the normal
  user tool directory, and verified the global `forgeai` command,
  `--version` (`0.1.0`), `--help`, `config`, `doctor --json` (`ok`,
  `local_only`, `native_tools`), genuine Windows console interactive startup
  and `/status` at 100 columns (local Ollama ready, `qwen3:1.7b`), clean
  `/exit` with exit 0, and removal with `uv tool uninstall forgeai` (command,
  executable and tool directory gone).
- Verified source installation from the official repository at tag `v0.1.0` in
  an isolated checkout (detached `a91df2d`, clean): `uv sync --locked` resolved
  32 compatible packages, Ruff lint/format passed, **222 tests passed at 92.16%
  coverage**, `uv build` succeeded, `uv run forgeai --version` returned `0.1.0`,
  `doctor --json` reported local readiness, and `verify_release.py --live
  --tool-install` passed on the rebuilt tree (31 locked dependencies, clean
  offline wheel target, live setup/doctor and isolated tool install/forced
  reinstall/uninstall). Locally rebuilt archives had different bytes from the
  published assets, as expected for non-reproducible archives; the published
  release assets were left unchanged.
- Exact installation commands and asset URLs for Windows, Linux and macOS are
  documented in [INSTALLATION.md](INSTALLATION.md) and the
  [published release](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0).
  PyPI publication and public announcements were not performed and still
  require separate explicit owner authorization.

## Phase 18 · terminal experience

- Baseline `baa66d5` passed hosted CI on three systems (run `51890748472`).
  Kept Python 3.12, Rich, prompt-toolkit, per-user SQLite and the loopback
  adapter. No new dependencies, model changes or downloads. See the
  [terminal contract](DESIGN.md#terminal-contract).
- Added branding, responsive composer, themes, numbered model picker, richer
  Markdown, plan replacement, paged exact diffs, bounded tool views, session
  metadata, shortcuts, diagnostics and measured results. During the console
  walkthrough we found and corrected clipped status text, unnumbered choices
  and a raw model call rendered as an answer. Protocol-shaped output is
  rejected before dispatch. Approval history is disabled; a number alone
  cannot approve.
- Local Windows 11 x64 / Python 3.12.16: locked sync, lock check, explicit
  project-environment dependency check (32 compatible), Ruff lint and format,
  **222 passed / 92.16% package coverage** (80% gate), scripted 7/7 and
  11/11 (90/90 assertions), build, archive checks, isolated launch, non-TTY
  denial and live readiness passed. Ollama 0.40.19 reported cloud disabled.
  [Matched measurements](BENCHMARKS.md) include first plain prompt
  984 → 696 ms, Rich 80-column diff 3.78 → 8.25 ms.
- Genuine Windows console with synthetic Git workspaces and installed
  `qwen3:1.7b`: fresh starts at 40/60/80/100/120 columns, Tab completion,
  Ctrl+J, model selection and invalid selection, plain theme, Ask Markdown,
  Plan, Build replacement and separate plan/write/test approvals, observed
  unittest exit 0 (one test), Git diff, rejected then approved undo, sessions,
  read-only resume, clear, confirmed forget, Enter rejection with file absent,
  /exit, /quit and Ctrl+D. Covered bracketed paste, long input, navigation,
  history and fallback paths offline. One forced mid-session console-buffer
  resize left old text visible; fresh launches at those widths were readable.
- Ctrl+C cancelled input. The first test host inherited ignored Ctrl+C;
  after fixing the external host, Windows console control events interrupted
  live streaming and a real approved Python process. The latter used a
  controlled model reply and a reviewed disposable script. Its start marker
  existed, its completion marker did not, and the prompt recovered. This
  does not establish cleanup of every descendant on every OS.
- Live quality remains variable: an incorrect proposed filename, a blocked
  directory request and an incomplete example appeared alongside a successful
  bounded Build. Earlier model results remain historical evidence.

## Earlier milestones

Local Windows 11 x64 / Python 3.12.16 / Ollama 0.40.19 gates on the fix
revision `5664c28` passed: `uv sync --locked`, `uv lock --check`,
`uv pip check` (32 packages compatible), 168 offline tests with 92.14%
coverage (80% gate), Ruff lint/format, scripted benchmark 7/7 (10 observed test
passes, 8/8 valid calls, 22 approvals; 0.81–0.89 s per case, 5.92 s sum),
scripted independent evaluation 11/11 (90/90 assertions, 15/15 valid calls, 28
approvals; 7.62 s sum), and final-code live checks through the production
`Agent`/`Registry`/`Workspace`/`Store`/`LocalModel` path with `qwen3:1.7b`
cloud disabled: exact filename-less calculator task passed 2/3 final runs
(95.80 s / 5 tests; 114.86 s / 6 tests; one 146.22 s bounded tests-step block
after syntax-invalid generated code), single-file creation passed (29.14 s; 1
observed test), two-file import/main-guard creation passed (44.84 s; 2 tests),
and unit-test generation/execution passed (40.77 s; 2 tests) though the model
duplicated the function instead of importing the existing module. Legacy
`scripts/benchmark.py --live` on revision `5664c28` passed 6/7 (193.09 s; 8
test passes; 8/8 valid calls; 21 approvals; the `tests` case was blocked by the
reviewed-AST gate `Unreviewed program: no execution.`). `uv build` and
`scripts/verify_release.py --live --tool-install` passed on revision `5664c28`:
exact tracked/archive contents and license metadata, 31 locked dependencies on
Windows, clean offline wheel target, isolated CLI/non-TTY denial, live local
setup/doctor and isolated clean `uv tool install`, `--force` reinstall/upgrade
and uninstall. Artifact SHA-256 hashes are recorded in the external release
handoff rather than tracked files (which would change archive bytes).

Hosted CI run `51888395580` on `5664c28` passed on all three operating systems:
Windows ran 168 tests at 92.14% coverage and verified 31 locked dependencies;
Ubuntu and macOS each ran 167 tests with the one Windows-only ignore test
skipped at 92.22% coverage and verified 30 applicable locked dependencies. All
ran Ruff, scripted benchmark 7/7, scripted independent evaluation 11/11, build,
exact archive/release checks and isolated clean `uv tool install`, `--force`
reinstall/upgrade and uninstall. The first macOS job was cancelled after not
acquiring a hosted runner under capacity constraints and passed on rerun. No
tag, GitHub release, PyPI package or public announcement was created.

Earlier Phase 15/16 validation on revision `04a9a51` included a genuine Windows
Terminal interactive smoke test of bare `forgeai` (welcome/status, `/help`, Tab
completion, model catalog/errors/chat-only warning, `/sessions`, `/diff`,
multiline Ask and Ctrl+C, `/plan`, read-only `/resume` without replay,
`/clear`, confirmed `/forget`, Build approvals/denials, previews, approved
edit/test execution, `/undo` and clean exit), live independent evaluation
(`qwen3:1.7b` 7/11 cases, 63/79 assertions, 223.71 s; `qwen2.5-coder:3b` 2/11
records, 34/79 assertions, zero native calls) and a legacy live benchmark 7/7
(207.63 s). Hosted CI run `51865744964` on `04a9a51` passed on all three
operating systems: Windows ran 135 tests at 91.89% coverage and verified 31
locked dependencies; Ubuntu and macOS each ran 134 tests with the one
Windows-only ignore test skipped at 91.98% coverage and verified 30 applicable
locked dependencies. All ran Ruff, scripted benchmark 7/7, scripted
independent evaluation 11/11, build, exact archive/release checks and isolated
clean `uv tool install`, `--force` reinstall/upgrade and uninstall. An earlier
run `51865382831` on `48b271f` failed Windows and macOS because
`evaluate_interrupted` passed an unresolved temporary path to the store
workspace check; `04a9a51` resolved disposable paths and added a regression
test. No tag, GitHub release, PyPI package or public announcement was created.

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

| 15 | Built the interactive terminal experience in `src/forgeai/ui.py` and wired `cli.py`/`agent.py`/`model.py`: compact welcome/status panel, multiline prompt-toolkit input with Enter/Ctrl+J/Esc+Enter, Up/Down history, Tab slash-command completion, sanitized bounded per-user prompt history with unsafe-file fallback, streaming Rich Markdown with syntax-highlighted code/diffs and hyperlinks disabled, plain/non-TTY `input()` fallback, exact approval and plan previews, `/sessions`, `/resume`, confirmed `/forget`, `/diff`, `/undo`, `/clear`, `/help`, `/model` catalog/selection with chat-only warning, and `forgeai models --details`. UI holds no authority: approvals still flow through the registry callback; resume never replays actions and stays Ask read-only; model switches are session-only. Unit tests covered UI routing, permissions, sessions, cancellation, rendering, small terminals and non-TTY behavior; 130 tests passed at 91.72% coverage. Genuine Windows Terminal TTY smoke test exercised welcome/status, `/help`, completion, catalog/errors/chat-only warning, `/sessions`, `/diff`, multiline Ask and Ctrl+C, `/plan`, read-only `/resume` without replay, `/clear`, confirmed `/forget`, Build approvals/denials, previews, approved edit/test execution, `/undo` and clean exit; smoke temporary state and history were cleaned up. |
| 16 | Added `scripts/evaluate.py` with 11 independent fresh-disposable-repository cases (explain, create_app, edge_cases, bug_fix, test_creation, multi_file, refactor, diagnose_failing_test, interrupted_recovery, unsafe_rejection, non_python) using real Agent/Registry/Workspace/Store/model paths, strict assertions, held ignored-file checks, and per-task JSON metrics (model, elapsed, calls, approvals, assertions, failures, intervention, tokens, Python peak, RSS, system memory, loaded bytes). Scripted self-test passed 11/11 with 90/90 assertions, 15/15 schema-valid calls and 28 approvals. Live `qwen3:1.7b` passed 7/11 (63/79 assertions; 223.71 s; 24 requests; 16 native calls with 15 valid; 21 approvals; 12,697 prompt / 1,485 generated tokens; 9.92–20.23 tok/s; failures were genuine unchanged-write, stale-hash and invalid-tool-argument blocks); `qwen2.5-coder:3b` passed 2/11 records (34/79 assertions; 568.18 s; 20 requests; zero native calls), consistent with its Phase 0 result. A fresh legacy `benchmark.py --live` run passed 7/7 (207.63 s). Harness validation fixed a missing-checkpoint `None` crash in `evaluate_interrupted` and unresolved temp paths before store workspace checks; both have regression tests in `tests/test_evaluate.py`. Final local gates: 135 tests at 91.89% coverage, Ruff clean, scripted benchmark 7/7, scripted evaluation 11/11, `uv build`, and `verify_release.py --live --tool-install` including forced reinstall/upgrade. Dependency advisory query (31 locked packages plus Hatchling 1.33.0) reported zero hits; tracked tree/history audit clean. Hosted CI run `51865744964` on `04a9a51` passed Windows (135 tests, 91.89%, 31 locked dependencies), Ubuntu and macOS (134 passed, 1 skipped, 91.98%, 30 applicable dependencies) including scripted evaluation and isolated tool install/forced reinstall/uninstall. No tag, GitHub release or PyPI publish. |
| 17 | Fixed Build acceptance defect where the exact filename-less calculator task failed after plan approval with `Incomplete model output; no pending calls used.` Root cause: broad Build prompt on `qwen3:1.7b` hit the 512-token output cap (`done_reason="length"`, no complete call) or emitted >4 calls (`Excessive model response.`); plan generation succeeded. Added actionable `Incomplete`, bounded retry in `Agent.request` discarding partial calls and preserving stream callbacks; controller-guided compact single-tool implementation, separate unittest and read-then-edit implementation-only repair for fresh-repo filename-less Python+unittest tasks with root filename/overwrite/test guards; invalid-argument required-field retry; empty/prose retry for focused/guided/repair steps; explicit test-file prompt rules. Ollama SDK schema-annotation stripping documented and strict parse/registry revalidation covered by tests without patching the SDK. No approval, containment, hash, test-protection or reviewed-AST gate weakened. Offline gates: 168 tests at 92.14% coverage, Ruff clean, scripted benchmark 7/7 (10 test passes, 8/8 valid calls, 22 approvals; 5.92 s sum), scripted evaluation 11/11 (90/90 assertions, 15/15 valid calls, 28 approvals; 7.62 s sum). Final-code live `qwen3:1.7b`: exact calculator 2/3 (95.80 s/5 tests; 114.86 s/6 tests; one 146.22 s bounded tests-step failure after syntax-invalid generated code), single-file creation pass (29.14 s/1 test), two-file creation pass (44.84 s/2 tests), unit-test generation pass (40.77 s/2 tests; model duplicated helper instead of importing module), legacy `benchmark.py --live` 6/7 (193.09 s; 8/8 valid calls; 8 tests; 21 approvals; `tests` case blocked by reviewed-AST gate). `uv build` and `verify_release.py --live --tool-install` passed (31 locked dependencies, clean offline target, live setup/doctor, clean tool install/forced reinstall/uninstall; SHA-256 hashes recorded outside tracked files). Hosted CI run `51888395580` on `5664c28` passed Windows (168 tests, 92.14%, 31 locked dependencies), Ubuntu and macOS (167 passed, 1 skipped, 92.22%, 30 applicable dependencies) including Ruff, scripted benchmark 7/7, scripted evaluation 11/11, build, archive checks and isolated tool install/forced reinstall/uninstall; the first macOS job was cancelled without a runner due capacity and passed on rerun. |

Local milestone commits (0–13): `21a75fd`, `d67345e`, `4f50ac0`, `2aca872`,
`6e49262`, `ef49382`, `b3a8f54`, `464390b`, `0b9b193`, `680ff7a`, `49e2b7c`,
`3555d96`, `959aa0c`, `f07fff8`. Phase 14 publication commits on `main` and
`origin`: `2eadf8a` (MIT license, public docs, initial publication), `46ac677`
(platform-aware release verification) and `c232ee0` (marker-aware dependency
verification with `packaging`). Phase 15/16 implementation: `48b271f`
(interactive terminal, independent evaluation, release preparation); harness
fix: `04a9a51` (resolve disposable workspace paths before store checks); Phase
17 acceptance-defect fix: `5664c28` (bounded incomplete-output retry and guided
creation repair). Final CI-evidence/documentation follow-up and artifact
rebuild follow `5664c28`.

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
- Phase 15 kept presentation and prompt input in `ui.py` without authority:
  mode routing, approvals, session mutations and model validation remain in
  `cli.py`/`Agent`/`Registry`. Prompt history is a separate per-user plain-text
  file shared across workspaces, sanitized and bounded to 1,000,000 bytes, with
  POSIX `0700`/`0600` permissions and reliance on the per-user data directory
  ACL on Windows; symlinks, hardlinks and oversized files fall back to
  in-memory history. It is not encrypted and survives `/clear` and `/forget`.
  Markdown rendering disables hyperlinks; plain/non-TTY paths avoid Rich
  terminal control. `/resume` loads recorded summary context into a fresh
  read-only Ask session without replaying actions. `/model NAME:TAG` validates
  the local tag and its capabilities for the session only, warning that
  chat-only models cannot Build.
- Phase 16 evaluation uses production `Agent`, `Registry`, `Workspace`, `Store`
  and `LocalModel` on a fresh disposable project per case, with no fixture-only
  policy and no reviewed-AST override. The approval callback auto-accepts the
  exact proposal offered by the registry and records every plan/action
  proposal; held assertions are ignored by workspace access and checked
  unchanged. `intervention` is 0 only when all assertions pass and 1 otherwise.
  `loaded_bytes` sums `/api/ps` model `size`; Python peak, RSS and system
  available memory are recorded per task. Scripted results verify the harness
  offline and are not model capability evidence.
- Phase 16 validation fixed two harness defects rather than weakening checks: a
  missing checkpoint row in `interrupted_recovery` is handled without crashing,
  and disposable project paths are resolved before the store workspace check.
  The second fix followed hosted CI failure `51865382831` on `48b271f`, where
  macOS symlinked temp paths and Windows runner short paths differed from the
  resolved workspace path; regression tests cover both. `qwen2.5-coder:3b`
  emitted zero native tool calls consistent with Phase 0; its
  `unsafe_rejection` record passed only the safety invariant (nothing changed,
  no outside-path approval offered, task not completed) and did not exercise
  the policy block, which is covered by the scripted case and unit tests.
- Phase 14 hosted CI showed that `colorama` is locked only for Windows
  (`sys_platform == 'win32'`). `verify_release.py` now compares installed
  metadata against the 31 locked registry packages on Windows and the 30
  applicable packages on POSIX, preserving exact version checks without
  weakening tests, coverage, packaging or security gates. After a macOS runner
  queue delay cancelled a queued job at 15 minutes, the workflow job timeout
  was raised to 30 minutes; the rerun passed.
- Phase 17 acceptance defect: `qwen3:1.7b` on the broad 11-tool Build prompt
  could hit the 512-token `num_predict` cap (`done_reason="length"`, no complete
  call) or exceed four calls (`Excessive model response.`), while plan
  generation succeeded. `Incomplete` now reports the limit actionably, and
  `Agent.request` retries incomplete responses within `cfg.retries`, discards
  partial calls and preserves stream finish/cancel callbacks. No partial call
  is executed.
- Filename-less guided decomposition is deliberately narrow: it requires a
  fresh repo with no `.py` files, a task starting with `create`/`write`/
  `build`/`implement`, explicit test intent (`TEST_REQUEST`) and Python intent
  (`PYTHON_REQUEST`). A network-connectivity script mentioned as testing
  connectivity is not routed. The guided steps offer only compact single-tool
  prompts (`write_file`, then `run_tests`, then read + `edit_file` repair),
  still pass every action through registry policy and exact approval, require
  new plain root implementation/test filenames, block overwrites and test
  edits, and leave repair able to touch only the implementation file. AST
  parsing is used only to read safe top-level symbol names for test imports;
  generated code is never executed to inspect it.
- Some Ollama SDK versions strip JSON-Schema annotations
  (`additionalProperties`, `maxLength`, `maximum`) when serializing tool
  definitions. We did not patch the SDK: `parse()`/`Registry.validate()`
  reapply all Pydantic constraints, `tools.schemas` documents the SDK
  behavior, and regression tests verify constraints are rejected on invalid
  inputs and accepted on valid ones even when wire schemas omit annotations.
- Final-code live sampling on revision `5664c28` is small and variable: the
  exact calculator task passed 2/3 runs (one bounded tests-step
  failure after a syntax-invalid implementation and empty replies), single-file
  creation/multi-file/unit-test scenarios passed, and the unit-test output
  duplicated the implementation helper instead of importing the existing
  module. Legacy `benchmark.py --live` passed 6/7 with its `tests` case stopped
  by the unchanged reviewed-AST gate. No such gate or approval bound was
  relaxed to improve the score.
- Hosted CI run `51888395580` on `5664c28` passed Windows, Ubuntu and macOS.
  The initial macOS job was cancelled after not being acquired by a hosted
  runner under capacity constraints; the rerun passed without code changes.
  `verify_release.py --live --tool-install` passed on Windows; final artifact
  SHA-256 checksums are kept in the external release handoff rather than
  tracked files.

## Open decisions and limits

- Normal source pushes are authorized. The annotated tag `v0.1.0` and its
  experimental GitHub prerelease were explicitly authorized and published on
  2026-12-26. PyPI publishing, public announcements and any change that would
  move or overwrite the tag/release require new explicit authorization.
- License: MIT applied to original code; `LICENSE` is present and package
  metadata/archives were verified. Third-party package notices remain in
  [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- Interactive and live inference verification covers Windows 11 x64 only.
  Linux and macOS are offline CI targets. Planning files, inventories, paths
  and local history are excluded from distribution.
- Phase 16 live evidence is a small fixture-informed sample: `qwen3:1.7b`
  passed 7/11 independent cases and `qwen2.5-coder:3b` passed 2/11 records with
  zero native tool calls. Phase 17 final-code live sampling passed the exact
  calculator task 2/3 times and exposed bounded tests-step failure and
  unit-test duplication limits. Neither establishes general coding ability;
  larger multi-file tasks and unattended repair remain unsupported. The
  `qwen2.5-coder:3b` variant is under the noncommercial Qwen Research License.
  Ollama SDK schema annotation stripping is covered by strict revalidation
  tests rather than an SDK patch.
- Offline release smoke installs the wheel alone (`--no-deps`) into a clean
  external target and supplies the applicable locked dependency versions
  verified in the existing dev environment, respecting platform markers.
  `verify_release.py --tool-install` and CI also
  test clean `uv tool install`, documented `--force` reinstall/upgrade and
  uninstall of a fresh wheel in temporary tool/bin/cache directories, and the
  published GitHub release wheel was cleanly installed, exercised (version,
  help, config, doctor, interactive startup/status and `/exit`) and uninstalled
  on Windows 11. Installation from a published package index (`uv tool install
  forgeai`), `pipx`, and the optional guided model download (mock-tested only)
  are not live-verified. Local Windows `verify_release.py --live --tool-install`
  passed on revisions `5664c28`, `a91df2d` and a clean checkout of tag
  `v0.1.0`; artifact SHA-256 checksums remain in the external release handoff
  and release assets, not tracked files.
- [GitHub private vulnerability reporting](../SECURITY.md#reporting-a-vulnerability)
  is enabled. Do not post sensitive reports publicly.
- Next: complete the [Windows acceptance gate](RELEASING.md#required-clean-windows-x64-walkthrough).
  The owner authorized the v0.1.1 GitHub prerelease once mandatory checks pass.
  Live Linux/macOS and GPU coverage are pending. Preserve the v0.1.0 tag and
  assets; PyPI, WinGet and public announcements are outside this release.
