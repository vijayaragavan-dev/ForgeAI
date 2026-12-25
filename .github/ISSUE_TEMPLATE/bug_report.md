---
name: Bug report
about: Report a reproducible problem without secrets or private paths
labels: bug
---

<!-- Do not include credentials, real repository contents, local history,
private paths, or vulnerability details. Report security issues through the
policy in SECURITY.md. -->

## Summary

What happened, and what did you expect?

## Environment

- ForgeAI version (`forgeai --version`):
- OS and architecture:
- Python version (`python --version`):
- Ollama version, local model tag, and whether cloud mode is disabled:
- Message/output mode (`--no-color` or interactive):

## Reproduction

1. Minimal synthetic task/workspace or command:
2. Observed output or exit code:

## Checks

- Relevant `forgeai doctor --json` fields (redact anything private):
- Did `forgeai sessions` show a recorded outcome/checkpoint?
- Does it reproduce with a fake/scripted model or only a live local model?
