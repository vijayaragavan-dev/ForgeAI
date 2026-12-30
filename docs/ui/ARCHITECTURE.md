# CyberForge architecture

This describes the integrated v0.2.0 CyberForge Edition release (merge
`c3c6edf`, combining engine `ae323e6` and UI `8a799ed`; published as an
Experimental Preview GitHub prerelease at `ebe5df6`). CyberForge is a presentation layer around the existing ForgeAI interactive
controller. It has no engine authority: it receives the same public UI
callbacks as `TerminalUI`, renders them honestly, and returns user input
through those callbacks. This page describes how the pieces fit; the exact
callback and threading contract is in
[EVENT_INTEGRATION.md](EVENT_INTEGRATION.md).

## Design invariants

1. **One controller.** `forgeai.cli.run_interactive(ui, *, workspace=None,
   app_version=None)` is the single interactive orchestration function for
   both classic `TerminalUI` and `CyberUI`. Command parsing, planning,
   approvals, model selection, sessions, history, checkpoints and storage all
   stay inside the existing engine/controller code.
2. **Observer UI.** The TUI never calls the engine, never starts a subprocess,
   never performs network I/O, never writes configuration, history or
   checkpoints, and never displays hidden chain-of-thought. All displayed
   model/tool/workspace/session facts come from controller callbacks, with one
   read-only exception: the sidebar may read the safe `.git/HEAD` file to show
   the current branch name. Change status comes only from `/diff`.
3. **No engine edits.** `agent.py`, `tools.py`, `changes.py`, `model.py`,
   `storage.py`, `startup.py`, `ui.py` and the engine-side of `cli.py` remain
   untouched in behavior. The TUI imports pure parsing/formatting helpers from
   `forgeai.ui` so classic and CyberForge agree on proposals and diffs.
4. **Classic preservation.** `TerminalUI`, non-interactive modes, `--no-color`,
   `NO_COLOR`, `TERM=dumb`, reduced-color, plain theme, non-TTY and Textual-less
   environments keep the classic path.
5. **Fail closed.** Every blocking modal resolves to a safe negative result on
   `Esc`, `Ctrl+C`, `Ctrl+Q`, window close, cancellation or disconnect.

## Module map

```text
src/forgeai/
├─ cli.py                     # routing (--ui / FORGEAI_UI / TTY check), shared
│                             # run_interactive controller, capture-aware TTY checks
└─ tui/
   ├─ __init__.py             # run_cyberforge(): app lifecycle + worker join
   ├─ app.py                  # CyberForgeApp: bindings, themes, modal queue,
   │                          # worker lifecycle, ControllerRequest dispatch
   ├─ adapter.py              # CyberUI: synchronous UI callback surface →
   │                          # ordered thread-safe messages, Futures, stream buffer
   ├─ events.py               # pure event/label helpers (state/phase/tool parsing,
   │                          # command catalog, mode labels, sanitization)
   ├─ state.py                # UIState presentation snapshot + safe git facts
   ├─ brand.py                # original hex/anvil emblem, ASCII fallback, wordmark
   ├─ cyberforge.tcss         # responsive layout, breakpoints, surfaces, dialogs
   ├─ themes/tokens.py        # six palettes, aliases, motion constants, Textual themes
   ├─ screens/main.py         # persistent shell: header, sidebar, timeline, composer, rail
   ├─ widgets/                # header, welcome, timeline, composer, cards, activity,
   │                          # sidebar, statusbar, shared Themed base
   └─ dialogs/                # approval, forms, model selector, palette, sessions,
                              # diff viewer/renderer, overlays; base modal
```

## Process and thread model

```text
main process
├─ Textual UI thread (asyncio event loop)
│  ├─ owns all widgets, timers, screens and modal stack
│  ├─ drains ControllerRequest messages (FIFO) posted by the adapter
│  └─ resolves blocking request Futures from modal dismiss/input callbacks
└─ non-daemon "ForgeAI controller" thread (started via call_after_refresh)
   ├─ runs run_interactive(CyberUI, workspace=…, app_version=…)
   ├─ calls blocking CyberUI callbacks
   ├─ waits on Futures with 0.1 s timeouts, aborting with EOFError when the
   │  app's closed Event is set
   └─ joined in run_cyberforge()'s finally block
```

- The UI thread never blocks on the controller. The controller thread may
  block waiting for the UI (modal answer, submitted prompt), but every wait
  observes `app.closed` and raises `EOFError` if the window disappears.
- All widget mutations happen on the Textual thread. `CyberUI._call` wraps a
  callback in a `ControllerRequest` message and waits for its single-use
  `Future`; `CyberForgeApp.on_controller_request` executes callbacks serially
  on the app queue, preserving controller call order.
- Dialog requests post `open_dialog`, push the modal on the UI thread, and
  return a `Future` resolved by the screen's dismiss callback. If the app is
  closed or cancelled before the dialog opens, the Future resolves immediately
  with `None`. An informational overlay already open is dismissed rather than
  allowed to obscure an engine request.
- Streaming chunks are appended to a lock-protected buffer and flushed to the
  active `StreamingMessage` at most once per `0.04 s` via a Textual timer;
  `end_stream` and any non-stream event flush remaining text first.
- Shutdown (`Ctrl+Q`, `on_unmount`, or controller exit) sets `closed`, cancels
  the controller's cancel Event, lets pending dialogs dismiss negatively and
  joins the worker.

## Routing and fallback

`cli.interactive()` chooses the UI:

```text
forgeai [--ui cyberforge|classic] [--no-color] [--workspace PATH]
  → load root settings (falls back to user settings on error)
  → _should_use_cyberforge(ui_plain, pre_settings, explicit=ui_mode)
      explicit classic                  → classic
      --no-color or settings.color=false → classic
      NO_COLOR / TERM=dumb /
      FORGEAI_REDUCED_COLOR /
      FORGEAI_THEME=plain              → classic
      not a real TTY                    → classic
      textual cannot be imported        → classic
      otherwise                         → run_cyberforge(...)
  → classic: TerminalUI(plain=ui_plain); run_interactive(...)
```

- Invalid explicit `--ui` values raise `Failure(..., 2)` before any TTY check.
- `FORGEAI_UI` is read when `--ui` is absent; invalid environment values are
  ignored rather than fatal.
- Textual's stdout capture reports `isatty() == -1`; `_stdio_is_tty()` unwraps
  `_PrintCapture` to `sys.__stdout__` so worker-thread TTY checks stay truthful.
- `run_cyberforge()` passes `app_version=__version__` (the integrated
  application reports `0.2.0` from package metadata; no hardcoded UI
  version).

## Presentation state

`UIState` holds presentation-only facts: status info, mode, model, runtime,
capabilities, workspace path/name/read-only git branch, session ids, context
budget, task state and timestamps, plan steps and recent tool events, size and
follow flag. It is never consulted by the engine.

Honesty rules enforced in widgets:

- Mode changes only on controller `mode_banner` / `session_header` / status
  events. The UI never switches mode locally to satisfy `F4`; it sends `/ask`,
  `/plan` or `/build`.
- Context shows the configured budget from `StatusInfo.context`; token usage
  is shown as `not reported` because the engine does not report it.
- Sidebar git branch comes from safe `.git/HEAD` inspection; change summary is
  `not read by UI` and `/diff` is the source of change detail.
- Task state labels (`Planning locally`, `Working locally`, `Waiting for
  approval`, `Verifying local evidence`, `Completed`, `Failed`, `Blocked`,
  `Cancelled`) mirror engine states; elapsed time uses a real monotonic clock
  started on `EXECUTING`/task begin and stopped on terminal states.
- Tool rows show only reported fields (status, path, exit code, tests passed,
  duration, checkpoint) and sanitized output; no invented verification.
- Errors and failures remain visible as cards or the exit dialog with the
  controller's exit code; exceptions at the boundary report only the exception
  type and a retry hint, never a traceback with paths or data.

## Brand and responsive composition

- Branding is original: a 7-row angular hex silhouette enclosing an anvil-like
  center and spark column, rendered from Unicode blocks with an ASCII fallback
  (`.---------` frame, `#######`/`=======`/`###`/`[###]` fill), plus
  `FORGEAI`, `CYBERFORGE`, tagline “Local intelligence. Your control.”,
  headline “What will you forge today?” and a compact `[F]`/`◆` header mark.
- `CyberForgeApp.HORIZONTAL_BREAKPOINTS` maps widths to Textual screen classes:
  `-narrow` (<60), `-single` (60–89), `-compact` (90–119), `-full` (≥120);
  vertical classes `-short` (<23 rows) and `-normal`.
- Layout by class:
  - `-full`: 34-column docked sidebar, two-column quick starts, full mode/hint
    rows, split diff offered at ≥160 columns.
  - `-compact`: 26-column docked sidebar (values wrap to 22 content cells),
    shortened chips/hints, header metadata constrained to its cell width.
  - `-single`: single column, sidebar hidden (F2 opens overlay), two-row
    header, one-column quick starts, dialogs 93% width.
  - `-narrow`: one-row compact header, no emblem hero when space is tight,
    single-column quick starts, near-full-width dialogs, composer 3 rows (2
    on short terminals), hint rail hidden, split diff hidden.
- Sidebar wraps long values (paths, branch names) inside its fixed width;
  header metadata measurement keeps the rendered cell length within its
  widget width. The welcome hero drops the emblem when the content area cannot
  fit emblem plus copy side by side.
- Resize preserves the composer draft, timeline content and follow state:
  `MainScreen` and the timeline mount once and are never rebuilt by resize;
  the timeline records follow state before resize and restores it after.
- Split diff is disabled below 160 columns (and on resize down); the raw patch
  toggle (`r`) always shows all files untruncated.

## Packaging and dependencies

- Runtime dependencies integrated for the UI:
  `textual>=8.2,<9`, which resolves to 8.2.8 in the 42-package `uv.lock` and
  installs MIT `linkify-it-py==2.2.3` and `mdit-py-plugins==0.8.0`. These
  additions were accepted for the v0.2.0 release; no unrelated upgrades
  were made. Their notices are included in source and frozen packages.
- Hatchling wheel target `packages = ["src/forgeai"]` includes the TUI Python
  modules and `cyberforge.tcss`; the sdist include list adds
  `src/forgeai/tui/**` and the reviewed documentation/screenshots.
- The frozen Windows application includes the TUI modules, stylesheet,
  Textual data/metadata, dependency licenses and private runtime
  (`python312.dll`). See [UI_PROGRESS.md](UI_PROGRESS.md) and
  [TESTING.md](TESTING.md) for current build and verification evidence.
- The classic UI and non-interactive entry points remain functional if the
  TUI modules are not imported; when `textual` is unavailable, routing falls
  back to classic. Plain, `NO_COLOR`, reduced-color and non-TTY conditions
  also route away from CyberForge.
