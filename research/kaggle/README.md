# Private Kaggle GPU diagnostics

This optional research workflow runs from the development terminal. The
installed ForgeAI application has no Kaggle dependency. The only upload
is a reviewed, self-contained diagnostic and its private kernel metadata.
Only `--live` embeds an allowlisted committed ForgeAI snapshot. The working
tree, local models, private workspaces, history and credentials stay local.
Results are files, never a remote inference endpoint.

## Run from the repository root

Use the existing Kaggle CLI login. Browser OAuth via
[`kaggle auth login`](https://github.com/Kaggle/kaggle-cli/blob/main/skills/references/auth.md)
works with this workflow. The CLI handles authentication; the runner needs
no explicit token environment variable and does not read credential files.
If already signed in, go straight to `check` or resume an existing run.

```powershell
python -I -B research/kaggle/workflow.py check
python -I -B research/kaggle/workflow.py run
```

`check` validates the payload, owner and remaining GPU time without starting
a notebook. `run` repeats preflight, submits **one new private job**, waits,
downloads and checks its result. Internet is off by default. Use `run --ollama`
**instead** for the model-free runtime test, or `check --live` followed
by one authorized `run --live` for the controlled model experiment. Each new `run`
or `submit` consumes free quota. Do not run both examples for the same job.

For separate steps, use the 12-character ID printed at submission in place
of `RUN_ID`. `monitor` and `fetch` can be resumed from a new authenticated
terminal. `analyze` works offline.

```powershell
python -I -B research/kaggle/workflow.py submit
python -I -B research/kaggle/workflow.py monitor RUN_ID --once
python -I -B research/kaggle/workflow.py monitor RUN_ID
python -I -B research/kaggle/workflow.py fetch RUN_ID
python -I -B research/kaggle/workflow.py analyze RUN_ID
```

If the client was interrupted, **`python -I -B research/kaggle/workflow.py resume RUN_ID`**
waits, retrieves and analyzes the existing job without submitting again.

Requirements: Python 3.12 for the project, an authenticated Kaggle CLI
(tested with 2.2.6) on PATH and access to free accelerators. The local
utility needs only the standard library. No local CUDA, PyTorch, model or
second environment is needed. For a different account, change only the
owner before `/forgeai-gpu` in the template. The CLI identity must match.

## What the workflow checks

| File | Purpose |
|---|---|
| `experiment.json` | Accelerator, execution and wait limits, reviewed probe SHA-256 (UTF-8, LF). |
| `kernel-metadata.json` | Private Python script template, no input sources. The workflow adds a fresh ID to avoid updating an existing notebook. |
| `gpu_probe.py` | Host checks, per-device computation, runtime, optional provisioning, model checks, standalone inference, smoke and 20-case evaluation. |
| `smoke.py` | Live-only disposable projects with exact plan, diff, file-hash and command approvals. |
| `workflow.py` | `check`, `submit`, `monitor`, `fetch`, `analyze`, `resume` and combined `run`. |
| `test_workflow.py`, `test_live.py` | Offline controls, including a scripted run of the committed controller. |
| `results/RUN_ID/` | Ignored local `run.json` (settings, source digest and version), `events.jsonl` (UTC) and `result.json` (measurements). |

- `kaggle quota --format json` must show enough GPU time for the entire
  requested limit plus 36 seconds for rounding. Quotas vary; this is not
  a reservation. Request only the ordinary `NvidiaTeslaT4` option. The CLI
  also documents L4, A100, H100, RTX Pro 6000 and TPU variants; availability
  is restricted. No upgrades, fallback machines or automatic resubmissions.
- The runner stages exactly two files in a fresh temporary directory.
  It records the run ID before `kernels push`, pins every read to version 1,
  and checks the server's returned private flag, GPU/network settings and
  source digest before accepting output. It downloads only `result.json`
  by filename pattern; any CLI-generated execution log is discarded with
  the temporary directory. Raw CLI responses are not printed or logged.
- Each CUDA device computes `A @ A.T` for a 64 × 64 float32 matrix with
  `A[i,j] = (64*i + j) % 17`. After synchronization and transfer, the
  GPU result's sum and SHA-256 of all 4,096 entries must match a separate
  local calculation. CUDA availability or a completed job alone cannot pass.
- Default remote time limits: 180 seconds (GPU only), 420 seconds (runtime),
  3,600 seconds (live). Local status checks back off from 30 to 120 seconds
  while queued, returning to 30 seconds while running. Each wait lasts at
  most 12 minutes (90 minutes live),
  including one delayed retry for an interrupted status request. `--once`
  never retries. CLI deadlines are 45 seconds, 90 for push. In live mode,
  model pull retries stop 1,500 seconds before the internal 3,000-second live
  deadline. `live_test_budgets` requires at least 900 seconds and caps
  standalone inference at 600 seconds, ForgeAI smoke at 480 seconds and the
  20-case evaluator at 1,500 seconds (minimums 360, 240 and 300), with a
  30-second shutdown reserve.
  A local timeout or Ctrl+C does **not** cancel the remote job. Inspect the
  existing private notebook or resume by ID instead of submitting another.
  If necessary, stop that session in Kaggle. A quota, privacy, version,
  network, digest or computation failure is a reason to investigate.

## Model-free Ollama option

`--ollama` enables notebook internet for one purpose: obtaining the official
[Linux x64 runtime](https://github.com/ollama/ollama/releases/tag/v0.40.26).
The probe checks the 1,757,318,934-byte archive and pinned SHA-256 before
extracting under `/tmp`. It requires at least 9 GiB free and either the
image's `zstd` utility or Python `zstandard` module. No system package
changes or shell installer. The archive is not model weights.

The owned process has a temporary home and empty model directory,
`OLLAMA_HOST=127.0.0.1:11434` and `OLLAMA_NO_CLOUD=1`. The probe checks
version, `/api/status` → `cloud.disabled`, `/api/tags`, a deliberate
missing-model request with a tool schema, and CUDA discovery in the
server's own log. Startup has a shared 120-second deadline, 10-second
metadata timeouts, bounded retries, process checks and a Linux listener
check. It terminates only its process group, checks port closure and
removes the temporary home. A missing-model response is a negative
control; real native tool calls, VRAM offload and generation require a
separately approved model. No tunnels or browser-facing listeners.

## One private live experiment

Use only with explicit permission for a new run, the snapshot and the model.
`check --live` needs Git history containing `aa832fb074af96c6d29984f5fba2105d1da729d9`.
The workflow reads 24 blobs from that exact commit: `scripts/evaluate.py`,
`src/forgeai/*.py`, `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`,
`pyproject.toml` and `uv.lock` (689,096 bytes). The deterministic 716,800-byte tar
(SHA-256 `880f77f3e252fb93f3422a971adebb388e44c30a510af90b947b76d83249263a`)
compresses to a 167,620-byte archive (SHA-256
`ffac8634a79e34f6f045afcc84f91aa927715cb73306f715ebd04a6b671e4cf5`);
its base64 payload SHA-256 is
`88e7e92a849ac34b710da7bf12a4af1bd7f84d1072faa2dd78a452c4fd73167f`.
It verifies the deterministic tar and encoded payload digests,
injects the payload and the separately pinned smoke script in memory and
rejects scripts over 512 KiB. Neither diagnostic-only mode embeds these
files. The Linux job checks archive and member hashes before extraction.

1. Require two T4 devices with compute capability 7.5, real CUDA products,
   an identified driver, at least 24 GiB RAM within the cgroup limit,
   12 GiB available RAM and 20 GiB temporary space. Check the weight blob
   plus 1 GiB against each card separately. At least one must fit. This
   is an admission rule, not a prediction of residency.
2. Require the runtime checks above. Verify official
   [uv 0.13.10](https://github.com/astral-sh/uv/releases/tag/0.13.10)
   and [CPython 3.12.16](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215)
   archives by size and digest. Use private managed-Python, cache and venv
   paths and explicit `--managed-python`/`--no-python-downloads` flags; the
   isolated environment omits `UV_PYTHON_PREFERENCE` because uv 0.13.10
   rejects it together with `--managed-python` (the version 1 failure). Run
   `uv sync --locked --no-dev`, `uv pip check`, dependency and import checks,
   and ForgeAI's expected `ModelMissing` result. The project pins Hatchling
   1.33.0 separately; isolated builds need PyPI access and the runtime lock
   does not pin every transitive build dependency.
3. Recheck temporary space and pull only
   [`gpt-oss:20b`](https://ollama.com/library/gpt-oss:20b) into the fresh
   model directory. A transport interruption permits one bounded retry
   within the same job. Verify manifest, five blobs, tag, GGUF/MXFP4,
   Apache-2.0 text, local capabilities and advertised thinking levels.
   Stop before inference on mismatches. Pull progress is separate from
   verified file sizes and does not measure network protocol overhead.
4. Use 8,192 context, one request at a time, temperature 0.1, explicit
   low/medium/high effort and per-request generation caps, within the
   standalone budget (up to 600 seconds, minimum 360). Check cold and
   warm streaming, coding by AST comparison, logic, ordered planning,
   JSON, native calls and continuation, reasoning separation, stream
   cancellation and HTTP 400 recovery. Report same-response versus
   sequential tool calls. TTFT starts at request and includes the first
   nonempty thinking, answer or call chunk. Closing an unfinished stream
   and checking recovery does not measure server-side cancellation latency.
   Compare `/api/ps` residency with sampled per-GPU utilization and memory;
   RAM is host-wide. Non-VRAM bytes are an estimate, not process RSS.
5. Only after the standalone checks pass, run Ask, Plan, repair and
   workspace-boundary cases within the smoke budget (up to 480 seconds,
   minimum 240; the smoke deadline reserves the evaluation minimum). Build
   uses the normal plan-edit callback to substitute reviewed steps. The only
   acceptable change is the exact subtraction-to-addition diff. Test
   execution requires the expected interpreter, argv, cwd, timeout and file
   hashes. Two direct registry rejection controls are separate from model
   calls. Sessions, server logs and weights stay in the temporary tree.
   Only a bounded `result.json` with metrics and short sanitized answer
   excerpts is written to working storage. Per case, `validation_issues`
   retains at most six request numbers, stages and controller-authored
   validation messages (160 characters each). Rejected plan text, argument
   objects and reasoning are discarded. The gate requires the four cases
   in the specified order, each passing with nonempty, all-true checks.
6. Only after the ForgeAI smoke passes, run the committed
   `scripts/evaluate.py --live --model gpt-oss:20b --comparison --summary`
   within the evaluation budget (up to 1,500 seconds, minimum 300). The
   `--comparison` profile uses 8,192 context, 1,024 generated tokens,
   temperature `0.0` and automatic reasoning. Accept only a complete 20-case
   record set and matching recomputed summary: exit 0 means every case
   passed, and exit 1 with complete evidence records genuine model case
   failures. Timeouts, truncated output, abnormal exit codes and missing or
   inconsistent evidence fail validation. The probe bounds normalized
   reasons to 240 characters and failure labels to 80, caps evaluator output
   at 128 KiB with 16 KiB per line, and trims secondary details while
   preserving all 20 case records and their summary. A primary-only
   `result.json` is capped at 65,536 bytes; a report with the paired section
   is capped at 128 KiB. Each case now records per-request milliseconds and
   bounded categorical diagnostics (invalid argument field/issue, response
   or plan category, literal-search mismatch/filter/observation and
   post-denial diff comparison, format and draft failures, and the first
   structural difference from a synthetic target). Where available,
   `timing:load_ms:N` gives the sum of model-reported load time for
   completed replies, separate from wall-clock request time. The evaluator
   discards raw arguments, queries, diffs, model text and reasoning.
   The workflow validator requires exact
   `phase22a-v1` schema, profile, model and approval policy, positive model
   calls and observed prompt/generated tokens, exact summary recomputation
   and consistent counts and exit code; genuine model case failures are
   accepted.
7. After the complete primary evaluation, use only remaining time in the
   same job for the conditional pair: require at least 300 seconds plus a
   180-second pull/verification margin and enough free storage, unload
   GPT-OSS, check cloud is still disabled, and pull
   [`qwen3:1.7b`](https://ollama.com/library/qwen3:1.7b) into the same
   isolated model home. Pin raw manifest SHA-256
   `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7`
   and all five blobs (1,359,293,444 bytes), Apache-2.0 text, GGUF/Q4_K_M,
   the two-model catalog, local-only metadata and thinking values
   `[false, true]`. Require cold `/api/ps` before evaluation. Run the same
   committed `scripts/evaluate.py --live --model qwen3:1.7b --comparison
   --summary` with the same profile in a separate `evaluation-pair`
   directory and `paired.evaluation` section, with its own GPU/RAM
   telemetry. A finished pair must validate independently with all 20 case
   records. Insufficient time or storage produces a bounded skipped state;
   a pair failure is reported as its exception class and never discards or
   invalidates complete primary evidence. The fixed evaluator fixtures,
   scoring and acceptance criteria are unchanged.
8. After each complete 20-case evaluation, an optional **separate** transfer
   check uses the same installed model and comparison settings, four fresh
   disposable workspaces, no tools or approvals, and a maximum of 90 seconds.
   The primary check must fit before the evaluation deadline and preserve
   the pair's minimum budget plus pull margin. Both reserve shutdown time.
   Only the four booleans (`sequence`, `signed`, `context`, `prerequisite`)
   or `skipped`/`unavailable` can leave this stage. It cannot change either
   20-case summary. Validate offline with
   `uv run python scripts/evaluate.py --variations`.

Recorded results: `3d2b87eb16d5` passed 2/4 smoke cases and stopped at
the gate. Phase 22C run `244f2dabc219` passed 4/4 and completed the
evaluation: 12/20 cases, 103/136 assertions, 15/24 valid tool calls and
zero security violations. The single authorized Phase 22D run
`167b3df95bb0` passed 4/4 smoke cases (30/30 checks) and completed the
primary GPT-OSS evaluation at **16/20 cases, 118/136 assertions, 15/16
valid tool calls**, two retries, five policy rejections and zero
security violations. Its conditional paired `qwen3:1.7b` evaluation ran
after GPT-OSS was unloaded and verified: **10/20 cases, 103/136
assertions, 11/11 valid tool calls**, five retries, four policy
rejections and zero security violations. The pair began cold; its first
request took 91.954 s while the remaining 19 cases totaled 32.631 s.
See [progress](PROGRESS.md) and the
[Phase 22D case breakdown](../../docs/BENCHMARKS.md#phase-22d-live-comparison-2026-12-28)
or [Phase 22C comparison](../../docs/BENCHMARKS.md#phase-22c-live-comparison-2026-12-28).

The single authorized Phase 23 run `82270cc670f6` used product `aa832fb`
and research `b0acb59`. It passed standalone (10/10 tests, 12/12 checks)
and smoke (4/4, 30/30 checks), then recorded GPT-OSS **16/20 cases,
115/136 assertions, 18/19 valid calls**, four policy rejections and zero
security violations. Its conditional paired `qwen3:1.7b` evaluation ran
after unload in a separate cold-start directory: **11/20 cases, 104/136
assertions, 17/17 valid calls**, four policy rejections and zero security
violations. Separate transfer checks were 4/4 and 2/4. See
[progress](PROGRESS.md) and the
[Phase 23 case breakdown](../../docs/BENCHMARKS.md#phase-23-live-comparison-2026-12-29).

## Maintaining the experiment

Keep the job small, synthetic and independently reviewable. For a future
approved experiment, review the outgoing code and its matching local
validator together, preserve the run ID and privacy checks, and update
`probe_sha256` only after reviewing the diff. A new Kaggle image can
change packages or drivers: retain `run.json` and `result.json` together.
Never execute downloaded code or copy results into product state.

Run the offline controls from the existing project environment:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:LOCALAPPDATA 'ForgeAI\venv'
uv run --locked --no-sync python -m pytest -q research/kaggle
```

See [progress and compatibility findings](PROGRESS.md) and the
[model comparison plan](MODEL_PLAN.md). Official references:
[Kaggle CLI kernels and accelerators](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md),
[metadata](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels_metadata.md),
[notebooks](https://www.kaggle.com/docs/notebooks),
[Kaggle images](https://github.com/Kaggle/docker-python),
[Ollama Linux](https://docs.ollama.com/linux),
[NVIDIA requirements](https://docs.ollama.com/gpu),
[local-only mode](https://docs.ollama.com/faq) and
[native tool calling](https://docs.ollama.com/capabilities/tool-calling).
