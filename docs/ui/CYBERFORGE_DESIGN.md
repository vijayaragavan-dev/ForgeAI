# CyberForge — terminal UI redesign

Status: design baseline authored for `feature/cyberforge-ui`; implemented and
integrated into the v0.2.0 CyberForge Edition release (merge `c3c6edf`),
published as an Experimental Preview GitHub prerelease on 2026-12-30.
Product: **ForgeAI** · Design system: **CyberForge** · Default theme: **CyberForge Copper**.
Tagline: **Local intelligence. Your control.**
Welcome headline: **What will you forge today?**

The ASCII wireframes and mockups in this document are design illustrations
from the pre-merge branch (some show version `0.1.1`); they are not test
captures. Verified rendered captures are linked in
[SCREENSHOTS.md](SCREENSHOTS.md), with genuine integrated v0.2.0 captures in
`docs/screenshots/` and [UI_INTEGRATION.md §9](../UI_INTEGRATION.md#9-genuine-v020-captures).

CyberForge is a terminal-native redesign of ForgeAI's interactive interface. It
does not add authority to the UI: the engine, planner, tool registry, approval
callbacks, storage schema and model behaviour stay unchanged. The UI observes
public engine events, presents them honestly, and collects explicit user input.

## 1. Audit of the existing terminal UI

`src/forgeai/ui.py` (`TerminalUI` + `PromptInput`) and `src/forgeai/cli.py`
(`interactive`) form the Phase 22 baseline:

| Area | Baseline behaviour | Consequence |
| --- | --- | --- |
| Layout | Linear Rich/prompt-toolkit scrollback console | No persistent header, workspace sidebar, task panel or status bar |
| Brand | Cyan block-letter banner, tagline constant | No original emblem; cyan wordmark is generic and not theme-driven |
| Modes | Mode is typed as `/ask`, `/plan`, `/build`; prompt prefix changes | Active mode is easy to miss while scrolling; no clickable/cycle control |
| Composer | Per-turn prompt; `PromptInput` with history/completion | Not persistent; no visible mode/context dock; toolbar is a single text line |
| Streaming | Rich `Live` markdown, throttled at 80 ms | Good baseline, but no scroll-follow control or message-level structure |
| Plans | Numbered steps printed; `edit_plan` asks for a `|`-separated replacement | Dense text; affected files are inferred, approval is a long prompt |
| Approvals | Exact-`yes` prompt; diff paged at 120 lines, 240-line view limit | Safe, but hard to inspect; requires typing `more`; closing is via typed `3`/cancel |
| Diff | `/diff` prints at most 240 parsed lines, then truncates | Full patch requires an external `git diff`; no file navigator or split on wide screens |
| Models | Numeric/name text prompt after a table | No search, no detail pane, no keyboard navigation |
| Sessions | Printed list and `session_summary` text | No browser, detail view, or direct resume/forget controls |
| Command discovery | `/help` and `/commands` text blocks | No palette, no filtering; `/` is only inline completion |
| Themes | `dark`, `light`, `plain` palettes; `NO_COLOR`/reduced color fallback | No copper brand, no high-contrast theme, no theme preview |
| Narrow terminals | Width checks choose shorter panels or plain lines | Panels simply collapse; no redesign for small screens |
| Setup/recovery | Numbered text menus (`onboarding`, `choose`, `confirm`, `ask_path`) | Readable but unbranded; recovery instructions look like ordinary output |

### What must be preserved

- The UI holds **no authority**. Every plan, file write, command and deletion
  still goes through the existing single approval callback and exact-`yes`
  semantics.
- Rejection is the default: closing, cancelling or pressing Escape on an
  approval never approves.
- No hidden reasoning is rendered. Only bounded engine events, sanitised tool
  output and final answers are displayed.
- Existing `TerminalUI` remains as the classic/plain/NO_COLOR/non-TTY fallback.
- Existing slash commands and their controller logic stay the single source of
  truth.

## 2. Design direction

**"Forge at night."** A dark graphite workbench with copper as the heat of the
forge: copper marks brand, focus, selection and the next important action, never
body text. Semantic green/red/amber/blue mark outcomes. The composition is calm
and operational: a compact branded header, a single readable conversation
column, a dense reference sidebar, a persistent composer and a thin status rail.

Visual principles:

1. **Operational calm** — copper accents are sparse; hierarchy comes from
   spacing, weight, case, rules and consistent placement.
2. **Honest state** — the sidebar shows only values the engine actually reports.
   Live context-token usage, invented percentages, fake verification and
   fabricated plan metadata are not shown.
3. **Keyboard first, mouse optional** — every primary action has a key; buttons
   and lists also work with a mouse where the terminal supports it.
4. **Safe by construction** — approvals are explicit dialogs with a typed
   `yes`; closing is always rejection; failures stay visible.
5. **Color-independent meaning** — every status carries a text label (`[OK]`,
   `[Failed]`, `ASK`, `PLAN`, `BUILD`) and a symbol (`+`/`-`), not color alone.
6. **Terminal-native craft** — no images, no Nerd Font glyphs, no emoji
   requirement. Emblem and separators have ASCII fallbacks. Unicode blocks are
   used only when the terminal encoding supports them.

## 3. Design tokens

Tokens are centralised in `src/forgeai/tui/themes/tokens.py` and mapped to
Textual theme variables. Default theme **CyberForge Copper**:

| Token | Value | Use |
| --- | --- | --- |
| `bg` | `#0B0E14` | Application background |
| `surface` | `#141923` | Cards, composer, sidebar base |
| `elevated` | `#1B202A` | Dialogs, selected rows, elevated panels |
| `copper` | `#E8A76A` | Brand, focus, primary controls, selected mode |
| `highlight` | `#FFD4A3` | Focused border/glow, key emphasis, user accent text |
| `muted_copper` | `#9D7049` | Quiet copper rules, inactive brand detail |
| `text` | `#E4E8EE` | Primary body text |
| `secondary` | `#A6AFBD` | Supporting labels |
| `muted` | `#929BA9` | Metadata, hints, disabled-adjacent text |
| `border` | `#29313D` | Dividers, panel borders, inactive outlines |
| `success` | `#62D6A4` | Completed / passing / ready |
| `error` | `#E77878` | Failed / rejected / blocking errors |
| `warning` | `#E9C46A` | Waiting, caution, plan, cancellation |
| `info` | `#79B8FF` | Neutral information, links, build context |

Optional themes: **Midnight Cyan** (`cyan`), **Obsidian Violet** (`violet`),
**Monochrome** (`mono`), **High Contrast** (`contrast`), **Light** (`light`).
Legacy `/theme dark|light|plain` is accepted (`dark` → Copper, `light` → Light,
`plain` → Monochrome). Full palettes and contrast notes live in
[THEMES.md](THEMES.md).

Spacing and shape (terminal cells): base unit 1 cell; component gaps 1–2 cells
inside cards, 2–3 between cards; section padding 1 horizontal cell; border style
single solid for surfaces, heavy/copper for focused panels and approval
dialogs; no box drawing inside body prose.

## 4. Branding and emblem

The original emblem is a 21×7 terminal-native mark: an angular hexagonal
silhouette enclosing an anvil face with a central strike/spark pillar. It is
built only from Unicode block-drawing glyphs and has an ASCII fallback.

```text
      ▄▄▄▄▄▄▄▄▄          .---------.
    ▄█▀▀▀▀▀▀▀▀▀█▄      ./           \.
   ██  ▄▄▄▄▄▄▄  ██    ||  #######  ||
   ██ ▀▀▀███▀▀▀ ██    || ========= ||
   ██    ███    ██    ||    ###    ||
    ▀█▄ ▐███▌ ▄█▀      \#  [###]  #/
      ▀▀▀▀▀▀▀▀▀          `---------`
   Unicode (FORGEAI_ASCII unset)   ASCII fallback
```

- Welcome: large emblem left of the `FORGEAI` wordmark and `CYBERFORGE`
  overline, tagline, version and runtime chips.
- Header (≥90 cols): 3-row compact emblem + `FORGEAI // CYBERFORGE` wordmark;
  right side shows `LOCAL ONLY`, runtime state and active model.
- Compact/narrow header: 1-line `FORGEAI // CYBERFORGE` (or `FORGEAI` below 60
  columns) with mode chip; no large emblem.
- ASCII fallback is used when `FORGEAI_ASCII` is truthy or the output encoding
  cannot represent the block glyphs. No image protocols, web fonts or custom
  terminal fonts are used.

## 5. Screen inventory

| # | Screen / surface | Purpose | Key states |
| --- | --- | --- | --- |
| 1 | Welcome | Brand, version, runtime, local-only, workspace, model, quick starts, recent sessions, shortcuts | First run / general chat / project workspace / runtime ready |
| 2 | Conversation shell | Persistent header, timeline, composer, sidebar, status rail | Idle, streaming, tool activity, awaiting approval, errored, resized |
| 3 | Ask mode | Read-only Q&A; ask accent + `READ-ONLY` legend | Workspace or no-project general chat |
| 4 | Plan mode & plan review | Read-only planning; draft edit; structured plan approval | Draft, edited, awaiting approval, approved/rejected |
| 5 | Build activity | Approval-gated execution, real state/elapsed, ordered tool events, evidence | Running, waiting approval, verifying, completed/failed/cancelled |
| 6 | Diff viewer | Multi-file summary, file list, syntax-highlighted unified diff, wide-only split | Git diff, empty diff, binary, no project |
| 7 | Approval dialog | Exact action, full diff/content/command, warnings, typed-`yes` approval | Plan/file/command/undo/delete/config/download/generic; pending, rejected, approved |
| 8 | Model selector | Searchable installed local models with real metadata and compatibility | Installed, current mark, chat-only, research-only marking |
| 9 | Command palette | Searchable registry of real slash commands with descriptions | Browsing, filtered, insert-into-composer, direct command |
| 10 | Session browser | Local session list, detail, read-only resume, forget with approval | Empty, populated, resumed read-only context, forget queued |
| 11 | Narrow layout (<60 cols) | Simplified single-column interface | Header compact, sidebar hidden/overlay, stacked composer |
| 12 | Alternate theme | Light (or any theme) applied through tokens | Session theme switch; legacy aliases |
| 13 | Setup & runtime recovery | Branded onboarding, progress lines, choice menus, consent, path input, diagnostics | Ollama missing, model missing, workspace selection, recovery, download consent |
| 14 | Help / commands / about / doctor | Keyboard reference, command reference, diagnostics and version info | Overlay or timeline cards |
| 15 | Sidebar overlay (<90 cols) | Same reference data as sidebar, opened on demand | Toggle open/closed |

## 6. Wireframes

Wireframes use terminal-cell geometry. Real rendering is verified in
`screenshots/` and documented in [SCREENSHOTS.md](SCREENSHOTS.md).

### 6.1 Welcome — 124×36, full layout

```text
 FORGEAI // CYBERFORGE                                  [LOCAL ONLY] [Ollama ready] qwen3:1.7b
 ──────────────────────────────────────────────────────────────────────────────────────────────
  ┌─ WORKSPACE ───────────────┐  ┌─ TIMELINE ──────────────────────────────────────────────────┐
  │ ForgeAI-UI                │  │                                                             │
  │ ~/Desktop/ForgeAI-UI      │  │        ▄▄▄▄▄▄▄▄▄        F O R G E A I                       │
  │ git: feature/cyberforge-ui│  │      ▄█▀▀▀▀▀▀▀▀▀█▄      C Y B E R F O R G E                   │
  │ status: clean (summary)   │  │     ██  ▄▄▄▄▄▄▄  ██                                        │
  └───────────────────────────┘  │     ██ ▀▀▀███▀▀▀ ██     What will you forge today?           │
  ┌─ MODEL ───────────────────┐  │     ██    ███    ██                                         │
  │ qwen3:1.7b                │  │      ▀█▄ ▐███▌ ▄█▀      Local intelligence. Your control.    │
  │ installed · tools         │  │        ▀▀▀▀▀▀▀▀▀        v0.1.1 · experimental preview        │
  │ Build requires tools      │  │                                                             │
  └───────────────────────────┘  │  [1] Explore a repository        [4] Plan a feature         │
  ┌─ RUNTIME ─────────────────┐  │  [2] Explain existing code       [5] Build a new application │
  │ Ollama ready · 127.0.0.1  │  │  [3] Investigate a bug                                       │
  └───────────────────────────┘  │                                                             │
  ┌─ SESSION ─────────────────┐  │  Recent sessions  ·  none in this workspace                 │
  │ no active task            │  │  F1 Help · F2 Sidebar · F3 Models · F4 Mode · Ctrl+P Palette│
  │ context: none             │  │  Enter send · Ctrl+J newline · Ctrl+C cancel                 │
  │ usage: not reported       │  └─────────────────────────────────────────────────────────────┘
  │ budget: 8192 (configured) │  ┌─ COMPOSER ──────────────────────────────────────────────────┐
  └───────────────────────────┘  │ ASK  PLAN  BUILD       Read-only Q&A · nothing is executed  │
  ┌─ CACHE ───────────────────┐  │ > Describe a task, paste code, or press / for commands...   │
  │ runtime: cached at start  │  │                                                             │
  │ model cache: local Ollama │  └─────────────────────────────────────────────────────────────┘
  │ cloud: disabled by policy │  Enter Send  Ctrl+J Newline  Tab Complete/Next  / Commands  ? Help
  └───────────────────────────┘
 [ASK] read-only · qwen3:1.7b · Ollama ready · local only        Following · 124×36
```

### 6.2 Main conversation shell (streaming / idle)

```text
 FORGEAI // CYBERFORGE                                  [LOCAL ONLY] [Ollama ready] qwen3:1.7b
 ──────────────────────────────────────────────────────────────────────────────────────────────
 ┌─ WORKSPACE / MODEL / RUNTIME ─┐  ┌─ TIMELINE ───────────────────────────────────────────────┐
 │ sidebar (see 6.1)             │  │  You · ask                                   14:02:11    │
 │                               │  │  Explain how src/forgeai/cli.py starts ForgeAI.         │
 │ TASK                          │  │                                                          │
 │ state: EXECUTING              │  │  FORGEAI · unverified, partial             0:04          │
 │ elapsed: 0:04                 │  │  ForgeAI starts from `forgeai.cli:main` ...             │
 │ [ok] read_file cli.py  0.01s  │  │  ```python                                               │
 │ [ok] search_code ...          │  │  def main(): ...                                         │
 │                               │  │  ```                                                     │
 │ [running] [-] Working locally │  │                                                          │
 └───────────────────────────────┘  │  [ok] read_file  src/forgeai/cli.py  exit 0   0.012s     │
                                    │  [ok] search_code  "def interactive"          0.004s     │
                                    └──────────────────────────────────────────────────────────┘
                                    ┌─ COMPOSER ───────────────────────────────────────────────┐
                                    │ ASK  PLAN  BUILD                                         │
                                    │ > draft next request...        (editable while working)  │
                                    │ Enter Send  Ctrl+C Cancel  Ctrl+J Newline                │
                                    └──────────────────────────────────────────────────────────┘
 [ASK] read-only · qwen3:1.7b · Ollama ready · local only        Streaming · follow on · 124×36
```

Scrollback rule: the timeline follows new content only while the user is at
the bottom. Scrolling up switches to **scroll paused** and new tokens never
yank the viewport. `End` on the timeline (or `/`-palette action) returns to
follow mode.

### 6.3 Ask mode (read-only)

```text
 ASK  PLAN  BUILD          Read-only Q&A · nothing is executed
 > [what is the entry point of this project?____________________________]
 [ASK] read-only · qwen3:1.7b · tools advertised
```

Ask is always available, including in no-project general chat. Plan and Build
require a project workspace; attempting them shows an actionable notice and
does not switch mode.

### 6.4 Plan mode / plan review dialog

```text
 ┌─ REVIEW PLAN ────────────────────────────────────────────── [PLAN] read-only ─┐
 │ Objective                                                                     │
 │   Add a health endpoint to the local server                                  │
 │                                                                               │
 │ Ordered steps (exact approved order)                                          │
 │   1. Inspect src/app.py and tests/test_app.py                                 │
 │   2. Add GET /health returning {"status":"ok"} in src/app.py                  │
 │   3. Verify by running tests/test_app.py and observing the health check       │
 │                                                                               │
 │ Affected files named in steps  src/app.py, tests/test_app.py                  │
 │ Dependencies                  not reported by the local planner               │
 │ Acceptance / verification     step 3 (as written in the plan)                │
 │ Risks                         not reported by the local planner               │
 │ [!] Approving a plan does not edit files or run commands. Every later action  │
 │     needs its own exact approval.                                             │
 │                                                                               │
 │ [ Reject / Esc ]   [ Edit steps ]   Type yes to approve: [__________]         │
 └───────────────────────────────────────────────────────────────────────────────┘
```

The plan draft step (`edit_plan`) shows the same ordered steps with a
multiline editor; keeping the draft returns the validated steps unchanged,
while edits are passed back to the engine, which re-validates them with
`checked_steps`.

### 6.5 Build activity

```text
 ┌─ APPROVAL GATE ────────────────────────────────────────────────────────────────┐
 │ state: AWAITING_APPROVAL · elapsed 0:12 · 1 tool completed · approval pending  │
 └────────────────────────────────────────────────────────────────────────────────┘
 You (build): Create ok.py with answer = 4 and verify it.
 FORGEAI plan draft: 1. Create ok.py  2. Verify tests/test_ok.py
 [ok] write_file  ok.py  tests passed: 0  exit n/a  checkpoint ck-18f2   0.02s
     exact proposal  {"file":"ok.py",...} +answer = 4
 [ok] run_tests  tests passed: 1  exit 0                                0.41s
 Result [COMPLETED]  Observed passing tests: 1 · tests passed: 1, exit 0
 Changes: Recorded file changes: ok.py (undo ck-18f2)
 Metrics: elapsed 0.8s · 2 tools · retries 0
```

Only real engine states are shown: `PLANNING`, `AWAITING_APPROVAL`,
`EXECUTING`, `VERIFYING`, and terminal states. Elapsed time is computed from
the actual task start; there is no invented percentage. Tool rows are
expandable; completion appears only from the engine's verified outcome.

### 6.6 Approval dialog

```text
 ┌─ APPROVE FILE CHANGE ───────────────────────────────────────────── [BUILD] ─┐
 │ Modify file  src/forgeai/example.py                                         │
 │ Before SHA-256 9f1c…   After SHA-256 4ab0…                                  │
 │ Diff  1 file changed, +1 -1                                                 │
 │ ┌──────────────────────────────────────────────────────────────────────────┐ │
 │ │  12  - return old_value                                                  │ │
 │ │  12  + return new_value                                                  │ │
 │ └──────────────────────────────────────────────────────────────────────────┘ │
 │ [!] Changes only this relative workspace file after approval.              │
 │ [!] The preview must still match before replacement, or the write aborts.  │
 │ [ Exact request text ]                                     (scroll for all)  │
 │                                                                             │
 │ [ Reject / Esc ]       Type yes to approve this exact action: [________]    │
 └─────────────────────────────────────────────────────────────────────────────┘
```

- Full proposal is always available, scrollable, never truncated for security
  information. The typed word `yes` is required; Enter on empty or any other
  text rejects. Reject is focused by default. Escape, Ctrl+C or app close
  returns `False` (never approves). Approve remains a single `True` callback.

### 6.7 Diff viewer

```text
 ┌─ GIT DIFF ───────────────────────────────────────────────────────────────────┐
 │ git status: M src/forgeai/example.py     1 file changed, +1 -1               │
 │ Files  [1] M src/forgeai/example.py                                          │
 │ ┌─ src/forgeai/example.py  M  +1 -1 ─────────────────────────────────────────┐ │
 │ │ @@ -12,1 +12,1 @@                                                         │ │
 │ │  12  - return old_value                                                   │ │
 │ │  12  + return new_value                                                   │ │
 │ └───────────────────────────────────────────────────────────────────────────┘ │
 │ [ / ] file   s split (wide ≥160)   Up/Down scroll   Esc close                 │
 └───────────────────────────────────────────────────────────────────────────────┘
```

Unified view is primary; split view is available only when the terminal is at
least 160 columns wide. No truncation is applied to the viewer; large diffs
scroll. Security-sensitive approval previews use the same full diff renderer
inside the approval modal.

### 6.8 Model selector

```text
 ┌─ SELECT LOCAL MODEL ───────────────────────────────────────── [SESSION ONLY] ─┐
 │ Search installed models: [qwen__________________________________________]     │
 │ ┌─ installed (2) ──────────────────────────┐ ┌─ details ─────────────────────┐ │
 │ │ * qwen3:1.7b           1.36 GB  tools    │ │ qwen3:1.7b (current)          │ │
 │ │   llama3.2:3b          2.0 GB   tools    │ │ installed locally in Ollama   │ │
 │ └──────────────────────────────────────────┘ │ size 1.36 GB · Q4_K_M        │ │
 │                                              │ capabilities: completion,tools│ │
 │                                              │ tool calls: native tools      │ │
 │                                              │ thinking: not reported        │ │
 │                                              │ runtime: ready                │ │
 │                                              │ research-only: no             │ │
 │                                              └───────────────────────────────┘ │
 │ [ Cancel / Esc ]   Enter select · no model is downloaded automatically        │
 └───────────────────────────────────────────────────────────────────────────────┘
```

Only fields present on `ModelInfo` are shown; missing values read
`not reported`. GPT-OSS models are marked **research-only** and are never
selected or downloaded automatically. `qwen3:1.7b` remains the production
default.

### 6.9 Command palette

```text
 ┌─ COMMAND PALETTE ─────────────────────────────────────────────────────────────┐
 │ > [pl_____________________________________________________________]           │
 │   /plan [task]        Switch to read-only planning; optionally run a task     │
 │   /clear              Clear active conversation context; history is kept      │
 │                                                                               │
 │ Up/Down navigate · Enter run or insert · Esc close · commands match /help     │
 └───────────────────────────────────────────────────────────────────────────────┘
```

### 6.10 Session browser

```text
 ┌─ SESSIONS · ForgeAI-UI ───────────────────────────────────────────────────────┐
 │ ┌─ local sessions (3) ────────────────────┐ ┌─ details ───────────────────────┐│
 │ │ 8f2a19c1  build  COMPLETED  14:02       │ │ session 8f2a19c1               ││
 │ │ 3b7e0d44  ask    COMPLETED  13:41       │ │ mode build · model qwen3:1.7b  ││
 │ │ 91cc02ae  plan   COMPLETED  yesterday   │ │ status COMPLETED · 2026-12-28  ││
 │ └─────────────────────────────────────────┘ │ workspace ForgeAI-UI          ││
 │                                             │ summary preview (read-only)    ││
 │ [ Resume read-only ] [ Forget… ] [ New ]    │ ...                            ││
 │ Esc close · Resume loads prior context in ASK mode; Forget is queued through │
 │ the existing exact-yes approval.                                              │
 └───────────────────────────────────────────────────────────────────────────────┘
```

### 6.11 Narrow terminal — 48×28 (<60 breakpoint)

```text
 FORGEAI // CYBERFORGE          [ASK] [LOCAL]
 ──────────────────────────────────────────────
 What will you forge today?
 Local intelligence. Your control.
 v0.1.1 · qwen3:1.7b · Ollama ready
 Workspace: ForgeAI-UI · 48×28

 [1] Explore a repository
 [2] Explain existing code
 [3] Investigate a bug
 [4] Plan a feature
 [5] Build a new application

 F1 Help · F2 Info · Ctrl+P Commands
 ┌──────────────────────────────────────────┐
 │ ASK · read-only                          │
 │ > Describe a task or press / for commands│
 │                                          │
 └──────────────────────────────────────────┘
 [ASK] qwen3:1.7b · local only · 48×28
```

Below 60 columns: one-line header, emblem hidden, sidebar hidden (F2 opens the
sidebar overlay), quick starts stack in one column, overlays use nearly the
full width, hint rail shows only the essentials.

### 6.12 Setup / runtime recovery

```text
 ┌─ FORGEAI CYBERFORGE · SETUP ──────────────────────────────────────────────────┐
 │   (emblem)   Local Ollama is not ready                                        │
 │              ForgeAI uses only local Ollama on http://127.0.0.1:11434 with    │
 │              cloud disabled. Official source: https://ollama.com/download     │
 │                                                                               │
 │  [Failed] Start Ollama — local Ollama is unavailable                           │
 │  [Checking] Checking local Ollama and configured model qwen3:1.7b             │
 │                                                                               │
 │  Choose an action                                                            │
 │  ┌─────────────────────────────────────────────────────────────────────────┐  │
 │  │ > 1. Start local Ollama                                                 │  │
 │  │   2. Retry check                                                        │  │
 │  │   3. Diagnostics                                                        │  │
 │  │   4. Exit                                                               │  │
 │  └─────────────────────────────────────────────────────────────────────────┘  │
 │  1-4 select · Enter confirm · Esc cancel (nothing is installed silently)      │
 └───────────────────────────────────────────────────────────────────────────────┘
```

Setup progress lines come only from `StartupCoordinator` (`ui.status_line`,
`ui.onboarding`, `ui.diagnostics`). Download/install consent always routes
through the same approval dialog and requires typed `yes`; nothing is
downloaded or installed automatically.

## 7. Component hierarchy

```text
CyberForgeApp (Textual App; themes, bindings, modal queue, worker lifecycle)
├─ MainScreen
│  ├─ BrandHeader            (emblem/wordmark, runtime/model chips)
│  ├─ Body (Horizontal)
│  │  ├─ MainColumn (Vertical)
│  │  │  ├─ SetupPanel       (visible during onboarding/recovery only)
│  │  │  ├─ ActivityStrip   (state label, spinner/static, real elapsed)
│  │  │  ├─ Timeline (VerticalScroll; follow mode, scroll pause)
│  │  │  │  ├─ WelcomePanel      (brand, quick starts, recent sessions, shortcuts)
│  │  │  │  ├─ UserMessage
│  │  │  │  ├─ AssistantMessage  (MarkdownStream, unverified label, elapsed)
│  │  │  │  ├─ ActivityRow       (expandable tool result detail)
│  │  │  │  ├─ PlanCard          (draft/approved summary)
│  │  │  │  ├─ EvidenceCard      (terminal outcome, evidence, changes, metrics)
│  │  │  │  └─ NoticeCard        (mode, status, doctor, about, commands, errors)
│  │  │  └─ ComposerDock
│  │  │     ├─ ModeRow         (ASK / PLAN / BUILD buttons + mode legend)
│  │  │     ├─ Composer        (TextArea: Enter send, Ctrl+J newline, history, completion)
│  │  │     └─ ComposerHint    (contextual key hints; completion popup)
│  │  └─ Sidebar (VerticalScroll; visible ≥90 cols, overlay below 90)
│  │     ├─ WorkspacePanel   (name, directory, git branch/status from read-only git)
│  │     ├─ ModelPanel       (name, installed/caps/tool compat from events)
│  │     ├─ RuntimePanel     (local-only, Ollama state/detail, check cache)
│  │     ├─ SessionPanel     (session id, mode, context loaded, budget/usage honesty)
│  │     ├─ TaskPanel        (state, elapsed, recent tool events, approvals)
│  │     └─ CachePanel       (runtime cache, local model store, policy note)
│  └─ StatusRail             (mode label, model, runtime, follow state, size, hints)
├─ Dialogs / ModalScreens
│  ├─ ApprovalDialog     ├─ ModelSelector       ├─ CommandPalette
│  ├─ PlanDraftDialog    ├─ SessionBrowser      ├─ DiffViewer
│  ├─ ChooseDialog       ├─ ConfirmDialog       ├─ PromptDialog
│  ├─ DiagnosticsDialog  ├─ HelpDialog          ├─ SidebarOverlay
│  └─ SelectionDialog (startup choose)
└─ CyberUI bridge (adapter.py, worker thread ↔ UI thread; blocking modal futures)
```

## 8. Keyboard interactions

| Context | Keys | Action |
| --- | --- | --- |
| Composer | `Enter` | Submit prompt / slash command |
| Composer | `Ctrl+J` | Insert newline (multiline editing) |
| Composer | `Up` / `Down` | Cursor movement; at first/last line, prompt history |
| Composer | `Tab` | Accept inline slash completion; otherwise move focus |
| Composer | `Shift+Tab` | Previous focus |
| Composer | `/` on empty composer | Open command palette |
| Composer | `Esc` | Dismiss completion / close overlay; never sends |
| Global | `Ctrl+P` | Command palette (works from timeline/sidebar) |
| Global | `Ctrl+C` | Cancel running task (preserves draft); safe when idle |
| Global | `Ctrl+Q` | Clean exit (safe modal rejection + EOF to controller) |
| Global | `F1` | Help overlay |
| Global | `F2` | Toggle sidebar (or sidebar overlay when width < 90) |
| Global | `F3` | Open model selector (same as `/model`) |
| Global | `F4` | Cycle mode ASK → PLAN → BUILD (workspace required for Plan/Build) |
| Timeline | `Up`/`Down`, `PgUp`/`PgDn`, `Home`/`End` | Scroll; `End` resumes follow mode |
| Palette / lists | `Up`/`Down`, `Enter`, `Esc`, typing | Navigate, choose, cancel, search |
| Approval | `Tab`/`Shift+Tab`, type `yes` + `Enter`, `Esc` | Move focus; explicit approve; reject |
| Diff viewer | `[`/`]` or `Left`/`Right`, `s`, `Up`/`Down`, `Esc` | Previous/next file, toggle split (≥160), scroll, close |
| Plan draft | `Ctrl+J` newline, `Tab` focus buttons, `Esc` keep draft | Edit one step per line; engine re-validates |
| Sidebar overlay | `Esc`, `F2` | Close |

Terminal conflicts avoided: no Ctrl+S/X/Z/D as primary UI shortcuts, no Alt
combinations (terminal menu conflicts), no reliance on emoji. `Ctrl+C` is
handled as a priority binding so a focused editor cannot swallow or leak it.

## 9. Responsive behaviour

`CyberForgeApp.HORIZONTAL_BREAKPOINTS` maps raw width (cells) to screen classes
applied and updated live on resize:

| Width | Class | Layout |
| --- | --- | --- |
| ≥120 | `-full` | Full header + two-column body with 34-col sidebar; full mode row and hint rail; quick starts in two columns; diff split allowed at ≥160 |
| 90–119 | `-compact` | Full multi-panel layout; 26-col sidebar; header chips shorten; quick starts two columns; approval/diff dialogs fit viewport |
| 60–89 | `-single` | Single column; sidebar hidden and available as F2 overlay; header 2 rows; mode buttons shorter; quick starts one/two columns; dialogs ~90% width |
| <60 | `-narrow` | Simplified: one-row compact header, emblem hidden, sidebar hidden (F2 overlay), composer 3 rows, minimal status rail, dialogs near full width, no split diff |

Resize is handled by Textual's layout engine; timeline scroll position and
composer draft survive resizes. Tests resize 130→100→76→50 columns and verify
the layout classes and that composer/timeline remain usable.

## 10. State transitions

### Startup / setup

```text
App mount → worker starts shared interactive controller
  → StartupCoordinator: onboarding / status_line / choose / confirm / diagnostics
      → READY: welcome(info) + composer enabled (read() blocks for input)
      → CANCELLED / exit: clean app exit
      → error: error card/visible failure + clean exit with code
```

While setup is active the composer is hidden/disabled, the SetupPanel shows
branding, onboarding title/detail and real status lines. Choice/consent/path
dialogs block the worker with a future and always resolve safely on Escape,
Ctrl+C or app quit.

### Task lifecycle

```text
read() idle → user submits → controller execute() → begin_task()
  → user(task, mode) → [PLANNING → AWAITING_APPROVAL → EXECUTING → VERIFYING]*
  → stream(chunk)* → end_stream() → evidence(report) → read() again
```

- `Ctrl+C` sets the engine cancel event and safely dismisses any pending
  blocking dialog with its negative default. The engine reports `CANCELLED`;
  a cancelled assistant stream is labelled interrupted and never shown as
  complete. The composer draft is untouched.
- Failures and blocks render an error/evidence card; they are never hidden or
  marked complete. Return codes from the controller trigger a clean exit where
  the classic controller would exit.
- `/clear` clears active prior context; the UI resets restored-context markers
  on the next session/welcome/notice. Right after `/clear` the existing
  controller message is shown and the sidebar is refreshed by the next status
  refresh; the composer remains ready.

### Modes and workspace

- Mode changes are driven only by controller `mode_banner` and
  `session_header` events after `/ask`, `/plan`, `/build`, quick palette
  commands or F4 (which submits a real slash command). The UI never changes
  the controller's mode locally.
- Workspace switches reset mode to ASK and clear context in the controller;
  the next `welcome/status` refresh updates workspace/git facts.
- Plan/Build in no-project chat are refused by the controller with the
  existing explanation; the notice is shown and mode stays ASK.

### Approvals

```text
approve(action) → parse with existing pure proposal parser
  → ApprovalDialog (Reject focused; full scrollable details; exact request text)
      typed "yes" + Enter → True
      Reject / Esc / Ctrl+C / Ctrl+Q / close → False
```

No approval state is cached or defaulted. A single callback value returns to
the registry. `_cancel_on_sigint` semantics are unchanged for the classic UI;
the TUI uses the same `cancelled` event checked by `Registry.confirm`.

### Sessions and themes

- Session browser resume/forget/workspace actions enqueue the corresponding
  real slash command; the controller performs the operation. Resumed context
  sets the sidebar `restored read-only · ASK` marker; starting a new session
  header clears it.
- Theme switches update the Textual theme/design tokens immediately and do not
  persist to config files. `NO_COLOR`, `TERM=dumb`, `FORGEAI_REDUCED_COLOR`,
  `FORGEAI_THEME=plain` and non-TTY inputs continue to route to the classic
  plain UI.

## 11. Engine integration boundaries

- One shared controller function extracted from `cli.interactive` feeds both
  `TerminalUI` and `CyberUI`; command parsing and engine orchestration exist in
  exactly one place.
- `CyberUI` implements the same method surface `StartupCoordinator`, `Agent`
  and the interactive loop already call on `TerminalUI`.
- Engine-facing callbacks run in a single controller thread; UI mutations run
  on the Textual thread via posted `ControllerRequest` messages; blocking
  callbacks and modal requests wait on a single-use `Future` resolved by the
  dialog's dismiss callback (or aborted with `EOFError` on shutdown). Details
  are in [EVENT_INTEGRATION.md](EVENT_INTEGRATION.md) and
  [ARCHITECTURE.md](ARCHITECTURE.md).
- The UI implementation did not change `agent.py`, `tools.py`, `changes.py`,
  `model.py`, `storage.py`, `startup.py`, `terminal.py`, planners, prompts or
  security checks; the merge retains the engine-side changes from `ae323e6`.
- Model/tool/approval/state presentation reuses pure parsing helpers from
  `forgeai.ui` (`_parse_proposal`, `_parse_unified_diff`, `_plan_files`,
  `_model_compat`, `_tool_preview`, `format_metrics`) so classic and CyberForge
  agree on exact proposal semantics.

## 12. Validation approach

1. Run the isolated prototype with Textual `run_test` at 130×34, 100×30,
   76×28 and 48×28; inspect exported renderings and refine CSS.
2. Exercise every engine path with mock `LocalModel` replies and temporary
   workspaces (no Ollama required for unit tests).
3. Measure startup, idle CPU, RSS/tracemalloc, streaming latency, large history,
   large diff, resize and cancellation on this machine; results go to
   [PERFORMANCE.md](PERFORMANCE.md).
4. Run genuine terminal sessions. The pre-merge branch saved 12 synthetic-demo
   PNG captures under `docs/ui/screenshots/` (clearly labelled `SYNTHETIC
   DEMO`); the integrated v0.2.0 pass added 17 reviewed captures under
   `docs/screenshots/` from the frozen packaged app, unsigned installer
   preflight and bounded live-model harness. See
   [SCREENSHOTS.md](SCREENSHOTS.md) and
   [UI_INTEGRATION.md §9](../UI_INTEGRATION.md#9-genuine-v020-captures).
5. Run the full existing test suite, new TUI tests, Ruff check/format, scripted
   checks, temporary `uv build` and frozen packaging; verify protected v0.1.1
   artifacts are unchanged. Combined results and remaining release gates are
   in [TESTING.md](TESTING.md) and [UI_PROGRESS.md](UI_PROGRESS.md).

See [UI_PROGRESS.md](UI_PROGRESS.md) for actual measured outcomes and remaining
limitations. Design decisions in this document are not claims of completed
testing; verified results are recorded in the linked documents and final
report.

## 13. Related documents

- [ARCHITECTURE.md](ARCHITECTURE.md) — module map, thread model, routing and
  responsive composition.
- [EVENT_INTEGRATION.md](EVENT_INTEGRATION.md) — callback surface, ordering,
  Futures, cancellation and approval fail-closed behavior.
- [THEMES.md](THEMES.md) — six palettes, aliases, measured contrast, ASCII and
  reduced-motion behavior.
- [KEYBOARD.md](KEYBOARD.md) — every shortcut, dialog and composer key.
- [ACCESSIBILITY.md](ACCESSIBILITY.md) — keyboard, focus, contrast, layout,
  fallbacks and untested areas.
- [SCREENSHOTS.md](SCREENSHOTS.md) — pre-merge `SYNTHETIC DEMO` fixture captures
  and pointer to genuine integrated v0.2.0 captures.
- [PERFORMANCE.md](PERFORMANCE.md) — synthetic harness, measurements and
  measured startup evidence.
- [TESTING.md](TESTING.md) — combined automated tests, terminal/live checks,
  layout audit, package verification and protected-artifact checks.
- [UI_PROGRESS.md](UI_PROGRESS.md) — integrated candidate status, evidence,
  limitations and remaining release gates.
- [../UI_INTEGRATION.md](../UI_INTEGRATION.md) — engine/UI authority contract,
  merge snapshot, gate status and genuine-capture provenance.
