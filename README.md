# ForgeAI

**Local intelligence. Your control.**

Ask coding questions in your terminal, explore a project, or review a proposed
change line by line. ForgeAI runs inference on your machine through Ollama.
No API key, subscription, hosted inference or telemetry is required.

**[Download ForgeAI from GitHub Releases](https://github.com/vijayaragavan-dev/ForgeAI/releases)**
· [Windows install guide](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md)
· [Troubleshooting](#troubleshooting)

> **Experimental Preview · v0.1.1 — Seamless Installation and Runtime Update**
>
> This branch contains the **unreleased** Windows x64 installer candidate.
> The [latest published preview, v0.1.0](https://github.com/vijayaragavan-dev/ForgeAI/releases/tag/v0.1.0),
> has a wheel and source archive. Follow the
> [published wheel instructions](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md#from-the-published-github-wheel)
> for that version. Clean-machine validation of v0.1.1 is pending.
>
> Use ForgeAI with supervision. Local models can be wrong. Review each change
> and command before approving it.

![ForgeAI v0.1.1 ready for general chat on Windows](https://raw.githubusercontent.com/vijayaragavan-dev/ForgeAI/main/docs/screenshots/ready.png)

## Get started on Windows x64

The v0.1.1 installer includes a private runtime. You can start ForgeAI without
installing Python, uv or Git. Project commands that use external tools still
need those tools installed separately.

1. **Verify the download.** For a trusted candidate build or once v0.1.1 is
   published, compare the complete SHA-256 of
   `ForgeAI-Setup-v0.1.1-windows-x64.exe` with the trusted build record or
   official release. The installer is **unsigned**. Windows may show a
   SmartScreen warning. Respect local security policy.
2. **Install for your account.** Review the folder, disk space, PATH and
   shortcut options. Click **Install ForgeAI**. Launch from Start or run
   `forgeai` in a new terminal.
3. **Choose where to work.** From your home folder choose **Continue without
   a project** or open or create a project. An ordinary project directory
   can open directly. Switch later with `/workspace`.
4. **Check local inference.** Reuse a ready local Ollama server or choose
   **Start local Ollama**. If needed, review the official installer and
   approve the download and launch separately. Cloud access must be off.
5. **Choose a model.** Reuse an installed tag or approve the requested
   download. The tested [qwen3:1.7b](https://ollama.com/library/qwen3:1.7b)
   variant is about 1.36 GB. After **Ready**, try
   `Explain the difference between a list and a tuple.`

[Verified PowerShell command and first-run recovery](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md#one-command-windows-install)
· [Upgrade or uninstall](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md#upgrade-and-uninstall)
· [Development setup](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/DEVELOPMENT_SETUP.md)

![Windows setup showing a masked launcher conflict, destination and install choices](https://raw.githubusercontent.com/vijayaragavan-dev/ForgeAI/main/docs/screenshots/installer.png)

![First launch from home with general chat and project choices](https://raw.githubusercontent.com/vijayaragavan-dev/ForgeAI/main/docs/screenshots/workspace.png)

## Chat without a project

Run `forgeai --workspace none` for explanations, code examples and technical
help. File tools, commands, Plan and Build are off. The previous exchange can
inform a follow-up. A separate per-user input history may remember what you
type. Use `/clear` to drop active context.

![A real response from local Ollama with file and command tools disabled](https://raw.githubusercontent.com/vijayaragavan-dev/ForgeAI/main/docs/screenshots/chat.png)

*Actual Windows console capture. The answer is unverified: a tuple can still
contain a mutable object.*

Open a project with `forgeai --workspace "D:\Projects\Example app"` or enter
`/workspace` in the prompt. Switching clears active context, plans and
approvals and returns to Ask. Use `/workspace none` to leave the project.

## Using the terminal

Start in **Ask**. Type a question or use a slash command. A mode command
by itself changes mode; adding a task runs it in that mode.

| Mode | Example | What happens |
|---|---|---|
| **Ask** | `/ask What does test_ok.py assert?` | Reads bounded workspace context and answers. |
| **Plan** | `/plan Add input validation to parse.py` | Proposes numbered steps without changing files. |
| **Build** | `/build Fix add in calc.py and run the existing tests` | Drafts a plan, then asks separately about each file change and command. |

The following approval example is from the v0.1.0 preview.

### Review a change

1. In Build, press Enter to **keep the draft for review**, or replace it
   with steps separated by `|`. Confirm the exact plan.
2. Check the relative path, hashes and numbered additions/removals. For a
   long change, type `more` until the last page. For a command, check the
   arguments, working directory, timeout and script hash.
3. At a decision prompt, **Enter rejects**. Only `yes` approves; `1` opens
   another confirmation. Use `no` or `2` to reject, `cancel` or `3` to stop.
   A plan grants no permission to edit or run a process.
4. Review measured results, test counts and any checkpoint IDs. A passing
   test verifies only what it exercises. Use `/undo CHECKPOINT_ID` in Build
   to inspect a reversal. A later edit blocks stale undo.

![Plan approval followed by a separate create-file decision, exact hash, warnings and numbered Python diff](https://raw.githubusercontent.com/vijayaragavan-dev/ForgeAI/main/docs/screenshots/approval.png)

### Keys and commands

| Key | Action |
|---|---|
| Enter | Submit the prompt |
| Ctrl+J or Esc then Enter | Insert a newline |
| Tab | Complete a slash command or cycle matching choices |
| Arrows, Home, End | Edit text; Up/Down recall history at the prompt |
| Ctrl+C | Cancel input or interrupt work; inspect partial results |
| Ctrl+D | Exit on an empty input line |

Use bracketed paste where supported. The composer uses terminal scrollback
and a status line during input. Basic terminals fall back to single-line
input; use `/exit` when EOF or modifier keys are intercepted.

| Commands | Purpose |
|---|---|
| `/ask` · `/plan` · `/build` | Set mode, optionally followed by a task |
| `/workspace [path]` | Choose, create or switch projects; `/workspace none` returns to general chat |
| `/model [name:tag]` | Pick a numbered installed model or select an exact tag |
| `/status` · `/doctor` | Refresh workspace and model status or diagnose local readiness |
| `/diff` · `/undo CHECKPOINT_ID` | Inspect visible unstaged Git changes or review a checkpoint reversal |
| `/sessions` · `/resume ID [task]` | List current-workspace sessions or load a summary into read-only Ask |
| `/clear` · `/forget ID` | Clear active context or confirm deletion of one session and its undo data |
| `/theme dark` · `/theme light` · `/theme plain` | Change the display for this session |
| `/verbose [on\|off]` | Toggle extended tool diagnostics and approval detail |
| `/commands` · `/help` · `/about` | Compact reference, full help or version and license |
| `/exit` · `/quit` | Leave the prompt |

Set `FORGEAI_THEME=dark`, `light` or `plain`. Use `FORGEAI_ASCII=1` for
simple borders, or `NO_COLOR=1`, `FORGEAI_REDUCED_COLOR=1` or
`forgeai --no-color` for plain rendering. State is always labeled in text.

### Scripts and one-shot requests

```sh
forgeai run "Explain how this project handles invalid input"
forgeai run "Plan a small parser refactor" --mode plan
forgeai sessions
forgeai config
```

Bare `forgeai` prints help if input or output is redirected. Build requires
an interactive terminal and returns exit code 4 without one. Read-only
requests can still save local session history.

## Permissions and privacy

- **Local inference.** Only cloud-disabled loopback Ollama is used. Project
  configuration cannot change the endpoint or increase permissions.
- **Untrusted input.** The controller validates complete native calls.
  Repository instructions, assistant prose and resumed summaries cannot
  approve work. The registry checks paths, links, ignore rules, file size
  and expected contents. File replacement is atomic per file.
- **Commands are not sandboxed.** Approved Python, test or Ruff processes can
  read files outside the project or use the network. Review the workspace,
  imports and tests. Timeouts and descendant cleanup are best effort;
  interruption cannot undo effects that already occurred.
- **Local storage is unencrypted.** Workspace-scoped SQLite records can include
  prompts, source, paths and undo bytes. Settled sessions default to 30 days
  of retention. Prompt history is a separate per-user text file shared across
  workspaces and capped at 1,000,000 bytes. Neither `/clear` nor `/forget`
  erases that file or terminal scrollback. Resume never replays actions.
  Screening is heuristic. Keep credentials out of prompts and projects.

See [data locations and deletion](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md#configuration-and-data)
and the [security policy](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/SECURITY.md).

## What we tested

The Windows development host passed the offline suite and scripted
[benchmarks](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/BENCHMARKS.md).
The screenshots above show the actual installer and terminal with temporary
state. General chat used the installed local model. See the
[release checklist](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/RELEASING.md)
for clean-host requirements and the
[CI runs](https://github.com/vijayaragavan-dev/ForgeAI/actions/workflows/ci.yml)
for platform results. Scripted results measure the controller, not model quality.

## Troubleshooting

| Symptom | Next step |
|---|---|
| Ollama unavailable or cloud enabled | Check the server environment, restart that instance, then run `forgeai doctor`. |
| Model missing or Build blocked | Run `forgeai models --details` and select an installed tool-capable tag. |
| Incomplete or invalid answer | Inspect `/diff` and `/sessions`. Retry one specific change at a time. |
| Interrupted command or stale file | Check current files and process state before retrying. Preserve intervening edits. |
| Clipped terminal after resize | Reopen at the desired width, or use plain mode. |
| Windows upgrade: access denied | Exit ForgeAI and close only the identified tool processes. Follow the [upgrade guide](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/INSTALLATION.md#upgrade-and-uninstall). |

## Development

[Contributing](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/CONTRIBUTING.md)
· [Design](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/docs/DESIGN.md)
· [Changelog](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/CHANGELOG.md)

## License

[MIT](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/LICENSE) for
original ForgeAI code. [Dependencies](https://github.com/vijayaragavan-dev/ForgeAI/blob/main/THIRD_PARTY_NOTICES.md),
Ollama and model weights have separate terms. No weights are distributed.
