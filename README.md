# ForgeAI

ForgeAI is a planned open-source, terminal-first coding agent. The goal is to
help developers understand, change and verify code with local models and a
custom Python orchestration engine. Inference will run through Ollama, without
a required API key, subscription or cloud service.

**Status: Phase 0 — development environment setup.** This repository contains
an installable package skeleton, environment checks and smoke tests. There is
no agent or end-user CLI yet.

The baseline is 64-bit Python 3.12, uv, Git, Ollama and Hatchling. The planned
terminal stack uses Typer, Rich and prompt-toolkit, with Pydantic, pathspec
and platformdirs. Tests and formatting use pytest, pytest-cov and Ruff.

See [Development setup](docs/DEVELOPMENT_SETUP.md) and the
[Phase 0 report](docs/PHASE_0_REPORT.md). MIT is proposed for original code
pending name and license review. Model weights are separate and carry their
own licenses.
