# ForgeAI

ForgeAI is an **experimental terminal coding agent for small Python projects**.
It reads a selected workspace, proposes a plan, previews edits, runs approved
tests and can try a bounded repair. Inference uses your local Ollama server
on `127.0.0.1:11434`. No API key, account, subscription or telemetry.

**0.1.0 · local build · Windows 11 x64 / Python 3.12**. Publication and
original-code licensing are pending. No model weights included.

## Quick start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/)
and [Ollama](https://ollama.com/download). Start Ollama with
`OLLAMA_NO_CLOUD=1` and a compatible local model. From a trusted checkout:

```sh
uv build
uv tool install --python 3.12 ./dist/forgeai-0.1.0-py3-none-any.whl
forgeai setup
forgeai doctor --json
```

Already developing in this checkout? Use `uv run forgeai` after
`uv sync --locked` instead. See [installation and removal](docs/INSTALLATION.md)
and [development setup](docs/DEVELOPMENT_SETUP.md) for terminal setup,
optional model download, upgrades, configuration and troubleshooting.

Change to a small project directory. Start with a read-only question:

```sh
forgeai run "Explain how the tests exercise calc.py"
forgeai run "Plan a fix for subtraction in add" --mode plan
forgeai
```

In the interactive prompt, try `/build Fix calc.py: replace a - b with a + b`.
Edit or reject the proposed plan, inspect each diff and command, and type
`yes` only for the exact action you want. Plan approval alone grants no
write or command permission. Ctrl+C stops the task. Each successful edit
prints a checkpoint ID. Use `forgeai undo CHECKPOINT_ID` to preview a
reversal; a later change to the file blocks undo.

| Mode | What happens |
|---|---|
| `/ask` | Read-only answer with bounded context and optional read tools |
| `/plan` | Proposed steps only |
| `/build` | Interactive approvals for plan, changes and commands |

Use `/help`, `/status`, `/model`, `/diff`, `/clear` and `/exit`.
`forgeai --no-color` uses plain input. Use `forgeai sessions` and
`forgeai resume SESSION_ID` to review prior work; continuation starts in
Ask without replay. Use `forgeai --help` for the full command list.
