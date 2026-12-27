# Phase 21 · Kaggle research and compatibility

These notes belong to the research checkout. `docs/PROGRESS.md` is a
packaged input to the unpublished v0.1.1 candidate at `08a323a`.
Keep the research code, account-specific results and logs outside the
installer, source distribution and wheel.

## Validation · 2026-12-27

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

## Execution boundary

The Windows client in [workflow.py](workflow.py) uses the installed CLI
and a dedicated temporary upload directory. Kaggle receives one synthetic
Python script. The local [experiment settings](experiment.json) and
actual submitted source digest are recorded per job. Notebook internet
is disabled for the basic computation. The optional Ollama probe downloads
the pinned Linux runtime in the notebook. Neither mode mounts the project
or forwards the local inference port.

## ForgeAI on Kaggle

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
   approvals, reviewed ASTs and fixed unittest commands. The independent
   suite's eleven disposable projects run the real controller and registry,
   record exact proposals and check held assertions. The latter supports
   `--live --model <tag>`; the former uses the configured default for
   `--live`. See the [recorded local evidence](../../docs/BENCHMARKS.md).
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
