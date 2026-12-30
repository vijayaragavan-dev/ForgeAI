# CyberForge screenshots

> **Synthetic-demo fixture set, not integrated v0.2.0 evidence.** The twelve
> PNGs in `docs/ui/screenshots/` were captured on the pre-merge
> `feature/cyberforge-ui` branch (branch version `0.1.1`) with a `SYNTHETIC
> DEMO` badge and a demo controller (no engine, network or model inference).
> For the seventeen genuine integrated v0.2.0 captures in `docs/screenshots/`
> — including frozen-app, live-model and installer captures — see
> [UI integration §9](../UI_INTEGRATION.md#9-genuine-v020-captures).

All twelve PNGs in `docs/ui/screenshots/` were captured from a genuine Windows
Terminal client running the real `CyberForgeApp` and its real renderer on this
Windows machine. They are not mockups, HTML renders or terminal dumps.

## Provenance and synthetic-data statement

- Capture driver: local Windows Terminal automation (`wt.exe` new window with
  a unique title, `PrintWindow` of the `CASCADIA_HOSTING_WINDOW_CLASS` client
  area) launching `docs/ui/demo.py` inside the dedicated project environment.
- Every scene was produced by `docs/ui/demo.py`, which feeds **synthetic public
  events** to the same `CyberUI` adapter used by the shared controller. The
  demo controller performs no engine work, no Ollama inference, no shell
  commands, no network access and no file or history writes.
- The header displays a `SYNTHETIC DEMO` badge in every capture, and the boot
  card says `Starting CyberForge synthetic demo (no engine, no network)…`.
- Synthetic project name: `ember-notes`. Synthetic session id: `demo-026`.
  Synthetic model metadata: `qwen3:1.7b` (current), `qwen3:4b` and
  `granite-code:3b`. Synthetic files (`notes/search.py`, `tests/test_search.py`,
  `review.txt`) exist only as in-memory strings; no such files are created.
  No private paths, usernames, credentials, real history or model weights are
  shown.
- Each capture log recorded the mounted screen class, terminal size, real TTY
  routing (`real_tty = True`, `should_use_cyberforge = True`, explicit classic
  `False`) and that demo mode was not headless. The captured PNG sizes matched
  the logs exactly.
- Only CyberForge-authored strings and the deliberate fixtures use Unicode;
  every screen was also exercised in ASCII mode during the headless layout
  audit (see [TESTING.md](TESTING.md)).

To reproduce a scene without capturing a window:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:LOCALAPPDATA 'ForgeAI\venv'
uv run python docs/ui/demo.py welcome    # any scene name from SCENES
```

On the integrated v0.2.0 tree the same demo still feeds only synthetic events
and labels the session as a synthetic demo; its package version display comes
from metadata (`0.2.0`). The tracked PNGs in this folder remain the untouched
pre-merge `0.1.1` fixture captures.

`SCENES = welcome, conversation, ask, plan, build, diff, approval, models,
palette, sessions, narrow, cyan`.

## The twelve captures

### 1. `welcome.png` — Welcome, full layout (134×36 cells, 1926×1033 px)

![CyberForge welcome screen](screenshots/welcome.png)

Opening state of the synthetic `ember-notes` workspace in ASK mode. Shows the
persistent header with `CYBERFORGE`, `SYNTHETIC DEMO`, workspace, `qwen3:1.7b`,
`LOCAL-ONLY` and `Ollama ready`; the 34-column reference sidebar with the
WORKSPACE, MODEL, RUNTIME, SESSION, TASK and CACHE & POLICY sections (path and
branch, model facts, local endpoint, mode, token budget, task state and no
task yet); the welcome hero with the angular hex/anvil emblem, `CYBERFORGE`,
`FORGEAI v0.1.1`, tagline “Local intelligence. Your control.” and headline
“What will you forge today?”; the five quick starts; the persistent ASK
composer, key-hint rail and `READY` status bar. Version `0.1.1` comes from the
pre-merge branch package metadata; see the genuine v0.2.0 captures linked at
the top for the integrated application.

### 2. `conversation.png` — Multi-turn Ask conversation (136×40 cells, 1954×1145 px)

![Two-turn Ask conversation](screenshots/conversation.png)

Two completed synthetic Ask turns in `ember-notes`. The timeline shows user
messages, the compact tool-activity row for a successful `read_file` on
`notes/search.py`, streamed Markdown answers with inline code and a fenced
Python block, and evidence cards labelled `COMPLETED` with the reported reasons
and elapsed values. The sidebar shows the active session `demo-026`, restored
ask state, and real task/elapsed fields; the composer remains ready.

### 3. `ask.png` — Ask mode read-only answer (112×33 cells, 1618×949 px)

![Ask mode answer](screenshots/ask.png)

Ask mode with the user question “Why does searching for FIRE miss a note titled
Campfire?”, a completed `read_file` activity row for `notes/search.py`, a
streamed explanation with a Python fence, and an evidence card stating
`Answer returned. No tests run.` The mode rail highlights `ASK` and the
`Read-only` legend; a compact 26-column sidebar is visible at this width.

### 4. `plan.png` — Plan mode and proposed plan (127×34 cells, 1828×977 px)

![Plan mode with proposed plan](screenshots/plan.png)

Plan mode after the synthetic request to make notebook search case-insensitive
and ignore blank queries. A `PlanCard` lists the four proposed steps, planned
files (`notes/search.py`, `tests/test_search.py`) and the footer “A plan grants
no permission to edit files or run commands.” The evidence card reads
`Proposed plan only. No changes.` The `PLAN` mode chip is active and the build
approval has not occurred.

### 5. `build.png` — Build activity with an honest failure (134×39 cells, 1926×1117 px)

![Build activity showing a failed test](screenshots/build.png)

Build mode part-way through the synthetic task. The timeline shows the plan,
successful `read_file` and `edit_file` rows (with checkpoint `demo-024`), a
failed `run_tests` row (`FAILED test_whitespace: expected no match`, exit 1),
and the controller notice “Rechecking the blank-query case before proposing a
repair.” followed by a pending `read_file`. Nothing is marked complete: the
status rail stays in the executing state and the task is still running when
captured, which is the honest state of this fixture. The sidebar shows the
active session and task state.

### 6. `diff.png` — Read-only Git diff viewer (134×36 cells, 1926×1033 px)

![Read-only diff viewer](screenshots/diff.png)

`DiffViewer` over a synthetic two-file unified patch (`notes/search.py` and
`tests/test_search.py`). Header shows the synthetic workspace path, git status
`ok`, `Summary 2 files · +7 -1`, and file chips for the two paths. The body
renders the unified diff with line
numbers and syntax highlighting; the footer shows `unified view` and the key
hints `[ ] files · r raw patch · s split (160+ cols) · PgUp/PgDn scroll · Esc
close`. No truncation or mutation occurs.

### 7. `approval.png` — Explicit approval dialog (136×40 cells, 1954×1145 px)

![Approval dialog for a file change](screenshots/approval.png)

`ApprovalDialog` for the synthetic `edit_file` proposal on `notes/search.py`
in `ember-notes` (action kind `file`, title “Edit notes/search.py”). Reject is
focused by default. The scrollable body shows the exact action, path, before
and after SHA-256 values, diff summary, the full syntax-highlighted diff,
warnings and the exact raw request text. The status line says `Esc rejects.
From Reject, Shift+Tab to type yes, then Enter. Any other input rejects.`, the
consent input is empty and `Approve once` is disabled until the exact text
`yes` is typed. A plan grant is never reused here.

### 8. `models.png` — Searchable local model selector (134×36 cells, 1926×1033 px)

![Local model selector](screenshots/models.png)

`ModelSelector` listing three synthetic installed models: `qwen3:1.7b`
(current, 1.36 GB, Q4_K_M, tools/thinking), `qwen3:4b` and
`granite-code:3b`. The header states `session only · never auto-downloaded`;
the footer gives search/navigation keys. The details pane shows only supplied
metadata (`installed locally in Ollama`, size, quantization, capabilities,
tool compatibility, runtime, research-only flag). GPT-OSS is marked
research-only and cannot be selected.

### 9. `palette.png` — Command palette (134×36 cells, 1926×1033 px)

![Command palette](screenshots/palette.png)

`CommandPalette` opened from the real slash-command registry. It shows the
search field, registered commands with their arguments and descriptions,
a usage detail pane marking whether a command runs immediately or inserts
text into the composer (for example `/plan` vs `/theme`), and the footer
`Type to filter · Up/Down navigate · Enter choose · Esc close`. The palette
contains no invented commands.

### 10. `sessions.png` — Local session browser (134×36 cells, 1926×1033 px)

![Session browser](screenshots/sessions.png)

`SessionBrowser` over five synthetic rows for `ember-notes`
(`demo-026`…`demo-022`), with filter field, session list and read-only detail
pane. The selected row shows mode, model, status, updated time and the
statement “Resume loads a preview in Ask. Past edits and commands are never
replayed.” Buttons queue real controller commands: Resume (read-only in Ask),
Forget (which must still pass the exact-`yes` approval), New task, Clear
prior, Workspace and Close `[Esc]`.

### 11. `narrow.png` — Narrow layout below 60 columns (48×32 cells, 722×921 px)

![Narrow single-column Ask conversation](screenshots/narrow.png)

The synthetic Ask conversation at 48×32. The sidebar is hidden (F2 opens the
`SidebarOverlay`), the header collapses to the compact `FORGEAI` /
`SYNTHETIC DEMO` / `LOCAL-ONLY` row, and the conversation runs in a single
full-width column: the tail of the user question, the `Completed` `read_file`
row for `notes/search.py` with its expandable details, the streamed answer
with fenced Python, and the `COMPLETED` result card (`Answer returned. No
tests run.`, changes and metrics). The ASK/PLAN/BUILD mode row, composer with
its wrapped placeholder, and the status rail with `F1 Help` and `Ctrl+Q Exit`
remain usable inside the 32-row viewport.

### 12. `cyan.png` — Midnight Cyan theme (134×36 cells, 1926×1033 px)

![Welcome in the Midnight Cyan theme](screenshots/cyan.png)

The same synthetic welcome scene after `ui.set_theme("cyan")`, showing the
Midnight Cyan palette applied through the live tokens: cyan brand and focus
accents, cyan-tinted surfaces and borders, with body and semantic colors
unchanged in role. This demonstrates a session-only theme switch; no config
file is written.

## What the captures do not show

- Live Ollama inference, real model downloads, real engine planning or real
  shell execution — none of these occur in demo mode.
- Every theme, every overlay and every width: see [THEMES.md](THEMES.md),
  [KEYBOARD.md](KEYBOARD.md) and [TESTING.md](TESTING.md) for the broader
  headless audit coverage.
- Split-view diffs (only enabled at ≥160 columns) and the plan-draft editor
  are verified by tests and the layout audit rather than a PNG here.
- Cross-platform terminals: captures are from Windows Terminal only.
