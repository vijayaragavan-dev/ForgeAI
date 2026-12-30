# Contributing to ForgeAI

ForgeAI is an experimental, local-first terminal coding agent. Contributions
should keep it small, inspectable and useful without paid services, API keys,
hosted inference or automatic downloads.

The official repository is
`https://github.com/vijayaragavan-dev/ForgeAI`. ForgeAI's original code is
released under the [MIT License](LICENSE); third-party dependencies retain
their own licenses (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
The `v0.1.0` GitHub prerelease is published. `v0.1.1` (superseded Windows
installer candidate) and `v0.2.0` (CyberForge Edition integration candidate,
with a locally built unsigned Windows installer) are unpublished
Experimental Preview candidates. No v0.2.0 or v0.1.1 PyPI, WinGet or GitHub
release package is published.
Do not submit proprietary or unauthorized code, and keep model weights, private
files and secrets out of commits and artifacts.

## Set up a checkout

Requirements are 64-bit Python 3.12, uv and Git; Ollama is only needed for
optional live checks. Follow [development setup](docs/DEVELOPMENT_SETUP.md) to
reuse existing tools and configure one environment per checkout. On a
OneDrive checkout, set `UV_PROJECT_ENVIRONMENT` to an external per-checkout
location before running uv (the guide has the exact command). Keep caches,
build outputs, model weights, local history and private files out of Git.

```sh
uv sync --locked
uv run forgeai --help
uv run forgeai doctor
```

## Make and verify a change

- Keep changes focused and consistent with the flat Python package and
  existing tests. Avoid new runtime dependencies; if one is unavoidable,
  justify it first and update both `pyproject.toml` and `uv.lock`.
- Treat repository content, model output and tool results as untrusted. Never
  weaken path containment, approval binding, secret exclusions, local-only
  inference checks or mode restrictions without explicit agreement.
- Add offline tests with temporary workspaces and fake adapters for behaviour
  changes. Unit tests must not require network, a live Ollama server or real
  credentials. Use synthetic data only.
- Use fake OS integration for installer tests, temporary private state and
  synthetic projects. Never mutate a contributor's PATH, registration, models
  or history as a test. Keep no-project chat free of project tools.
- Keep commands, timeouts, context and output bounded. Preserve exact
  approvals, stale-file checks and fail-closed denial paths.
- Update relevant docs and [CHANGELOG.md](CHANGELOG.md). Do not include real
  paths, logs, credentials, model weights or generated artifacts in commits.
- Report actual command results, including failures and skipped checks. Do not
  alter a test simply to make a gate pass.

Run the local gates before opening a change:

```sh
uv sync --locked
uv lock --check
uv pip check --python .venv
uv run pytest -q --cov=forgeai --cov-fail-under=80
uv run ruff check .
uv run ruff format --check .
uv run python scripts/benchmark.py
uv run python scripts/evaluate.py
uv build
uv run python scripts/verify_release.py
```

For an external environment substitute its path for `.venv`. Check terminal
changes at 40, 60, 80, 100 and 120 columns, including plain output and
redirected input, for both CyberForge and `--ui classic`. Use a disposable
workspace for interactive checks. Review captures for paths, history and
other private data before staging them, and label synthetic captures as
synthetic. UI work should keep engine authority in the shared controller and
run `tests/test_tui.py` plus the offline research checks
(`python -m pytest -q research/kaggle` or the CI command).
For Windows packaging changes, also run the
[installer build checks](docs/DEVELOPMENT_SETUP.md#5-windows-x64-packaging).
Keep `build/`, `dist/`, local manifests and verification logs out of Git.

Add `--live` to the release verifier only with an idle local Ollama service
and the tested model installed; the live benchmark is also opt-in. See
[benchmarks](docs/BENCHMARKS.md) and [releasing](docs/RELEASING.md) for
interpretation and limits. The release verifier is offline: it installs the
wheel alone (`--no-deps`) into a clean temporary target and supplies
version-verified locked dependencies from the current environment.

## Review and reporting

- Keep commits small and descriptive. Review `git status` and the staged diff;
  preserve unrelated user changes. Do not commit private planning files,
  `.forgeai-local` content, `dist/`, caches or secrets.
- Explain what changed, why, actual verification results and any remaining
  risk in the pull request or change note.
- Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md),
  not in a public issue with exploit details or secrets.
- Hosted CI is configured to run offline checks, scripted benchmark/evaluation,
  separate variation checks, builds and an isolated tool-install smoke test
  (including forced reinstall/upgrade) on Windows, Linux and macOS, plus
  offline research tests and Windows installer verification, with pinned
  actions and read-only permissions. Check
  [Actions](https://github.com/vijayaragavan-dev/ForgeAI/actions) for runs; the
  v0.2.0 integration branch is pushed and PR #1 is open against `main`. Live
  Ollama and console checks are separate; only Windows 11 x64 CPU has live
  evidence.
