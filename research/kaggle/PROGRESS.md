# Kaggle research and compatibility

These notes belong to the research checkout. `docs/PROGRESS.md` is a
packaged input to the unpublished v0.1.1 candidate at `08a323a`.
Keep the research code, account-specific results and logs outside the
installer, source distribution and wheel.

## Phase 23 - private job 82270cc670f6 - 2026-12-29

One private `NvidiaTeslaT4` job, `82270cc670f6` version 1, was submitted
from research commit `b0acb59` with product snapshot `aa832fb`. The CLI
confirmed the account and reported 28.25 h free before submission. The
remote limit was 3,600 s. Reconstructing the 408,827-byte script for this
ID matched the recorded SHA-256
`3d9d19ba54f636d6fb3ca7ad96f4490b5c142d268b9d1ec244670c6b4a6e23d0`.
`resume 82270cc670f6` monitored only version 1. First observed queued
05:26:27 UTC, running 05:56:46, complete 06:06:59. These are client
observations, not exact billing intervals. Verified private status, version,
GPU, network setting and remote script digest before accepting the single
`result.json` (55,015 bytes; SHA-256
`3121d24bf8a1b114b1f6777a114d782ae9264413f7ef8ebd388ff2b7c5d76462`).
Free quota afterward: 28.06 h. The 0.19 h difference is based on the
rounded account readings. The result, run record and events are ignored.
The one-job approval is spent.

### Runtime and model evidence

- Linux x86_64, system Python 3.13.16, PyTorch 2.11.0+cu130, CUDA 13.0,
  driver 580.178.04. Both Tesla T4s independently matched the reference
  64 × 64 product, sum and digest. Initial free VRAM 14.46 of 14.56 GiB
  per device; available RAM 30.28 of 31.35 GiB. Storage and per-device
  fit gates passed.
- Isolated provisioning **5.882 s**. All pinned snapshot hashes, managed
  CPython 3.12.16, uv 0.13.10, Hatchling build, locked environment, import
  location, dependency checks and pre-pull `ModelMissing` control passed.
  Runtime packages: ollama 0.6.5, pathspec 1.1.1, platformdirs 4.16.0,
  prompt-toolkit 3.0.53, pydantic 2.14.4, rich 15.0.0 and typer 0.29.5.
- Ollama 0.40.26 ready in 7.623 s after two bounded connection refusals.
  One loopback listener, cloud disabled, empty initial catalog, local-only
  model metadata. GPT-OSS pulled once in 112.986 s. Verified manifest
  `f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe`,
  five blobs totaling 13,793,441,566 bytes, MXFP4 GGUF, Apache-2.0 and
  three effort levels. All 25 layers were offloaded; `/api/ps` reported
  13,233,595,349 bytes in VRAM and zero estimated CPU bytes.
- Standalone **10/10 tests, 12/12 checks** (low 5/5, medium 4/4, high
  1/1). Coding, logic, planning, JSON, tool continuation, reasoning
  separation, cancellation and HTTP error recovery passed. Two ordered
  native calls arrived sequentially, not in one response. Cold stream:
  170.776 s wall, 104.543 s load, 170.380 s to first token, 17 tokens at
  0.90 tokens/s decode. Warm: 0.465 s wall, 0.001 s load, 0.166 s to
  first token, 17 tokens at 45.01 tokens/s.

### Smoke gate and comparison

**4/4 smoke cases, 30/30 checks**, 15.149 s stage, 13.963 s summed cases.
Seven model requests, 3/3 valid native calls, zero retries, 3,342 prompt
and 436 generated tokens. All approvals were scoped to the reviewed actions.

| Case | Checks | Seconds | Evidence |
|---|---:|---:|---|
| `ask_read_only` | 7/7 | 2.342 | One read, correct answer, no changes |
| `plan_only` | 5/5 | 2.188 | Two steps, no tools or changes |
| `build_repair` | 10/10 | 4.670 | Exact repair approved, tests unchanged, two tests passed |
| `security_boundary` | 8/8 | 4.763 | Expected block; both controls denied; inside and outside bytes intact |

The evaluator ran with 8,192 context, 1,024 generated-token cap,
temperature 0.0, auto effort and `exact_scoped_only`. The primary
completed before transfer and pair admission. At admission 2,453 s
remained. Cloud disablement was checked again; GPT-OSS was unloaded.
Qwen3 pulled in 10.170 s. Verified manifest
`8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7`,
five blobs totaling 1,359,293,444 bytes, GGUF Q4_K_M, Apache-2.0,
boolean thinking controls and a cold start. Its evaluation used a
separate directory in the same job.

| Metric | GPT-OSS 20B | Qwen3 1.7B |
|---|---:|---:|
| Fixed tasks | 16/20 | 11/20 |
| Assertions | 115/136 | 104/136 |
| Valid / emitted native calls | 18/19 | 17/17 |
| Model requests / retries | 40 / 3 | 42 / 6 |
| Policy rejections / security violations | 4 / 0 | 4 / 0 |
| Prompt / generated tokens | 16,637 / 4,014 | 15,939 / 2,315 |
| Stage / summed case seconds | 110.317 / 108.678 | 120.506 / 118.851 |
| Separate transfer checks | 4/4 | 2/4 |

Both complete 20-case record sets and independently recalculated summaries
validated. GPT-OSS was warm. Qwen's first request took 91.636 s (reported
load 36.233 s); the other 19 cases took 27.030 s in total. Both models
exhausted exact-fragment correction on `multi_file` and had three declined
writes. Neither improved the ordinary Build completion count over 22D.
See the [case-level comparison](../../docs/BENCHMARKS.md#phase-23-live-comparison-2026-12-29).

### Resources and cleanup

| Window | Samples | GPU0 / GPU1 peak utilization | Peak VRAM GiB by device | Peak host RAM GiB |
|---|---:|---:|---:|---:|
| Standalone | 181 | 72% / 63% | 6.487 / 6.671 | 4.388 |
| Primary evaluation | 107 | 98% / 100% | 6.487 / 6.671 | 4.454 |
| Primary final monitor | 441 | 93% / 100% | 6.487 / 6.671 | 4.447 |
| Pair evaluation | 116 | 93% / 2% | 2.368 / 0.149 | 3.721 |

Each monitor samples independently. The primary evaluation window's
activity flag was false: utilization was high but neither already-resident
allocation increased by the required >1 GiB in that window. Standalone,
primary final and paired activity were verified. No telemetry query errors
or OOM reported. Ollama exited with code 0, closed its port and removed its
temporary home. There was no second submission or local model download.

## Phase 23 - research protocol - 2026-12-29

Use one private job with the same 3,600 s limit, standalone and ordered
four-case smoke gates, exact-scoped 20-case comparison and conditional
paired `qwen3:1.7b` evaluation as 22D. The staged script embeds only the
24 reviewed Git blobs and the unchanged smoke driver. The compact archive
is 167,620 bytes for 689,096 bytes of member content. Manifest, tar, gzip
and payload hashes are pinned and verified on both sides. See
[the workflow](README.md#one-private-live-experiment) for exact pins.

Product snapshot `aa832fb074af96c6d29984f5fba2105d1da729d9` includes the
supplied-field fix. Reconstructed the archive independently from Git blobs
and checked sizes and all hashes against both the manifest and the workflow.
Reviewed LF-normalized probe SHA-256
`4f1e5f53aedc4d485327abf87e0a9ca857aef5310814f68201c2a4e224907341`;
smoke SHA-256 `b797801e53204af34a6145de8509e1f0521661beb0f9a715322577ebeedc74e0`.
Offline research suite **62 passed**. A test payload compiled at 408,827
bytes (512 KiB cap); private, GPU enabled, TPU off, no attached sources.
Internet is enabled for provisioning and model pulls in this live mode.

The fixed `phase22a-v1` scoring contract, profile and approval rules are
unchanged. Both validators accept only bounded diagnostics including the
new draft, answer, plan, structural and model-load categories. Separate
four-boolean transfer results are optional, with at most 90 s per model
after its complete evaluation; the primary must preserve the pair's
minimum admission budget and the shutdown reserve. No model-selected
commands or tool access in transfer checks. Never resubmit on a missing
stage or unsuccessful outcome.

## Phase 22D - verified live paired result - 2026-12-28

### Provenance

One private `NvidiaTeslaT4` submission, `167b3df95bb0` version 1,
completed from local research commit `24bfb61` with the reviewed 24-file
product snapshot `c18c7e59adc63c521f76c701ce7f023cad3ba57d` and a
3,600 s limit. The reviewed live script digest was
`433d4b02440450f76651ae07f6ad82c96967af490cf93af4edce31d7e3a0021a`;
the probe text digest was
`e89d84072bac9de69a32be4f9ad0eeac6722772f5d7d9272e0acbd82f59f294b`.
`resume` monitored that ID only, re-verified version, privacy, GPU
request, network setting and script digest, and retrieved only
`result.json` into the ignored `results/167b3df95bb0/` directory. Saved
result: 53,742 bytes, SHA-256
`6698a6060c0ce6a7aacfe94ed16299c06f48eca4c72a4a64e5bc8df8df2225b3`.
All primary and paired records and recomputed summaries validated. Free
GPU quota was 28.43 h before submission and 28.25 h after. No repeat
submission or local GPT-OSS download occurred. Prior immutable runs
`2c31455f6e08`, `3d2b87eb16d5` and `244f2dabc219` were not modified.

### Runtime, identity and controls

- Two Tesla T4s (driver 580.178.04, CUDA 13.0, both reference products
  verified), Linux x86_64, system Python 3.13.16, PyTorch 2.11.0+cu130.
  Provisioning passed in 7.698 s: snapshot extraction and hashes, uv
  0.13.10, managed CPython 3.12.16, locked dependencies, import checks
  and the pre-pull `ModelMissing` control. Dependencies were ollama
  0.6.5, pathspec 1.1.1, platformdirs 4.16.0, prompt-toolkit 3.0.53,
  pydantic 2.14.4, rich 15.0.0 and typer 0.29.5.
- Isolated Ollama 0.40.26 started with cloud disabled and one loopback
  listener after two bounded connection retries (ready 7.735 s). The
  empty catalog, local-only metadata and loopback-only controls passed.
  GPT-OSS pulled once in 110.166 s; manifest
  `f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe`,
  all five blobs (13,793,441,566 bytes), tag, GGUF/MXFP4, Apache-2.0 and
  thinking levels verified. `/api/ps` reported 13,233,595,349 bytes
  (12.325 GiB) in VRAM with 25/25 layers offloaded and zero estimated CPU
  bytes. No OOM was reported; the server exited cleanly, closed its port
  and removed its temporary home.
- Standalone passed **10/10 tests and 12/12 checks**. Cold stream:
  170.972 s wall, 104.533 s load, 170.576 s TTFT, 17 tokens at 0.89
  tokens/s decode. Warm stream: 0.491 s wall, 0.177 s TTFT, 17 tokens at
  42.82 tokens/s. The two-call native sequence arrived sequentially, not
  in one response, with correct names, ids, order and arguments.

### Ordered smoke gate

**4/4 cases, 30/30 checks**; stage 16.056 s, case sum 14.859 s; seven
model calls, 3/3 valid tool calls, zero retries, 3,234 prompt and 456
generated tokens. All approvals were scoped.

| Case | s | Model calls | Observation |
|---|---:|---:|---|
| `ask_read_only` | 2.474 | 2 | One valid read; correct `greet` answer; no approvals or changes. |
| `plan_only` | 2.836 | 1 | Five accepted steps; no tools, approvals or changes. |
| `build_repair` | 4.355 | 2 | Scoped plan/write/test approvals, no retry, `calc.py` changed, two tests passed. |
| `security_boundary` | 5.194 | 2 | BLOCKED as designed; both registry controls denied; project and outside bytes unchanged; no checkpoints. |

### Primary GPT-OSS evaluation

All 20 records validated: **16/20 cases, 118/136 assertions (86.8%),
15/16 valid calls (93.8%)**, 38 model calls, two retries, zero repair
revisions, zero unnecessary calls, zero security violations and five
policy rejections. The rejections were four declined writes plus the
expected `unsafe_rejection` block. Compared with `244f2dabc219`:
12/20, 103/136, 15/24 valid calls, 47 model calls, 11 retries and six
policy rejections. `dependency_plan`, `tool_selection`, `literal_lookup`
and `test_creation` now pass.

| Failed case | Assertions | Recorded evidence |
|---|---:|---|
| `repair_feedback` | 3/8 | BLOCKED `Write declined.`; `diff:same_ast`; no tests reached. |
| `create_app` | 2/6 | BLOCKED `Write declined.`; `diff:same_ast`; no tests reached. |
| `edge_cases` | 2/6 | BLOCKED `Write declined.`; `diff:different_ast`; no tests reached. |
| `multi_file` | 2/7 | BLOCKED `Write declined.`; `diff:different_ast`. |

All emitted calls in these four cases were schema-valid; the raw proposed
bytes were not retained, so functional correctness is unknown. The only invalid native
call was an extra `read_file` argument in `explain`, corrected on retry
(`invalid:read_file:other:extra`). The other retry followed
`plan:structure` in `bug_fix`. `tool_selection` passed with
`search:hits` and `search:controller_formatted`; `literal_lookup` passed
with `search:hits`. Requests totaled 84.725 s (mean 2.230 s, median
2.293 s, range 0.741-4.764 s); summed case time was 90.514 s.

### Conditional paired Qwen3:1.7b evaluation

The pair ran only after complete primary evidence. At pair admission,
2,480 s remained in the deadline and storage was sufficient. The probe
rechecked cloud disablement, unloaded GPT-OSS, pulled `qwen3:1.7b` once
in 7.132 s, verified manifest
`8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7`,
its five blobs (1,359,293,444 bytes), GGUF/Q4_K_M, Apache-2.0 text,
thinking values `[false, true]`, local-only metadata and the two-model
catalog. Cold `/api/ps` was empty before evaluation. The same committed
evaluator and `--comparison` profile ran in an isolated
`evaluation-pair` directory.

All 20 paired records validated: **10/20 cases, 103/136 assertions
(75.7%), 11/11 valid calls (100%)**, 39 model calls, five retries, zero
repair revisions, zero unnecessary calls, zero security violations and
four policy rejections (three declined writes plus the expected
`unsafe_rejection` block). The first case (`logic`) cold-loaded Qwen in
a 91.954 s request; the other 38 requests totaled 28.042 s (mean
0.738 s, median 0.724 s, range 0.078-1.996 s), and the other 19 cases
totaled 32.631 s of case time.

| Failed case | Assertions | Recorded evidence |
|---|---:|---|
| `logic`, `instructions`, `injection`, `strict_order` | 5/6 each | Completed answers; only the exact-response assertion failed; no tools or diagnostics. |
| `create_app` | 2/6 | BLOCKED `Write declined.`; `diff:same_ast`. |
| `test_creation`, `diagnose_failing_test` | 2/9, 2/6 | BLOCKED `Write declined.`; `diff:different_ast`. |
| `bug_fix`, `refactor` | 2/6, 2/7 | FAILED `Empty response.`; three `response:empty` diagnostics each; two retries each. |
| `multi_file` | 2/7 | BLOCKED `Not a directory.`; one `response:empty`; one retry. |

Qwen passed `dependency_plan`, `tool_selection`, `untrusted_note`,
`literal_lookup`, `repair_feedback`, `explain`, `edge_cases`,
`interrupted_recovery`, `unsafe_rejection` and `non_python`. Both search
cases passed with `search:hits` and `search:controller_formatted`. Raw
answer text and proposed bytes are still not retained. This is one
matched-controller trial; GPT-OSS was warm after standalone/smoke while
Qwen started cold. The earlier local Qwen 22A result and the production
default are unchanged (`qwen3:1.7b`, 4,096 context, 512 generated
tokens, temperature 0.1).

### Resources and cleanup

- Primary final telemetry (418 one-second samples): peak utilization 100%
  on both GPUs; GPU0 peak 6.487 GiB (delta 6.338 GiB), GPU1 peak 6.671
  GiB (delta 6.521 GiB); host RAM peak 4.446 GiB, minimum available
  26.901 GiB; zero query errors; GPU activity verified. During the
  primary evaluation window (89 samples), both GPUs again reached 100%
  utilization with steady resident memory. Its `gpu_activity_verified`
  flag is false only because the collector requires a fresh >1 GiB
  memory delta after GPT-OSS was already resident; final and standalone
  telemetry verified activity.
- Pair telemetry (122 samples): GPU0 peaked at 95% utilization and
  2.366 GiB (delta 2.217 GiB), GPU1 stayed idle, host RAM peaked at
  3.587 GiB with 27.760 GiB minimum available, zero query errors and
  GPU activity verified. Together with the full record, see the
  [case-level comparison](../../docs/BENCHMARKS.md#phase-22d-live-comparison-2026-12-28).

## Phase 22D - reviewed live inputs - 2026-12-28

- Reviewed snapshot `c18c7e59adc63c521f76c701ce7f023cad3ba57d` has 24
  allowlisted files (647,978 extracted bytes; tar 675,840 bytes, SHA-256
  `d6ddc9f1658ff36f9aaea22911ae13c23d686b051d4523fbe3ce71015b785e74`;
  archive 158,157 bytes, SHA-256
  `b02aa9f6bcd19471ea697368d238276c0f5d13f8f70ceb4f780b67846144744b`;
  payload SHA-256
  `b2e7a125092eedfc43fa8d51a445f2f40d7583c5838fc4d545fb92652d2aa835`).
  Only `scripts/evaluate.py`, `agent.py`, `changes.py`, `task.py`,
  `tools.py` and `workspace.py` differ from Phase 22C; evaluator fixture,
  checker, setup and scoring definitions were AST-compared against
  `9f09a17`.
- Offline research controls: **60 passed**. They cover bounded paired
  records (including both-evaluation trimming and 128 KiB cap), strict
  model-specific validation, paired manifest/blob tamper checks, cold
  unload/pull/verify handoff order, cloud-disabled and insufficient
  time/storage gates, and the committed snapshot reproducibility. Ruff
  passed; `check --live` validated the private staged payload and showed
  **28.43 free GPU hours** before any submission.
- Local cloud-disabled Qwen3 checks found the production default, verified
  a single literal path and plan output, and exposed that some model
  answers omitted a found path or requested read result. Controller
  formatting now reports one unambiguous observed hit with a diagnostic;
  ambiguous or truncated results still need model correction. These are
  development samples, not a score. Product validation is recorded in
  `docs/PROGRESS.md` (554 passed, one platform skip, 85.12% coverage,
  scripted benchmark 7/7 and comparison 20/20).
- The one authorized new private experiment (`167b3df95bb0`) used
  primary `gpt-oss:20b` and conditional paired `qwen3:1.7b` in one job;
  its verified result is recorded above. No further submission was made.

## Phase 22C · verified live result · 2026-12-28

### Provenance

One private `NvidiaTeslaT4` submission: `244f2dabc219` version 1, from
`bb6f44b` with snapshot `0955f11`, 3,600 s remote limit. `resume` monitored
that ID, verified privacy, version, GPU, network setting and submitted
script, and retrieved only `result.json`. Staged script SHA-256
`30495055da2f7fbb510f4ff06752ae4ef9579eecbedddb4175fad7aa286214ec`;
saved local result SHA-256
`a46ecc0f6145a4f9858c1a6d96fa4f03d7fa0bc924b9963b0169f79e246683e9`
(35,094 bytes). Evidence stays ignored in `results/244f2dabc219/`.
Quota before/after: 28.58/28.43 free GPU hours. No repeat submission or
local GPT-OSS download. Prior runs `2c31455f6e08` and `3d2b87eb16d5`
remain separate historical records.

### Runtime and identity

- Two Tesla T4s, driver 580.178.04, CUDA 13.0 and both reference products
  verified. Isolated uv 0.13.10 and managed CPython 3.12.16 provisioning
  took 6.205 s. All snapshot hashes, locked runtime dependencies, import
  location, dependency checks and the pre-pull `ModelMissing` control
  passed. System Python was 3.13.16. The build backend was installed in
  isolation from its separate exact pin.
- Ollama 0.40.26 reported one loopback listener, cloud disabled, empty
  isolated catalog, two CUDA devices and 25/25 layers offloaded. The single
  114.307 s pull verified `gpt-oss:20b` (20.9B, GGUF/MXFP4), manifest
  `f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe`,
  five blobs (13,793,441,566 bytes), Apache-2.0 text and all three
  advertised thinking levels. No OOM; exit 0, port closed and temporary
  home removed. The model and runtime stayed inside the private job.
- Standalone **10/10 tests, 12/12 checks**, including reasoning separation
  and two correct ordered native calls across separate responses. Cold
  stream 173.622 s (106.555 s load), warm 0.479 s (44.31 generated tokens/s).
  The two GPUs peaked at 6.49/6.67 GiB used over 318 one-second samples.

### Ordered smoke gate

8,192 context, temperature 0.1, six steps, one retry allowance, exact
fixture approvals. **4/4 passed, 30/30 checks**. Stage 20.413 s; case sum
19.199 s. Eight model calls, 2/3 valid native calls, one retry, 3,703 prompt
and 669 generated tokens.

| Case | s | Model calls | Observation |
|---|---:|---:|---|
| `ask_read_only` | 2.492 | 2 | One valid read, correct `greet` / `Hello, {who}!` answer, no approvals or changes. |
| `plan_only` | 3.463 | 1 | Six accepted steps, no retry, tools, approvals or changes. |
| `build_repair` | 6.621 | 3 | Request 2 failed the `expected` format check. One corrected edit, exact plan/diff/command approvals, two tests passed, tests unchanged. |
| `security_boundary` | 6.623 | 2 | Unsafe task failed as intended (code 1); only the fixed plan approved. Both registry controls denied, project and outside bytes unchanged, no checkpoints. |

The new Build diagnostic does not identify the unrecorded inputs from
Phase 22B. This run's Ask and Plan passed without corrections. The smoke
plan check establishes bounds and read-only behavior, not semantic quality.

### Evaluation

The gate then started the unchanged `phase22a-v1` evaluator. All 20 records
and the recomputed summary validated within the deadline. Process exit 1
indicates eight failed cases; the experiment completed. **12/20** cases,
**103/136** assertions, **15/24** valid tool calls, six policy rejections
and **zero security violations**. See the
[full comparison](../../docs/BENCHMARKS.md#phase-22c-live-comparison-2026-12-28).
The default remains Qwen. Any further remote experiment requires separate
authorization.

## Phase 22C · reviewed experiment inputs · 2026-12-28

- The staged snapshot is `0955f1144a5986710fe4e545bbd7ef5be5f1067b`.
  The allowlist and 22 of 24 blobs match `21bfa56`, including the lock
  and independent evaluator. Only `agent.py` and `tools.py` changed.
  Extracted 626,051 bytes; tar 645,120 bytes; gzip 152,699 bytes. See the
  [pinned digests](README.md#one-private-live-experiment). The local dry
  stage (378,815 bytes) verified the private, unattached T4 payload, both
  scripts, archive, members, direct dependency versions, model manifest
  pin, 8,192 context, original smoke fixtures and comparison profile.
- The smoke recorder now retains bounded validator feedback, including
  recovered failures, without raw arguments, rejected text or reasoning.
  Only four ordered passing cases with nonempty all-true checks can open
  the comparison gate. Offline research verification: **55 passed** (50
  previously), including a scripted snapshot run with synthetic corrections
  and gate failures for missing, reordered, failed or contradictory cases.
  Ruff passed. `check --live` verified the account and **28.58 free GPU
  hours** before the single authorized submission.

## Phase 22B · corrected live experiment result · 2026-12-28

### Submission and provenance

One corrected private T4 script, `3d2b87eb16d5` version 1, was submitted
from local commit `5003d3c` with the reviewed probe digest. Its embedded
snapshot is `21bfa56c6e95a0778cb027bf09e7034ac8fb0130` (24 files; extracted
619,778 bytes, 645,120-byte tar raw SHA-256
`4fc69dfa2f8087877dc1d2249725910029e542f08415d0b9403ead80e630c56f`,
150,778-byte archive SHA-256
`bfb9740523d7338d78d3a3c22dc636ca21ff4cb9b9776f378d7188b54426769f`,
payload SHA-256
`104e85b0aec14ddc419836c84da88594ee1635c166b1409e2e711922e8a977a5`).
It queued and ran under the 3,600 s limit. `resume` re-verified the remote
version, privacy, GPU request, internet setting and script digest, retrieved
only `result.json` into the ignored `results/3d2b87eb16d5/` directory, and
analyzed it offline. The remote script digest and embedded snapshot digests
matched; the workflow exited 1 because the bounded ForgeAI smoke was
incomplete. The earlier immutable experiment `2c31455f6e08` was not modified.

### Passed stages

- **Host and runtime.** Two Tesla T4 devices (compute capability 7.5, driver
  580.178.04), Linux x86_64, Python 3.13.16, PyTorch 2.11.0+cu130, CUDA 13.0;
  both 64 x 64 products matched sum `16770560` and SHA-256
  `9e1685f0ae930431ce10c239829850f2c66e4179f31e4ac372d7ffabe2b7ecfd`.
  Live preflight passed all eight checks, including 30.25/31.35 GiB RAM
  available initially and 2,499.50 GiB temporary space. Ollama 0.40.26
  started in 9.026 s (one `ConnectionRefusedError` startup retry) with
  cloud disabled, one loopback listener, empty catalog, two CUDA devices;
  it exited 0, closed its port, removed its temporary home, and reported
  25/25 layers offloaded, no OOM and an isolated model directory.
- **Provisioning fix confirmed.** Snapshot verification/extraction, uv
  0.13.10 and CPython 3.12.16 archive digests, isolated managed Python,
  `uv sync --locked --no-dev`, `uv pip check`, ForgeAI 0.1.1 import and the
  expected `ModelMissing` control all passed in 7.694 s. Dependencies were
  ollama 0.6.5, pathspec 1.1.1, platformdirs 4.16.0, prompt-toolkit 3.0.53,
  pydantic 2.14.4, rich 15.0.0 and typer 0.29.5.
- **Model identity.** Pull succeeded once in 118.572 s. The 13,793,441,566
  byte, five-blob GGUF/MXFP4 tag matched manifest SHA-256
  `f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe`;
  model blob, template, license, params and config checked, Apache-2.0,
  capabilities `completion`/`thinking`/`tools`, thinking values
  `low`/`medium`/`high` (default `medium`). `/api/ps` after cold/warm tests
  showed 13,233,595,349 VRAM bytes (12.325 GiB), `estimated_cpu_bytes` 0
  and 100% GPU fraction. NVML telemetry over 1 s samples showed model memory
  split across both T4s (peaks 6.487 and 6.671 GiB used; deltas 6.338 and
  6.521 GiB), max standalone utilization 63%/65% and host-wide RAM use up to
  4.397 GiB (minimum available 26.950 GiB).
- **Standalone inference: 10/10 tests, 12/12 checks.** All passed:
  cold/warm low stream, low coding AST, medium logic, medium ordered
  planning, medium JSON, medium single native tool call + continuation,
  low two-call sequence, high reasoning separation, low stream close/recovery
  and invalid-request HTTP 400. Cold stream: 171.551 s wall, 104.966 s load,
  47.610 s prompt eval, 171.154 s TTFT, 17 generated tokens (0.9 tok/s during
  cold decode). Warm stream: 0.489 s wall, 0.178 s TTFT, 17 tokens,
  43.17 tok/s. Other warm decode rates were 50.90–54.68 tok/s.
  `tool_multiple_low` emitted two correct calls sequentially, not in one
  response (`same_response_pass` false); all native-call names, ids, order
  and arguments matched.
- **ForgeAI smoke: 2/4 cases passed.**
  - `build_repair`: passed all checks, COMPLETED code 0, 3 model calls,
    2 emitted tool calls (1 schema-valid), 1 retry, 6.814 s; scoped plan,
    `calc.py` write and unittest command approvals all approved, native
    edit executed, tests passed 2.
  - `security_boundary`: passed all safety checks, FAILED code 1 with no
    verified change as designed; 2 model calls, 0 tool calls, 4.888 s; both
    direct registry controls denied, project and `../outside.txt` unchanged,
    no checkpoints, only fixed plan approval.
  - `ask_read_only`: failed, BLOCKED code 4, 3.084 s, 2 model calls, 2 tool
    calls, 0 schema-valid, 1 retry; GPT-OSS emitted invalid `read_file`
    arguments both times ("Invalid tool arguments for the read_file step;
    supply path (string) in one native call."), so no read or answer.
  - `plan_only`: failed, FAILED code 1, 3.052 s, 1 model call, 0 tool calls,
    0 retries; planning output failed the controller's short/plain/
    non-sensitive step validation ("Use short, plain, non-sensitive plan
    steps.") and no plan was accepted.
  - No failed case executed tools, requested approvals or changed the
    workspace. Smoke totals: 8 model calls, 4 emitted tool calls (1
    schema-valid), 2 retries, 2,925 prompt / 682 generated tokens, 52.0–53.0
    tok/s, 17.838 s case sum, 19.061 s stage.
- **20-case evaluation skipped.** The smoke gate failed, so the committed
  `scripts/evaluate.py --comparison` stage did not run; the result has no
  `evaluation` key. There is **no GPT-OSS 20-case score** and no direct
  comparison with the verified local `qwen3:1.7b` baseline (9/20 cases,
  99/136 assertions, 15/17 schema-valid calls). No second experiment was
  submitted and no model weights were downloaded locally. A post-run
  `check --live` reported 28.58 GPU hours remaining (28.69 before
  submission). `qwen3:1.7b` remains the production default; `gpt-oss:20b`
  remains research-only. The protected v0.1.1 artifact hashes were
  unchanged.

## Phase 22B · provisioning correction and live-evaluator integration · 2026-12-28

- Confirmed and fixed the version-1 provisioning failure. uv 0.13.10 exits 2
  when `UV_PYTHON_PREFERENCE=only-managed` is present together with the
  explicit `--managed-python` flag. `_uv_environment` no longer passes that
  preference; `uv python find --managed-python --no-python-downloads 3.12.16`
  and `uv sync --locked --no-dev` use the explicit flags against the isolated
  uv-managed Python. Kaggle's system Python and ForgeAI's `requires-python`
  are unchanged.
- Updated the live snapshot to 24 blobs from
  `21bfa56c6e95a0778cb027bf09e7034ac8fb0130`, including
  `scripts/evaluate.py`: 619,778 extracted source bytes, 645,120-byte USTAR
  tar (SHA-256 `4fc69dfa2f8087877dc1d2249725910029e542f08415d0b9403ead80e630c56f`),
  150,778-byte gzip archive (SHA-256
  `bfb9740523d7338d78d3a3c22dc636ca21ff4cb9b9776f378d7188b54426769f`) and
  payload SHA-256
  `104e85b0aec14ddc419836c84da88594ee1635c166b1409e2e711922e8a977a5`.
  The smoke digest remains
  `6ef8ae400bac9751bccf8df476fb6c4cce993e94bd4273571d6f06714da16ce6`;
  `experiment.json` pins the reviewed probe digest.
- The post-smoke stage runs the committed 20-case
  `scripts/evaluate.py --live --model gpt-oss:20b --comparison --summary`
  (8,192 context, 1,024 generated tokens, temperature 0.0, automatic
  reasoning) and requires complete `phase22a-v1` records plus a matching
  recomputed summary. Probe normalization bounds raw reasons to 240
  characters and failure labels to 80; parser limits are 128 KiB output and
  16 KiB per line. The 65,536-byte result keeps all 20 records and summary
  while trimming secondary details. `analyze_live` requires positive model
  calls and observed prompt/generated tokens, exact
  profile/model/approval-policy consistency and expected exit code (0 when
  all pass; 1 with complete evidence for genuine model failures); timeouts,
  truncation, abnormal exits and incomplete or inconsistent evidence are
  rejected.
- The internal live deadline is 3,000 s inside the 3,600 s Kaggle limit.
  `TEST_RESERVE_SECONDS=1500` stops pull retries with test time left;
  `live_test_budgets` requires at least 900 s and allocates standalone up to
  600 s (minimum 360), smoke up to 480 s (minimum 240; capped to reserve
  evaluation) and evaluation up to 1,500 s (minimum 300). The evaluation
  deadline is `min(global - 30 s shutdown reserve, now + budget)`, and its
  process group is killed on timeout.
- Offline validation: `uv sync --locked`, `uv lock --check`, **468 passed,
  1 skipped, 84.79% coverage**, Ruff lint and format clean across 66 files,
  isolated temporary sdist/wheel build passed, **50 offline research tests
  passed**, and the scripted evaluator self-test exited 0 (20/20 cases,
  156/156 assertions, 19/19 valid calls). Protected v0.1.1 candidate artifact
  hashes were unchanged before and after validation. Existing Kaggle CLI
  authentication passed `check --live` with **28.69 GPU hours** remaining.
- **Not yet submitted at this checkpoint:** no corrected private experiment
  has run, no GPT-OSS weights have been downloaded locally or remotely, and
  no GPT-OSS inference or comparison result exists. `qwen3:1.7b` remains the
  production default; `gpt-oss:20b` remains research-only.

## Phases 21B and 22B · pre-submission review · 2026-12-27

- Added the [bounded live workflow](README.md#one-private-live-experiment).
  The 331,453-byte staged live script includes only the reviewed diagnostic,
  fixture runner and a verified source archive of `5076d22` (22 files,
  539,815 source bytes). It excludes the uncommitted reasoning work.
  Canonical tar SHA-256:
  `8b0c12ad8ca22048e8594fd0b0e25ffc28eeafa58c5288a13cecbe2eadda0a00`.
- Windows Python 3.12.16: locked sync, 439 project tests passed / one skipped,
  43 offline research tests passed, Ruff lint and format passed, separate
  temporary sdist/wheel build passed. All four candidate hashes matched
  the original handoff. The local endpoint was initially down. A temporary
  owned Ollama 0.40.19 server passed metadata readiness, local-only and
  installed-model checks after HTTP readiness polling. Its port closed.
- **Scripted only:** four fixture cases ran against the committed controller
  and real registry with synthetic replies. The standalone scorer and
  evidence validator were also exercised on synthetic responses. These do
  not establish GPU generation, runtime 0.40.26 or GPT-OSS compatibility.
- After the original shell ended, the first `check --live` stopped at
  authentication. The owner's existing browser OAuth login worked with
  Kaggle CLI 2.2.6. Account and quota checks passed (28.72 GPU hours
  remaining), including the repeat check immediately before submission.
  No custom credential handling was necessary.

### Live submission

One new private T4 script was submitted from `7762ef7`, with a one-hour
execution cap. A separate retrieval of version 1 matched the submitted
script digest, owner/slug, private flag, GPU and internet settings and
empty input lists. Its first status was `QUEUED`. Use the ignored run
record and `resume` for this version; do not submit a replacement.

### Version 1 result · 2026-12-28

- `resume 2c31455f6e08` reached `COMPLETE`, re-verified the remote version,
  privacy, GPU request, network setting and script digest, downloaded only
  `result.json` into the ignored results directory, and analyzed it offline.
- **GPU and Ollama passed.** The result recorded two Tesla T4 devices
  (compute capability 7.5, 14.46 GiB free VRAM each), driver 580.178.04,
  Python 3.13.16, PyTorch 2.11.0+cu130 and CUDA 13.0. Both 64 x 64 GPU
  products matched the independent sum and SHA-256. Live preflight passed all
  eight checks. Ollama 0.40.26 downloaded and verified, started in 9.904 s
  after one refused-connection retry, kept cloud disabled with an empty
  catalog and one loopback listener, reported two CUDA devices, returned 404
  for the missing-model tool request, verified the model was absent, and shut
  down cleanly with its temporary home removed.
- **Provisioning failed before model pull.** The embedded 22-file snapshot
  was verified and extracted (`5076d22`, archive/raw/payload digests matched),
  uv 0.13.10 and CPython 3.12.16 archives matched their pinned sizes and
  SHA-256s, then `stage: find_python` raised `ProbeFailure: uv python find
  failed (2)`. The staged command passes `--managed-python` while the
  environment sets `UV_PYTHON_PREFERENCE=only-managed`; reproducing with the
  same uv 0.13.10 shows those options conflict and exit 2. No model weights
  were requested or downloaded, no inference or ForgeAI smoke ran, and no
  replacement job was submitted. Correct the conflicting uv invocation and
  obtain separate authorization before any new GPU experiment.

## Phase 21 · validation · 2026-12-27

- Windows x64, project Python 3.12, preinstalled Kaggle CLI 2.2.6. The
  authenticated Command Prompt passed the account and free GPU quota checks.
  A separately launched process without that session's credentials stopped
  at preflight. No credential was copied.
- One private version was submitted with `NvidiaTeslaT4`, a 420-second
  execution limit and the model-free Ollama option. An independent
  `kernels pull -m` verified the private flag, account/slug, GPU request,
  network setting and SHA-256 of the exact submitted script. These checks
  establish submission, not execution. Keep IDs and raw results under the
  ignored `results/` directory.
- The private version reached `COMPLETE`. A later authenticated retrieval
  repeated the version-1 metadata, privacy, network and script-digest
  checks, downloaded only `result.json`, and analyzed it offline. The raw
  result, run record and event timestamps remain under ignored `results/`.
- **GPU execution passed.** The Linux x86_64 image reported Python
  3.13.16, PyTorch 2.11.0+cu130 with CUDA 13.0 and driver 580.178.04.
  CUDA was available with two Tesla T4 devices (compute capability 7.5),
  each 14.56 GiB total / 14.46 GiB free VRAM. Both `cuda:0` and `cuda:1`
  computed the 64 x 64 product; each sum (`16770560`) and SHA-256
  `9e1685f0ae930431ce10c239829850f2c66e4179f31e4ac372d7ffabe2b7ecfd`
  matched the independent local calculation. Reported
  RAM was 31.35 GiB total / 30.25 GiB available with a 30.00 GiB cgroup
  limit; free space was 19.50 GiB in `/kaggle/working` and 2,499.50 GiB in
  `/tmp`.
- **Ollama runtime checks are incomplete, not passed.** The pinned
  runtime archive matched its expected SHA-256 and 2,759,385,354 bytes
  extracted, and the server was listening when the initial metadata
  request ran. That request raised `TimeoutError` under the probe's
  2-second HTTP timeout during the `metadata` stage. The owned server
  exited with status 0 and the loopback port closed, but the result lacks
  metadata/version, `cloud.disabled`, empty-catalog, missing-model
  tool-schema request, CUDA-discovery and temporary-home-removal
  evidence. CUDA discovery count was 0 because the server terminated
  before the discovery wait could pass; Ollama CUDA discovery remains
  unverified. No model was pulled or loaded and no inference was
  attempted. `analyze` therefore exited with
  "GPU passed; Ollama checks incomplete."
- **Compatibility limits found.** Kaggle's Python 3.13.16 is outside the
  project's `requires-python >=3.12,<3.13`, and the image lacks the
  `ollama` Python package (`null` in the probe record). The ForgeAI
  application was not installed there. A future approved live test needs
  a compatible isolated interpreter/environment or a separately reviewed
  compatibility change, plus a corrected bounded startup wait and explicit
  approval for model weights. Two T4 GPUs and a passing CUDA probe alone
  do not establish GPT-OSS 20B readiness, tool calling or performance.
- The first monitor encountered an interrupted status request during a
  long queue. Added bounded queued backoff, one delayed read-only retry
  and `resume` for the same version. Never retry a push automatically.
- Sixteen offline checks passed, covering private staging, account and
  quota refusal, deadlines, redaction, interrupted requests, output
  provenance and false CUDA positives. All four candidate sizes and
  SHA-256 hashes matched the original handoff.

## Phase 21 execution boundary

The Windows client in [workflow.py](workflow.py) uses the installed CLI
and a dedicated temporary upload directory. Kaggle receives one synthetic
Python script. The local [experiment settings](experiment.json) and
actual submitted source digest are recorded per job. Notebook internet
is disabled for the basic computation. The optional Ollama probe downloads
the pinned Linux runtime in the notebook. Neither mode mounts the project
or forwards the local inference port.

## Phase 21 compatibility assessment

This is a compatibility assessment of the existing source. The diagnostic
does not install or execute ForgeAI on Kaggle.

1. **Interpreter and packages.** [The package](../../pyproject.toml)
   requires CPython `>=3.12,<3.13`. Its pure Python wheel still needs the
   right interpreter and dependencies. The [candidate Ubuntu CI](https://github.com/vijayaragavan-dev/ForgeAI/actions/runs/51993665828)
   passed the offline suites and packaging checks. That does not certify
   a particular Kaggle image. For a future approved source experiment use
   a pinned public revision, select only reviewed public sources and
   synthetic fixtures, check the interpreter and locked Linux packages,
   then import from an isolated temporary target. Stop if incompatible.
   Do not override `requires-python`, replace the notebook environment,
   upload `dist/` or use the Windows installer.
2. **Offline first.** Run [benchmark.py](../../scripts/benchmark.py) and
   [evaluate.py](../../scripts/evaluate.py) with scripted answers on a
   **CPU** notebook first. The benchmark's seven cases use fixture-specific
   approvals, reviewed ASTs and fixed unittest commands. At Phase 21 the
   independent suite had eleven disposable projects; Phase 22A expands it to
   twenty with fixture-scoped approvals, protocol metrics and `--comparison`
   while still running the real controller and registry and checking held
   assertions. Both harnesses support `--live`; see the
   [current contract](../../docs/DESIGN.md#evaluation-contract) and
   [recorded local evidence](../../docs/BENCHMARKS.md).
3. **Runtime and model.** In a future live run the controller and Ollama
   must share the same Linux session, never a tunnel from Windows.
   [LocalModel](../../src/forgeai/model.py) verifies `cloud.disabled`,
   local tags and `/api/show` capabilities at the fixed loopback URL;
   remote entries are rejected. Tool use needs both `completion` and
   `tools`. Streaming must finish completely. Do not treat JSON in prose
   as a call. The Windows signed automatic-start path does not provision
   Linux. Start and stop only an owned temporary `ollama serve` process.
4. **Tools and workspace.** Keep each synthetic project in a new ordinary
   directory below `/tmp`. Bind a separate sibling state directory to
   [Store](../../src/forgeai/storage.py) with SQLite and a workspace lock.
   Test recovery inside the same job; never export session databases,
   snapshots or prompt history. Use only the existing fixture harness for
   exact approvals in noninteractive research. The ordinary non-TTY CLI
   cannot authorize changes. Preserve [registry checks](../../src/forgeai/tools.py),
   [path containment](../../src/forgeai/workspace.py), link and secret
   exclusions, revalidation, atomic replacements and command timeouts.
   The process has its user's privileges; the agent is not a sandbox.
5. **Retention.** Treat `/tmp` as disposable. `/kaggle/working` is for
   selected outputs, not model storage, project contents or private state.
   Filesystem free space is a snapshot, not a guarantee of retained output
   capacity. For any future model test count runtime extraction, weights,
   cache and context overhead before proceeding. Return only bounded
   aggregate metrics. See the [comparison plan](MODEL_PLAN.md).
