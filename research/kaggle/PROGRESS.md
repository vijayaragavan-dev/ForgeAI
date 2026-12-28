# Kaggle research and compatibility

These notes belong to the research checkout. `docs/PROGRESS.md` is a
packaged input to the unpublished v0.1.1 candidate at `08a323a`.
Keep the research code, account-specific results and logs outside the
installer, source distribution and wheel.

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
