# Private Kaggle GPU diagnostics

This optional research workflow runs from the development terminal. The
installed ForgeAI application has no Kaggle dependency. The only upload
is a reviewed, self-contained diagnostic and its private kernel metadata.
No checkout, model, workspace, session history, credentials or datasets
are attached. Results are files, never a remote inference endpoint.

## Run from the repository root

Use the terminal in which `kaggle` is already authenticated. If OpenCode
was started before that shell acquired its environment, use the authenticated
shell directly or start the next development session there. Do not print,
copy into source or pass tokens on the command line.

```powershell
python -I -B research/kaggle/workflow.py check
python -I -B research/kaggle/workflow.py run
```

`check` validates the payload, owner and remaining GPU time without starting
a notebook. `run` repeats preflight, submits **one new private job**, waits,
downloads and checks its result. Internet is off by default. Use `run --ollama`
**instead** for the model-free runtime test described below. Each new `run`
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
| `gpu_probe.py` | Linux/Python and dependency inventory, RAM, storage, CUDA and per-device computation; optional runtime probe. |
| `workflow.py` | `check`, `submit`, `monitor`, `fetch`, `analyze`, `resume` and combined `run`. |
| `test_workflow.py` | Offline negative controls. |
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
- Default remote time limits: 180 seconds (GPU only), 420 seconds (with
  Ollama). Local status checks back off from 30 to 120 seconds while queued,
  returning to 30 seconds while running. Each wait lasts at most 12 minutes,
  including one delayed retry for an interrupted status request. `--once`
  never retries. CLI deadlines are 45 seconds, 90 for push.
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
server's own log. It terminates only its child, checks port closure and
removes the temporary home. A missing-model response is a negative
control; real native tool calls, VRAM offload and generation require a
separately approved model. No tunnels or browser-facing listeners.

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
uv run --locked --no-sync python -m pytest -q research/kaggle/test_workflow.py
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
