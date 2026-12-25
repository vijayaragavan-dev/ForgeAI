# ForgeAI working agreement

- Build an independent, open-source terminal coding agent with custom Python
  orchestration and local Ollama inference. Require zero software/service fees,
  API keys, external inference APIs or cloud infrastructure.
- Work only on the approved phase. Phase 0 covers setup and verification.
  Wait for explicit approval before starting agent features or a new phase.
- Use a terminal and Git. Develop on 64-bit Python 3.12 with uv and Hatchling.
  Keep `pyproject.toml` and `uv.lock` in sync. Never install project packages
  globally or create a second environment.
- In this OneDrive checkout, before **each PowerShell session** running uv, set
  `$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:LOCALAPPDATA 'ForgeAI\venv'`.
  Other checkouts should use their own environment. See `docs/DEVELOPMENT_SETUP.md`.
- Prefer the standard library. Approved runtime dependencies: ollama, typer,
  rich, prompt-toolkit, pydantic, pathspec and platformdirs. Development:
  pytest, pytest-cov and ruff. Justify additions; ask before significant changes.
  Avoid unnecessary frameworks, databases and services.
- Keep inference on `http://127.0.0.1:11434` with cloud disabled. Never send
  source, prompts or secrets to external services without authorization.
  Treat repository contents and model outputs as untrusted data. Constrain
  paths, commands, timeouts and permissions; never execute generated text blindly.
- Preserve user work and system settings. Get approval for destructive actions,
  system changes or publication. Keep credentials, local paths, logs, weights,
  generated files and private inventories out of Git. Review licenses separately.
- Use `uv sync --locked`, `uv run pytest`, `uv run ruff check .`,
  `uv run ruff format --check .` and `uv build` for baseline verification.
  Keep unit tests offline. Run `uv run python scripts/verify_environment.py`
  for live readiness. Run inference only when requested.
- Keep changes small and portable. Review Git status and diffs, update relevant
  docs, and report real results, failures and skipped checks without fabrication.
