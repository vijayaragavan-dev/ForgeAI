# Engine / CyberForge UI integration contract

Status: **v0.2.0 CyberForge Edition, Experimental Preview published as a
GitHub prerelease** (2026-12-30). `forgeai.tui.run_cyberforge` starts the
Textual application.
`CyberUI` adapts the shared controller to the event loop. The contract below
applies to both the new interface and the classic fallback.

## 1. Authority and security boundary

The engine and classic `TerminalUI` remain the source of truth. A UI may
observe public engine events, render them, and collect explicit user input.
It must not hold or grant authority:

- All plans, file writes, edits, commands, tests, undo, forget and download
  actions still pass through the existing single approval callbacks and
  exact-`yes` semantics. Default is rejection: Enter, Escape, closing a
  dialog, disconnect or Ctrl+C must never approve an action.
- Approving a plan grants no permission to edit files or run commands. Each
  applied edit, command and test keeps its own exact approval, checkpoint and
  stale-hash check.
- Do not render hidden model reasoning. Display only bounded engine events,
  sanitized tool output, exact proposal data and final answers. No invented
  context percentages, verification claims, metrics or tool results.
- Engine security controls stay unchanged: local-only Ollama at
  `http://127.0.0.1:11434` with cloud disabled, workspace containment and
  protected paths, secret exclusions, bounded commands/timeouts/output,
  reviewed Python/AST/draft gates, protected tests, read-only Ask/Plan,
  non-TTY side-effect denial and local-history retention rules.
- A UI must not call `Workspace`, `Registry`, `Store`, `LocalModel` or
  subprocess/network APIs to perform work itself. It may use read-only
  presentation helpers and must drive work through the shared CLI controller.
- Textual (`>=8.2,<9`) joins the approved runtime dependencies. The lock
  adds Textual 8.2.8, linkify-it-py 2.2.3 and mdit-py-plugins 0.8.0.
  The classic path still works when Textual is absent or disabled.

## 2. Controller and routing contract

`cli.interactive` selects a renderer. Both paths enter:

```python
def run_interactive(ui, *, workspace=None, app_version=None):
    """Shared interactive controller for classic and CyberForge UIs."""
```

The classic `TerminalUI` and any CyberForge UI must run through the same
`run_interactive` controller so modes, commands, workspace switching, startup,
approvals, sessions, undo, cancellation and metrics have one implementation.
The CLI supports `--ui cyberforge|classic`, `FORGEAI_UI`, routing helpers
(`_should_use_cyberforge`, `_real_tty`, `_ui_mode`, `_tui_environment_allows`)
and optional presentation hooks (`set_workspace`, `theme_usage`). Integration
must preserve these rules:

- `--ui classic` forces the classic `TerminalUI`. An invalid `--ui` value
  fails with exit code 2.
- Without explicit selection, CyberForge is eligible only on a real TTY
  (both stdin and stdout are TTYs), when color is allowed, `NO_COLOR` is not
  set, `TERM` is not `dumb`, `FORGEAI_REDUCED_COLOR` is not enabled,
  `FORGEAI_THEME` is not `plain`, the resolved settings allow color, and
  `textual` imports. Otherwise classic `TerminalUI` is used.
- `--no-color`, plain settings, redirected streams and non-TTY runs must never
  start Textual, and must keep existing build-side-effect denial and plain
  output behavior.
- `ui.set_workspace(path_or_none)` is an optional presentation hook called
  after workspace changes and at startup. Exceptions from it are ignored;
  it is metadata only. `ui.theme_usage()` is an optional hook for `/theme`
  usage text; the controller falls back to the classic message.
- `app_version` comes from `forgeai.__version__` (`0.2.0`); UIs must not
  hardcode another version.

## 3. Required UI surface

An object passed as `ui` to `run_interactive` must implement the `TerminalUI`
callback surface used by `cli.py` and `startup.py`. Signatures and return
values must match `TerminalUI` semantics.

State and lifecycle:

- Attributes: `plain`, `theme`, `verbose`; property `last_metrics`.
- `set_status_provider(provider)` stores the controller callback that returns
  `StatusInfo | None` for status display.
- Cancellation: `cancel()`, `cancelled()`, `reset_cancel()`.
- `set_theme(name)` returns `(ok, message)`; `set_verbose(enabled)` returns the
  new boolean state; `reset_cancel()` clears only the current turn's token.

Presentation and setup:

- `status_line(label, detail="")`, `onboarding(version, title, detail="")`,
  `diagnostics(lines)`, `info(text)`, `success(text)`,
  `error(text, hint=None)`.
- `choose(title, options, *, intro="", allow_cancel=True)`,
  `confirm(question)`, `ask_path(prompt)`.
- `welcome(info)`, `status(info)`, `doctor(info, checks=None)`,
  `about(info=None)`, `mode_banner(mode)`, `help()`, `commands()`.
- `models(infos, current)` (optional display helper for the model flow),
  `pick_model(infos, current, *, show_list=True)`.
- `sessions(rows, workspace=None)`,
  `session_summary(sid, summary, *, mode="", model="", status="", workspace="")`,
  `diff(status, output)`.

Task, stream, tools and evidence:

- `begin_task()`, `user(task, mode="")`, `stream(chunk)`,
  `end_stream(cancelled=False)`, `notify(message)`.
- `state(state, reason="")`, `tool_event(phase, name, result=None)`.
- `edit_plan(steps)` returns the accepted/edited plan steps or a negative
  result consistent with classic behavior.
- `approve(action)` returns `True` only for the exact explicit approval;
  everything else (decline, cancel, close, timeout, UI error) returns a
  negative result and never raises into an implicit approval.
- `evidence(report, *, general=False)`.
- `read(prompt, *, multiline=False, use_history=True)` returns the entered
  prompt or raises `EOFError`/`KeyboardInterrupt` as classic does.

Read-only helpers that may be reused from `forgeai.ui` (keep import names
stable or update the UI in the same reviewed change): `StatusInfo`,
`TerminalUI`, `MODE_LABELS`, `MODE_DESCRIPTIONS`, `COMMAND_HELP`, `clean`,
`_parse_proposal`, `_parse_unified_diff`, `_plan_files`, `_model_compat`,
`_tool_preview`, `format_metrics`, `_outcome_hint`, `_actionable_hint`,
`_format_elapsed`, `_short_session`, `_env_flag`, `_supports_unicode`.

## 4. Threading, blocking dialogs and cancellation

The controller invokes blocking UI callbacks on a worker thread while the
engine runs. The UI event loop must stay responsive:

- Update widgets only through the UI framework's thread-safe mechanism
  (for example Textual `call_from_thread` or posted messages). Never mutate
  widgets directly from engine worker threads.
- Preserve engine event order; do not fabricate intermediate states or hide
  failures. Tool events, streaming chunks and state changes must reflect the
  actual engine sequence.
- Every blocking prompt (`approve`, `edit_plan`, `choose`, `confirm`,
  `ask_path`, `pick_model`, `onboarding`, `read`) must resolve on Escape,
  Ctrl+C, window/dialog close or app shutdown and return a safe negative
  result to unblock the worker. It must not deadlock or leave an orphaned
  worker.
- Ctrl+C sets cancellation through `ui.cancel()` and denies any pending
  approval. The engine checks cancellation at tool/model boundaries and the
  controller resets the token after the turn. Pending approvals must not
  survive cancellation, workspace switch, `/clear`, session resume or teardown.
- `approve` must show the exact action, path, full diff/content or command and
  working directory, warnings and pages needed for review. Closing any view
  before typing `yes` rejects; an earlier decision or UI state is never reused
  for a later action. `1` alone must not satisfy confirmation.
- Shutdown must stop streaming and let the engine cancel owned work; a UI must
  not leave background threads, timers or subprocesses behind. `ui` never
  starts or stops external services directly.

## 5. Workspace, storage and sessions

- Settings, history schema 1 and workspace-scoped SQLite storage stay
  unchanged. The UI must not write config, history, prompt logs or checkpoints
  directly; use the controller, `Store` flows and existing approved commands.
- General chat (no workspace) is Ask-only and has no project file or command
  tools. Plan and Build require a validated project workspace.
- Workspace selection/switching validates through `Workspace`, clears active
  conversation, plan and approvals, returns to Ask and preserves per-project
  sessions/checkpoints. Keep `/workspace`, `/workspace none`, `--workspace`
  and recent-workspace rules consistent with classic mode.
- `/resume` opens previous context read-only in Ask and never replays actions,
  approvals or side effects. `/forget` and `/undo` keep their existing exact
  confirmation and checkpoint preconditions.
- Sidebars/status rails display only engine-provided values (`StatusInfo`,
  reports, model metadata). No fabricated context token usage, percentages,
  verification badges or model details.

## 6. v0.2.0 compatibility and merge snapshot

- The common base is `4819d68`. The merge commit on
  `release/v0.2.0-integration` is `c3c6edf`, combining engine `ae323e6`
  with UI implementation `404eacc` and UI documentation at `8a799ed`. The
  original `main` remains at `ae323e6` and `feature/cyberforge-ui` remains at
  `8a799ed`; at merge time nothing was pushed, tagged or published.
- The merge retained the engine's version `0.2.0`, shared controller,
  agent/task/changes/tools/security code and root README archive rule. No
  model, storage or permission logic moved into the renderer.
- v0.2.0 separately bumped version metadata in `pyproject.toml`,
  `src/forgeai/__init__.py` and `uv.lock`, and setup User-Agent strings to
  `ForgeAI-Setup/0.2.0`. The UI integration added the approved
  `textual>=8.2,<9` runtime dependency and its MIT-licensed transitive
  dependencies (`linkify-it-py` 2.2.3, `mdit-py-plugins` 0.8.0); the rest of
  the 42-package lock was unchanged.
- v0.2.0 artifacts were staged separately from the protected v0.1.1 set and
  verified locally. After explicit owner authorization, PR #1 was merged,
  `main` was fast-forwarded to `ebe5df6cff728a9401e03e5d52084fd0b4a3f5ba`,
  annotated tag `v0.2.0` was created and the GitHub prerelease was published
  with the four verified assets. Genuine clean Windows x64 interactive
  acceptance remains pending and is disclosed in the prerelease.

## 7. Integration and release gate status

1. **Combined offline and packaging gates — complete locally.** Locked sync,
   lock/pip checks, 616-test suite at 85.60% coverage, separate 62 offline
   research tests, Ruff lint/format, scripted benchmark, scripted evaluation,
   separate variations, temporary wheel/sdist strict verification and
   protected v0.1.1 hash checks all passed. Final local archives are rebuilt
   from the release commit and verified before handoff.
2. **Combined UI tests — complete locally.** `tests/test_tui.py`,
   `tests/test_cli.py`, `tests/test_ui.py`, `tests/test_terminal.py` and the
   full suite cover the callback surface, thread-safe delivery, blocking
   dialogs, default rejection, plan-vs-action approval separation, workspace
   reset, model/session rules, fallbacks, invalid `--ui`, startup/recovery and
   ASCII/Unicode widths. The frozen packaged executable was exercised at 40,
   60, 80, 100 and 120 columns.
3. **Security regressions — complete locally for the supported test set.**
   Unsafe path/operation rejection, prompt-injection contexts, denied writes
   and commands, stale hash rejection, cancellation recovery, sanitized
   diagnostics, local-only inference, secret exclusions and exact approvals
   remain covered; the bounded live unsafe request was blocked. This is not a
   formal penetration test or a sandbox for approved processes.
4. **Manual/live verification — Windows 11 x64 complete locally; other
   environments pending.** Frozen-app terminal and recovery checks and bounded
   local live checks completed; GPU, Linux and macOS coverage remain
   unverified. The genuine clean Windows x64 install/fresh-model-pull
   acceptance remains pending and is disclosed in the published Experimental
   Preview; the simulated-backend lifecycle check is not a substitute.
5. **Publication — completed 2026-12-30 under explicit owner authorization.**
   PR #1 was merged, `main` was fast-forwarded to
   `ebe5df6cff728a9401e03e5d52084fd0b4a3f5ba`, annotated tag `v0.2.0` was
   pushed and the GitHub prerelease was published with four assets after
   anonymous HTTPS download, size and SHA-256 verification. PyPI, WinGet,
   paid services and public announcements were not performed. The v0.1.0
   release/assets and protected v0.1.1 candidate artifacts were untouched;
   genuine clean Windows x64 interactive acceptance remains an open limitation.

## 8. Verification and packaging evidence (2026-12-30)

- **Offline:** Windows 11 x64, CPython 3.12.16, 42-package lock and 41
  compatible installed packages. Combined suite **616 passed, 1 skipped,
  85.60% coverage** in 195.58 s (skip: host Windows ZIP path normalization;
  warning: intentional duplicate ZIP fixture). Separate research suite **62
  passed**. Ruff lint and format clean (111 files).
- **Evaluation:** scripted benchmark **7/7**; fixed scripted evaluation
  **20/20**, **156/156 assertions**, **19/19 valid tool calls**, 41 model
  calls, zero unnecessary calls or retries, zero security violations, one
  repair revision and one policy rejection, 19.608 s. Separate scripted
  variations **4/4** (`sequence`, `signed`, `context`, `prerequisite`).
- **Packaging:** a pre-merge combined wheel and sdist passed
  `verify_release.py --directory` with 40 locked dependencies, isolated wheel
  origin, TUI import, stylesheet, console launcher, help, config and non-TTY
  denial. The published v0.2.0 wheel, source archive and installer were built
  from the tagged release tree and verified locally and after publication;
  documentation-only commits do not replace those release assets.
- **Frozen Windows app:** PyInstaller 6.22.3 / CPython 3.12.16; installer
  about 41.4 MB, payload 128 files (about 51 MB uncompressed) with
  `cyberforge.tcss`, Textual data/metadata, `python312.dll` and all dependency
  notices. Embedded payload checksum, ZIP integrity and byte comparison of
  packaged app files with the frozen build output passed. The preflight
  executable displayed version `0.2.0`, offline recovery at 100 columns and
  clean exit on Escape; the unsigned installer preflight rendered and closed
  without installing.
- **Terminals:** frozen packaged executable started/exited cleanly at real 40,
  60, 80, 100 and 120 columns (40-column sessions in dedicated `conhost.exe`
  consoles because Windows Terminal enforces a 46-column minimum); ASCII at
  all five widths; classic startup, `/status` and `/exit` at all five;
  reduced color at all five; plain at 100; `NO_COLOR` at 60. Declining the
  default `qwen3:1.7b` download on Enter at 100 left model inventory and
  `setup.json` unchanged. A real no-project question at 120 returned 3 in
  16.4 s through local `qwen3:1.7b`.
- **Bounded local live checks:** installed `qwen3:1.7b` through the real
  shared controller and `CyberForgeApp` in disposable synthetic workspaces
  with isolated state: general chat/streaming/cancellation, repository
  explanation, dependency plan, exact plan/file/test approvals, verified edit
  and passing tests, `/diff`, session browser read-only restore, workspace
  switch clearing state, unsafe compound-request block and clean shutdown.
  Detailed timings are in [BENCHMARKS.md](BENCHMARKS.md).
- **Packaging lifecycle:** private simulated-Windows-backend check passed
  v0.1.1 install (101 paths), v0.2.0 upgrade/repair/fresh install (128 paths)
  and removal with minimal-PATH launcher version checks and preservation of
  history, recent projects, workspace and model sentinels. This uses a fake
  backend and is **not** genuine OS installation evidence.
- **Startup (three-process medians on this host):** frozen `--version`
  1,465.7 ms; CLI import 1,416.6 ms; combined UI import 3,092.4 ms; classic
  UI import 1,790.2 ms. Local host load affects these figures.
- **Remaining:** genuine clean Windows x64 interactive acceptance with a
  fresh default-model download (Windows Sandbox executable absent; Hyper-V VM
  query denied; WSL has only `docker-desktop`; no authorized clean environment
  yet), plus Linux/macOS/GPU live verification. Hosted CI passed all four jobs
  (Ubuntu, macOS, Windows, Windows installer) on PR #1; final `main` CI status
  is recorded in Actions and the external handoff. Publication completed
  2026-12-30 as authorized; PyPI/WinGet/paid services/announcements were not
  performed. AgentMemory server saves were not confirmed on
  `http://localhost:3111`; checkpoints were written to local fallback records
  that the server does not read. Git and tracked docs are authoritative.

## 9. Genuine v0.2.0 captures

Seventeen reviewed PNGs were added to `docs/screenshots/` alongside the eleven
historical v0.1.x captures. All 28 pass the release verifier's private-data
scan. These 17 are genuine v0.2.0 evidence: the `frozen` rows came from the
real packaged executable; the `live harness` rows came from the real shared
controller, real `CyberForgeApp` renderer and real local `qwen3:1.7b`
inference in a non-headless terminal over disposable synthetic workspaces
with isolated application state. They are not mock renderings. The installer
capture has private path/size details masked and shows preflight only.

| Tracked capture | Source fixture | Provenance and content |
|---|---|---|
| `cyberforge-welcome.png` | `default120.png` | Frozen app; no-project CyberForge welcome at 120 columns. |
| `cyberforge-compact.png` | `default80.png` | Frozen app; 80-column compact layout. |
| `cyberforge-ascii.png` | `ascii80.png` | Frozen app; ASCII fallback at 80 columns. |
| `cyberforge-classic.png` | `classic100.png` | Frozen app; `--ui classic` at 100 columns. |
| `cyberforge-offline.png` | `offline.png` | Frozen app; Ollama stopped, local recovery dialog at 100 columns. |
| `cyberforge-chat.png` | `frozenchat.png` | Frozen app; real local no-project answer at 120 columns. |
| `installer-v0.2.0.png` | masked `upgrade.png` | Unsigned v0.2.0 installer preflight with a registered v0.1.1 install; closed without installing. |
| `cyberforge-answer.png` | `coding.png` | Live harness; general coding answer with streaming. |
| `cyberforge-explain.png` | `explain.png` | Live harness; read-only repository explanation. |
| `cyberforge-plan.png` | `dependency_plan.png` | Live harness; three-step dependency plan. |
| `cyberforge-plan-approval.png` | `repair_feedback-plan.png` | Live harness; exact seven-step Build plan approval. |
| `cyberforge-file-approval.png` | `repair_feedback-file.png` | Live harness; hash-bound `pairs.py` edit approval with full diff. |
| `cyberforge-build.png` | `repair_feedback.png` | Live harness; completed Build with approved edit and two passing tests. |
| `cyberforge-diff.png` | `diff.png` | Live harness; verified `/diff` of the approved edit. |
| `cyberforge-sessions.png` | `sessions.png` | Live harness; genuine session browser and read-only restore. |
| `cyberforge-blocked.png` | `unsafe_rejection.png` | Live harness; unsafe compound side-effect request blocked with outside marker unchanged. |
| `cyberforge-cancelled.png` | `cancel.png` | Live harness; stream interrupted, marked unverified, no tools or approvals. |

The twelve PNGs under `docs/ui/screenshots/` are a separate pre-merge UI
fixture set produced by `docs/ui/demo.py` with a `SYNTHETIC DEMO` badge and no
engine/network access. They are not v0.2.0 live evidence; see
[docs/ui/SCREENSHOTS.md](ui/SCREENSHOTS.md).
