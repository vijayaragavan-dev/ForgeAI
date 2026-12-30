# ForgeAI development setup

This guide builds the experimental terminal agent and verifies local inference.
For end-user installation and startup see [installation](INSTALLATION.md).
The Windows v0.2.0 CyberForge Edition candidate bundles a private runtime
(including Textual and its stylesheet). These development requirements apply
to working from source.
The required tools and local evaluation need **no paid software, API key,
subscription or hosted inference**. Initial package and model downloads need
internet access and disk space.

## 1. Tools

Use a 64-bit terminal, Git, stable uv, 64-bit CPython 3.12 and a stable Ollama
release with local-only mode. Windows 11 x64 has local live verification. The
hosted CI workflow is configured for offline checks, builds and isolated tool
installation on Windows, Ubuntu and macOS (see
[Actions](https://github.com/vijayaragavan-dev/ForgeAI/actions) for runs), but
it has not yet run on the integrated v0.2.0 candidate revision; Linux/macOS
live Ollama setup has not been verified.
The Python layout is portable. OpenCode is the development interface. GitHub
CLI is optional.

Reuse compatible installations. Check `git --version`, `uv --version`,
`uv python list --only-installed`, `ollama --version` and your OpenCode
launcher's `--version`. For missing tools use the official instructions for
[Git](https://git-scm.com/downloads), [uv](https://docs.astral.sh/uv/getting-started/installation/),
[Ollama](https://ollama.com/download) and [OpenCode](https://opencode.ai/docs/).
On Windows, check `winget show -e --id <ID> --source winget` before installing
the corresponding missing tool with `winget install -e --id <ID> --source winget`.
IDs: `Git.Git`, `astral-sh.uv`, `Ollama.Ollama`, optional `GitHub.cli`.
Open a new terminal after a PATH change. Do not change global Python or Git
settings for this project.

## 2. One environment per checkout

From the repository root, run `uv python find 3.12 --no-python-downloads`.
Only if missing, use `uv python install 3.12 --no-bin`. The baseline is
`3.12.x`; the recorded run used `3.12.16`. `.python-version` selects the
minor release and `uv.lock` pins the dependency graph.

uv normally uses `.venv/`. In a OneDrive checkout, **before the first uv sync
and in each new project shell**, use a dedicated external environment instead:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:LOCALAPPDATA 'ForgeAI\venv'
```

Use a distinct location for each checkout. Never point uv at a shared or system
environment: synchronization can remove unrelated packages. Keep this setting
session-scoped. On Unix, the equivalent for a synced checkout is
`export UV_PROJECT_ENVIRONMENT="$HOME/.local/share/forgeai/venv"`.

```sh
uv sync --locked
uv run python --version
uv cache dir
```

No activation or global pip install is needed. Use `uv add` or `uv add --dev`
only for approved dependency changes. Review `pyproject.toml` and `uv.lock`
together. Hatchling runs in isolated builds. Keep caches, build output and
model weights out of version control.

## 3. Local inference

Check for an existing server first. In PowerShell:

```powershell
$env:OLLAMA_HOST = 'http://127.0.0.1:11434'
Invoke-RestMethod "$env:OLLAMA_HOST/api/version"
(Invoke-RestMethod "$env:OLLAMA_HOST/api/status").cloud
```

If cloud is enabled, quit the idle Ollama tray app. For a dedicated terminal
set `$env:OLLAMA_NO_CLOUD = '1'` before `ollama serve` (only if the server is
stopped). For the Windows tray application, set the **user** environment
variable `OLLAMA_NO_CLOUD=1`, then relaunch it in a fresh session. This affects
all Ollama clients of that account. See the [official FAQ](https://docs.ollama.com/faq).
On Unix, use `OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 ollama serve`
or configure the existing service. Confirm `cloud.disabled` is true. Use only
the loopback endpoint pinned in `pyproject.toml`; never expose the listener.

Run `ollama list` and `ollama ps`. Reuse a suitable installed local model.
The initial model that passed the native tool-call smoke check was
[`qwen3:1.7b`](https://ollama.com/library/qwen3:1.7b) (about 1.36 GB,
Apache-2.0 for the tested variant). Check space and its terms first; only
run the pull command if you choose to download it:

```sh
ollama pull qwen3:1.7b
ollama show qwen3:1.7b
ollama show --license qwen3:1.7b
```

Ollama manages weights separately (normally `%USERPROFILE%\.ollama\models`
on Windows; check `OLLAMA_MODELS` and the server log for overrides). Compare
the model IDs in the report because tags can change. The original
[`qwen2.5-coder:3b`](https://ollama.com/library/qwen2.5-coder:3b) evaluation
requires the **Qwen Research License**, limited to noncommercial research or
evaluation. It is not required for general development. Do not bundle models
or assume that their licenses match ForgeAI's MIT license or each other.

## 4. Verification

```sh
uv lock --check
uv pip check --python .venv
uv run --locked pytest -q --cov=forgeai --cov-fail-under=80
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python scripts/benchmark.py
uv run --locked python scripts/evaluate.py
uv run --locked python scripts/evaluate.py --variations
uv run --locked python -m pytest -q research/kaggle
uv run python scripts/verify_environment.py
uv run python scripts/verify_environment.py --json
uv build
uv run --locked python scripts/verify_release.py --live
```

The combined offline suite includes `tests/test_tui.py`,
`tests/test_cli.py`, `tests/test_ui.py` and the security regressions. The
evaluation harness uses fresh disposable repositories and the real controller,
registry, storage and local model adapter; scripted mode runs offline, while
`--live` requires a ready local Ollama service. Variations are separate
tool-free transfer checks and never count toward the fixed 20-case suite.
Optional live benchmarking is described in [benchmarks](BENCHMARKS.md).

To exercise the interfaces from a disposable project folder, run
`uv run --locked forgeai` (CyberForge on a compatible real TTY) and
`uv run --locked forgeai --ui classic` (classic fallback). Test widths 40, 60,
80, 100 and 120 columns, Unicode and ASCII (`FORGEAI_ASCII=1`), reduced color
(`FORGEAI_REDUCED_COLOR=1`), `NO_COLOR`, plain output and non-TTY input. See
[UI testing](ui/TESTING.md) for the headless suite and layout audit.

For an external environment, substitute its directory for `.venv` in the
pip check. On PowerShell use `uv pip check --python $env:UV_PROJECT_ENVIRONMENT`.
The environment verifier checks tools, imports, a temporary file
write, SQLite in memory, and local API metadata. A required failure exits 1.
Missing optional GitHub CLI is a skip. The verifier never installs or pulls
anything. To avoid uv synchronizing first, run the environment's Python
directly or use `uv run --no-sync python scripts/verify_environment.py`.
Unit tests are offline. `uv build` produces a source archive and wheel in `dist/`.
The release verifier uses a temporary installation target outside the checkout
and the existing interpreter, without creating a second development environment.
It installs the wheel offline with `--no-deps` and supplies version-matched
locked dependencies from the current environment (including the applicable
development group and platform markers); it does
not validate online package-index resolution by default. `--tool-install`
also exercises installation from the wheel with temporary tool, bin and
cache directories, forced reinstall and uninstall. Its `--live` flag requires
a ready Ollama service. See
[benchmarks](BENCHMARKS.md) for synthetic coding tasks and
[releasing](RELEASING.md) for the local checklist.

For an **opt-in** live smoke test, wait until `ollama ps` is empty and run:

```sh
uv run python scripts/smoke_ollama.py qwen3:1.7b
```

Use an exact installed tag. Only fixed synthetic prompts are sent. The script
compares Python syntax without executing it, verifies JSON and, when advertised,
validates a native call to an in-memory addition mock. Text resembling a call
does not count. A failed probe exits nonzero. No repository or shell access
is granted to the model.

## 5. Windows x64 packaging

Use the same 64-bit Python 3.12 environment with Tk available. PyInstaller is
a locked development dependency for freezing the app, setup and uninstaller.
It is not a wheel runtime dependency. In a OneDrive checkout set the external
environment variable above in **every** PowerShell session.

```powershell
uv sync --locked
uv lock --check
uv run --locked pytest -q --cov=forgeai --cov-fail-under=80
uv build
uv run --locked python scripts/build_windows_installer.py
uv run --locked python scripts/verify_release.py --windows-installer
```

The builder freezes a console app folder, a windowed single-file uninstaller,
then a windowed setup executable carrying the validated payload ZIP. It
includes the private Python runtime (`python312.dll`), local notices,
application libraries, the CyberForge stylesheet and Textual's data/metadata,
without a developer toolchain or weights. The build checks PE architecture
and version output. `dist/` contains the wheel, sdist, unsigned installer and
`SHA256SUMS.txt`; `build/installer/artifact-manifest.json` records sizes,
digests and runtime versions. Keep these generated files untracked. The
verifier compares archives with **tracked** files, including the reviewed PNGs
and native notices, and checks the ZIP inside the installer against the manifest;
stage intended additions before running it. Rebuild all outputs together
after changing bundled or packaged files. Binaries need not be
byte-reproducible. On the integrated candidate, the single-file installer was
41,397,978 bytes with 128 payload files; startup measurements are in
[benchmarks](BENCHMARKS.md).

The Windows CI job exercises the packaging path alongside the three-OS
offline matrix. A build, fake backend, isolated wheel target or developer
desktop is not a clean Windows host. Follow the [release gate](RELEASING.md)
for that separate check. Never remove existing tools or models to simulate it.

Maintainers can dispatch the CI workflow on `main` with `windows_acceptance`
set to `package` for a real per-user install, repair, fresh PowerShell
resolution, registered removal and v0.1.0 wheel coexistence on a disposable
Windows runner. The script reads the expected version from the build manifest
and verifies the installed CyberForge stylesheet; it is not a substitute for
the clean interactive desktop check. `runtime` additionally installs the verified official Ollama
package. `model` also interrupts and resumes a fresh `qwen3:1.7b` pull and
checks restart and local chat. Obtain permission for those downloads first.
The default `skip` keeps ordinary checks offline with respect to Ollama.
The runner has development tools; restricting PATH and scripting decisions
does not certify an interactive first launch on a clean user's desktop.

## Troubleshooting

- Wrong Python or missing package: check the project environment variable and
  `.python-version`, then run `uv sync --locked`. Avoid creating another venv.
- API unavailable: inspect the Ollama app and port before starting a server.
  Check `%LOCALAPPDATA%\Ollama\server.log` privately. A missing `/api/status`
  may indicate an older server that cannot attest to local-only mode.
- Slow CPU or memory pressure: use one small model at a time. Let an idle model
  expire or stop only your own model with `ollama stop <name:tag>`.
- Keep `.forgeai-local/`, `.env` files, credentials and logs private. Git ignore
  rules do not control filesystem synchronization. Never add secrets to reports
  or send code to an outside service without permission.
