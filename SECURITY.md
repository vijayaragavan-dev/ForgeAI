# Security policy

ForgeAI is an experimental local coding agent. It asks before edits and
commands, but approved processes run with your user privileges and are **not**
sandboxed. Report security problems privately and avoid sharing credentials,
local history databases, private source or logs.

## Supported versions

| Version | Status |
|---|---|
| 0.2.0 CyberForge Edition | Published Experimental Preview GitHub prerelease (2026-12-30); unsigned Windows installer; genuine clean Windows acceptance pending; supervised use only; security fixes are best effort with no SLA or bug bounty |
| 0.1.1 Experimental Preview candidate | Superseded unreleased candidate; not published |
| 0.1.0 Experimental Preview | Published GitHub prerelease; security fixes are best effort; no SLA or bug bounty |
| Earlier or pre-release snapshots | Unsupported |

## Reporting a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/vijayaragavan-dev/ForgeAI/security/advisories/new).
Sign in to GitHub and select **Report a vulnerability** under the project's
Security tab. Private reporting is enabled. Do not open a public issue
containing exploit details, tokens or private data.

Include the ForgeAI version, operating system and Python version, affected
command or tool, a minimal reproduction using synthetic data, and the impact
you observed. Do not include real secrets, personal data or third-party
systems you do not own. Best-effort acknowledgement and remediation will be
coordinated before public disclosure.

## In scope

- Installing or downloading without the relevant consent, accepting an
  unverified Ollama installer, starting a workspace binary, or stopping an
  external service. Report unexpected PATH, registration or uninstall effects.
- File or command tools in general chat, or context, approvals, undo or
  private data crossing a workspace boundary.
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

## Installation trust

The v0.2.0 Windows x64 installer is **unsigned** and published as an
Experimental Preview GitHub prerelease. Verify the exact asset, size and
SHA-256 against the [official v0.2.0 release](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.2.0)
and its `SHA256SUMS.txt` before launching. Do not bypass SmartScreen,
execution policy or account permissions. The PowerShell install command
trusts GitHub HTTPS and the official repository; a hash from the same
compromised source would not independently establish publisher identity.
Ollama's separately approved Windows download requires the size and SHA-256
published by the official `ollama/ollama` GitHub release and a valid Windows
Authenticode signature with an expected publisher. The launch decision
includes creating `~/.ollama/server.json` with cloud disabled only if absent.
Exit setup if you do not want that account-wide setting. Model pulls use the local
server's registry connection; inference stays on cloud-disabled loopback.
User settings, recent paths, logs, prompt history, sessions and undo data
are unencrypted and not sandboxed from your account. CyberForge renders
only bounded engine events and final assistant content; hidden model
reasoning and tool output beyond sanitized limits are never displayed or
granted authority by the UI. Treat the per-user application and data
folders as private. The Windows installer and packaged runtime are unsigned.

The design and threat review are in [docs/DESIGN.md](docs/DESIGN.md).
