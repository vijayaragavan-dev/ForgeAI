# Security policy

ForgeAI is an experimental local coding agent. It asks before edits and
commands, but approved processes run with your user privileges and are **not**
sandboxed. Report security problems privately and avoid sharing credentials,
local history databases, private source or logs.

## Supported versions

| Version | Status |
|---|---|
| 0.1.0 Experimental Preview | Security fixes are best effort; no SLA or bug bounty |
| Earlier or pre-release snapshots | Unsupported |

## Reporting a vulnerability

The experimental preview `v0.1.0` is published as a GitHub prerelease at
`https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0`. No PyPI
package is published. GitHub private vulnerability reporting was disabled at
the preview check. Until a private reporting channel is verified and documented
here, use the private channel already established with the project owner. Do
not open a public issue containing exploit details, tokens or private data.
After a private channel is enabled, update this policy before relying on it.

Include the ForgeAI version, operating system and Python version, affected
command or tool, a minimal reproduction using synthetic data, and the impact
you observed. Do not include real secrets, personal data or third-party
systems you do not own. Best-effort acknowledgement and remediation will be
coordinated before public disclosure.

## In scope

- Prompt, tool or repository content causing reads, writes or commands beyond
  the selected mode, workspace boundary or approved exact action.
- Ask/Plan gaining a side effect, non-TTY sessions executing Build actions, or
  project configuration weakening permissions, limits or retention.
- Reuse or spoofing of approvals, stale hash checks, undo restoring over user
  changes, or session resume replaying previous actions.
- Consent recalled from history, unseen edits being approved, disclosure of
  private prompt history or terminal controls affecting an approval decision.
- ForgeAI accidentally sending prompts or repository content to a hosted
  inference service, ignoring the local-only Ollama boundary, or leaking
  secrets into generated artifacts or release archives.
- Bypassing command validation, script approval, output limits, timeouts or
  cancellation controls in the controller itself.

## Out of scope

- Anything an approved command or test does with user privileges, including
  network access, file changes and side effects beyond file checkpoints.
- A compromised local account, hostile loopback Ollama service, malicious
  Ollama/Python/Git installation or model weights.
- Secrets the user places directly in prompts, committed workspace files or
  history despite documented warnings; heuristic secret screening cannot find
  every format.
- External processes racing file operations, resource exhaustion by the
  local model/service, or model quality/correctness (see
  [benchmarks](docs/BENCHMARKS.md)).
- Vulnerabilities in third-party dependencies or model licenses; report those
  upstream and check [third-party notices](THIRD_PARTY_NOTICES.md).

The design and threat review are in [docs/DESIGN.md](docs/DESIGN.md).
