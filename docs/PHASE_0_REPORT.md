# Phase 0 report — completed

**Audit:** 2026-12-24. **Final verification:** 2026-12-25.
Objective: prepare a free, local inference and Python development environment.
All mandatory environment checks passed. Phase 1 requires separate approval.

## Host and tools

- Windows 11 Pro 23H2 x64, build 22631.6199; Windows PowerShell 5.1.22621.6133,
  WinGet 1.30.320. The shell was not elevated.
- Intel Core i7-1265U, 10 physical cores and 10 logical processors reported by
  Windows. Installed RAM 32 GiB, visible 31.83 GiB, initially free 15.91 GiB.
  Intel Iris Xe integrated graphics only; DXGI reports 128 MiB dedicated
  video memory and 15.91 GiB shared capacity. Storage: 1.024 TB NVMe SSD;
  project volume 757.60 GiB, 417.61 GiB initially free.
- The Windows Desktop API resolved to a OneDrive-managed Desktop. The existing
  empty `ForgeAi` directory matched the requested path case-insensitively.
  Long paths were disabled. A dedicated external venv avoids synchronizing
  thousands of files; no global path policy or project location changed.
- Reused uv 0.13.10, uv-managed CPython 3.12.16 x64, Git 2.51.0.windows.2,
  GitHub CLI 2.108.0 (authenticated), stable Ollama 0.40.19 and OpenCode
  2.4.1 via `opencode-v2.cmd`. The `opencode.cmd` launcher points to a
  separate 1.18.33 installation. Default Python 3.13.7 was preserved.
  No system tools were installed or upgraded.

## Environment and repository

One uv environment contains 7 direct runtime and 3 direct development
dependencies, 21 transitive packages and the editable ForgeAI 0.0.1 skeleton.
The lock covers 32 distributions including ForgeAI. Hatchling 1.33.0 is an
isolated build requirement. SQLite 3.54.1 works in memory. No CLI or agent
behavior was implemented.

Initialized Git on `main` without a commit or remote. All 22 private/generated
path probes were ignored; all 12 portable project files were eligible. A first
PowerShell stdin probe passed carriage returns to Git; direct path arguments
confirmed the rules. Machine paths, package versions and model digests are in
the ignored local inventory.

## Ollama and evaluation

The existing server initially allowed cloud features. Set the user-level
`OLLAMA_NO_CLOUD=1`, relaunched the tray app and verified `/api/status`
reported `cloud.disabled=true`, source `env`. After a session restart the
listener was absent; the saved setting and model survived. A single server
was restored on `127.0.0.1:11434`. `/api/version`, `ollama list`, `ollama ps`
and local chat worked. The models unloaded after testing.

| Model | ID | Size (decimal) | Quantization | License and decision |
|---|---|---:|---|---|
| `deepseek-coder:latest` | `3ddd2d3fc8d2` | 776 MB | Q4_0 | Existing, DeepSeek License v1.0; completion only |
| `qwen2.5-coder:3b` | `f72c60cabf62` | 1.93 GB | Q4_K_M | Downloaded first for noncommercial evaluation under the Qwen Research License |
| `qwen3:1.7b` | `8f68893c685c` | 1.36 GB | Q4_K_M | Apache-2.0; added to verify native calls after the 3B limitation |

Verified local blob sizes and hashes. The two new registry manifests matched
the API digests. The local copies include an additional manifest layer.
The [7B candidate](https://ollama.com/library/qwen2.5-coder:7b) was checked
for availability, license (Apache-2.0) and size (4.68 GB), then skipped because
the smaller alternative covered the missing capability.

Four sequential `/api/chat` calls per measured run, one active model,
4,096-token context, temperature 0.1 and at most 80 generated tokens per
request. Thinking was disabled for Qwen3. Times below are Ollama server
durations in milliseconds; generation rate excludes prompt processing.

| Model | Probe | Result | Load | Prompt | Total | Tokens | Tokens/s |
|---|---|---|---:|---:|---:|---:|---:|
| Coder 3B | Instruction | PASS | 4106.60 | 1201.99 | 5398.84 | 2 | 25.84 |
| Coder 3B | Python syntax | PASS | 12.24 | 1059.22 | 2269.45 | 17 | 14.28 |
| Coder 3B | JSON schema | PASS | 11.35 | 575.18 | 1266.19 | 11 | 16.39 |
| Coder 3B | Native tool | FAIL | 12.99 | 4426.08 | 5991.12 | 23 | 14.92 |
| Qwen3 1.7B | Instruction | PASS | 3382.46 | 492.30 | 3943.37 | 2 | 34.15 |
| Qwen3 1.7B | Python syntax | PASS | 20.43 | 775.75 | 1473.50 | 12 | 18.04 |
| Qwen3 1.7B | JSON schema | PASS | 14.59 | 533.28 | 1049.79 | 8 | 16.49 |
| Qwen3 1.7B | Native tool | PASS | 17.47 | 2682.18 | 4307.84 | 26 | 16.32 |

Both ran entirely on CPU, 0 bytes of VRAM. Ollama reported about 2.17 GB
loaded for Coder and 1.89 GB for Qwen3. During the Qwen3 run the server and
runner consumed 33.75 CPU-seconds over 11.71 seconds, about 28.8% of the
10 logical processors. This is a short smoke test, not a throughput benchmark.

Coder advertised tools but emitted a JSON string in `message.content`, including
on focused retries. No text was executed. Qwen3 returned one native
`message.tool_calls` entry; the validated mock computed `2 + 3 = 5`.
Generated Python was compared as syntax only. Neither model accessed the
filesystem or shell. Prefer Qwen3 for future tool evaluation; production
model selection remains open.

## Verification

| Command or check | Final result |
|---|---|
| `uv sync --locked`, `uv sync`, `uv lock --check`, `uv pip check` | PASS — consistent lock and compatible packages |
| `uv run python --version` | PASS — 3.12.16 x64 |
| `uv run python scripts/verify_environment.py` | PASS — required checks and optional GitHub CLI |
| Verifier failure paths | PASS — missing tools returned JSON, exit 1; unreachable API and remote-only tags rejected in isolation |
| `uv run pytest` | PASS — 3 offline smoke tests |
| `uv run ruff check .` | PASS after addressing six import, exception, subprocess and loop-binding findings |
| `uv run ruff format --check .` | PASS |
| `uv build` | PASS — source archive and universal Python wheel; inspected both and imported the wheel |

No mandatory fees, hosted services, external inference dependency or new
infrastructure. Other operating systems and full agent behavior remain
untested. Check the application name and proposed MIT license before release;
the model licenses are separate. No weights are distributed.
