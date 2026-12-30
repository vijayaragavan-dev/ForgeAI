# CyberForge event and controller integration

This page describes how the CyberForge TUI satisfies the engine/UI contract
in `docs/UI_INTEGRATION.md`. It was authored against the v0.2.0 baseline
(`ae323e6`) and is verified on the combined integration merge `c3c6edf`. The
engine and shared interactive controller stay authoritative; `CyberUI` in
`src/forgeai/tui/adapter.py` is the complete adapter between the synchronous
controller callback surface and the Textual app.

## Contract surface

`forgeai.cli.run_interactive(ui, *, workspace=None, app_version=None)` calls
the same callbacks for `TerminalUI` and `CyberUI`. The table lists every
method on the required surface and how CyberForge implements it.

### State and lifecycle

| Callback | CyberUI implementation |
| --- | --- |
| `plain` | Class attribute `False`; CyberForge is never selected on a plain path (see routing in [ARCHITECTURE.md](ARCHITECTURE.md)). |
| `theme` | Current theme key, mirrored to `app.state.theme` and Textual's active theme. |
| `verbose` | Boolean; `set_verbose(enabled)` updates it and returns the new value. Tool activity expands/collapses to follow it. |
| `last_metrics` (property) | Last `format_metrics(report)` string, reset in `begin_task()`, set in `evidence()`. |
| `set_status_provider(provider)` | Stores the controller's `status_info()` callback; used when opening model/session views and for input state info. |
| `cancel()` / `cancelled()` | Thread-safe `threading.Event`; `cancelled()` is true when the event is set **or** the app's `closed` event is set. |
| `reset_cancel()` | Clears only the cancel event; called by the controller at turn boundaries and by `read(multiline=True)` before waiting for input. |
| `set_theme(name)` | Normalizes and resolves aliases; on success calls `app.apply_theme(key)` on the UI thread and returns `(True, "Theme: <Name> (this session).")`. Unknown names return `(False, theme_usage())`. Never writes config. |
| `theme_usage()` | Returns `Theme: <current>. Usage: /theme copper\|cyan\|violet\|mono\|contrast\|light.` for the shared controller's `/theme` usage message. |
| `set_workspace(path_or_none)` | Presentation hook only. Calls `workspace_facts()` (workspace name/root and safe `.git/HEAD` branch read), clears conversation/timeline/composer history when a welcome state already exists, resets session/plan/tool/task presentation state, returns to Ask, and refreshes chrome. Does not validate or switch the engine workspace itself. |

### Presentation, setup and informational views

| Callback | CyberUI implementation |
| --- | --- |
| `status_line(label, detail="")` | Ensures the setup/onboarding card exists in the timeline and appends a sanitized status line; never fabricates progress. |
| `onboarding(version, title, detail="")` | Updates the setup card header with sanitized version/title/detail. |
| `diagnostics(lines)` | Opens scrollable read-only `DiagnosticsDialog` (sanitized text; no shell). |
| `info(text)` / `success(text)` | Appends `NoticeCard` with `info` / `success` tone. |
| `error(text, hint=None)` | Records sanitized `(text, hint)` as `last_error` (using `actionable_hint` when no hint) and appends an error card. |
| `choose(title, options, *, intro="", allow_cancel=True)` | Opens `ChooseDialog` with normalized options exactly like classic `choose`; returns the chosen key or `None`. If the title is the model picker title, applies the research-only model policy below. |
| `confirm(question)` | Delegates to `approve(question)` so setup installation/download confirmations use the identical exact-`yes`, fail-closed gate. |
| `ask_path(prompt)` | Opens `PathInputDialog`; returns trimmed text or `""` on cancel/close/disconnect. |
| `welcome(info)` | Applies `StatusInfo` via `apply_info` and shows the welcome panel. |
| `status(info)` | Applies `StatusInfo` then opens scrollable `StatusDialog`. |
| `doctor(info, checks=None)` | Applies `StatusInfo` then opens `DoctorDialog` with local checks only. |
| `about(info=None)` | Opens `AboutDialog` (version/About facts; no network). |
| `help()` / `commands()` | Opens `HelpDialog` / `CommandsDialog` built from the shared command registry/help data. |
| `models(infos, current)` | Optional convenience not required by the controller; the model flow uses `pick_model`. |
| `pick_model(infos, current, *, show_list=True)` | Normalizes each `ModelInfo` with `events.model_fields`/`model_details`, marks research-only entries, and opens `ModelSelector`. Returns the selected model name or `None` on Esc/close/cancel. |
| `sessions(rows, workspace=None)` | Opens `SessionBrowser` over the supplied rows. The dialog itself performs no I/O; a chosen action is queued as a real slash command for the next `read(multiline=True)` (see below). |
| `session_summary(sid, summary, *, mode="", model="", status="", workspace="")` | Shows a read-only `SessionSummaryCard`, marks the session prior/restored, forces Ask mode and clears active session while preserving the restored id. |
| `diff(status, output)` | Opens read-only `DiffViewer` over sanitized status/output; never computes diffs or mutates files. |

### Task, stream, tools and evidence

| Callback | CyberUI implementation |
| --- | --- |
| `begin_task()` | Flushes any prior stream, clears `last_metrics`, marks busy/task active, starts the monotonic task clock, resets plan/tool presentation, refreshes chrome. |
| `user(task, mode="")` | Removes any welcome panel, marks conversation started, appends sanitized `UserMessage` with the mode. |
| `stream(chunk)` | Sanitizes the chunk, appends to a lock-protected buffer, and posts one flush request when the buffer transitions from empty to non-empty. Chunks are coalesced and flushed every `STREAM_FLUSH_SECONDS = 0.04` s. Empty/closed chunks are dropped. |
| `end_stream(cancelled=False)` | Flushes remaining chunks on the UI thread and finalizes the `StreamingMessage` as cancelled/partial if requested or if `cancelled()` is true. |
| `notify(message)` | Sanitizes; flushes the stream; classifies the text into a tool phase notice (`parse_phase_notice`), a completed tool notice (`parse_tool_notice`), fact-check plan steps (`plan_steps_from_text`), or a plain notice card with tone. |
| `state(state, reason="")` | Updates task state/reason, emits an inline activity note for `PLANNING`/`VERIFYING` transitions, tracks active shorthands and stops the task clock at terminal states, refreshes chrome. |
| `tool_event(phase, name, result=None)` | Updates or creates a `ToolActivity` row from real reported fields only; completed results set path/duration/exit/tests/checkpoint and sanitized output. Handles controller-shaped `ToolNotice` duplicates idempotently. |
| `edit_plan(steps)` | Rejects steps that cannot be displayed safely (sanitization changes any step) with an error and cancellation, returning the original steps. Otherwise opens `PlanDraftDialog`; returns edited steps or the original list on cancel. Grants no approval. |
| `approve(action)` | Mandatory exact consent gate; see below. |
| `evidence(report, *, general=False)` | Flushes the stream, stores real formatted metrics, transitions to `report.state`, and appends an `EvidenceCard` with the report's actual reason/plan/metrics. |
| `read(prompt, *, multiline=False, use_history=True)` | Non-multiline prompts use `ask_path(prompt)` (returns `""` on cancel). Multiline prompts reset cancel, return a queued session-browser command if one exists, otherwise ask the app for input (`request_input`) and wait for a submitted composer value. Raises `EOFError` if the app is closed. |

## Threading and message flow

```text
controller thread (run_interactive / engine)
    │  synchronous CyberUI callback
    ▼
CyberUI._call(callback, *args)
    │  Future + ControllerRequest(message)  ──post_message──▶  Textual UI thread
    │                                                             │
    │◀──────────── Future result / exception ────────────────────┘
    │  _wait polls result(timeout=0.1) and aborts with EOFError
    │  if app.closed is set
```

- **Only the controller produces domain events.** CyberForge never synthesizes
  engine events, tool results, mode changes or state transitions. Key-driven
  actions (`F3`/`F4`/`F5`) submit real slash commands through the composer
  queue instead of mutating model/mode/session state directly.
- **Ordering.** Every `_call` posts a `ControllerRequest`; Textual delivers
  them in FIFO order and `on_controller_request` runs callbacks serially on
  the UI thread (awaiting async callbacks such as stream finalization). Widget
  mutations therefore happen only on the Textual thread.
- **Streaming.** `stream()` is the one callback that does not block the
  controller per chunk: it buffers under a lock and schedules a timer. Because
  `_flush`, `end_stream`/`finish_stream`, `notify`, `tool_event`, `evidence`
  and `begin_task` all flush or serialize through the UI thread, text order is
  preserved and a task never starts or ends with stale buffered output.
- **Input.** `read(multiline=True)` asks `request_input()` on the UI thread,
  which creates a single `pending_read` `Future`. `submit_composer()` clears
  `pending_read`, marks the UI busy/not reading, enables/disables the editor,
  and resolves the Future once. Shortcuts submit commands with the same path
  while preserving any composer draft.
- **Shutdown.** `Ctrl+Q` and `on_unmount` set `app.closed` and `ui.cancel()`.
  The controller thread observes `closed` during any pending Future wait and
  raises `EOFError`; pending dialogs also resolve negatively on cancel/close.
  `run_cyberforge()` joins the non-daemon controller thread in its `finally`
  block. `on_controller_request` ignores requests posted after close; the
  waiting controller still wakes via `closed` rather than deadlocking.
- **Controller exit.** `_run_controller` catches `typer.Exit` (preserving code),
  `KeyboardInterrupt`/`EOFError` (cancels), `SystemExit`, and unexpected
  exceptions (reports only the exception type and a retry hint, no traceback
  or sensitive path/data). It posts `_controller_finished(code)`, which
  finalizes any stream and either pushes `ExitDialog` (non-zero code, real
  terminal) before exiting with the same code, or exits directly.

## Blocking dialogs and cancellation

`CyberUI._dialog` refuses to open a dialog once cancelled, returns `None` on
`EOFError`, and re-checks `cancelled()` after the dialog Future resolves — so a
`yes` typed just as cancellation or shutdown arrives is discarded.

`open_dialog()` on the app:

1. Resolves immediately with `None` if the adapter is already cancelled.
2. Instantiates the dialog. If an informational `CyberModal` is currently open,
   cancels it first so an engine request (especially an approval) cannot be
   hidden behind another overlay.
3. Sets `waiting_approval` for `ApprovalDialog` and refreshes chrome.
4. Pushes the screen with a resolve callback that clears `waiting_approval` and
   fulfills the dialog's single-use `Future`.

Every modal handles `Esc`/close via `action_cancel()` and resolves exactly one
result. `Ctrl+C` during a task sets cancel and dismisses any open modal with
its negative result; `Ctrl+Q`/window close/unmount sets `closed` and cancels
all pending work. `sessions()` queues an action only for the next `read()`
call; it does not execute storage work itself. The controller's session rows
and summary are display-only inputs.

## Approval contract

`CyberUI.approve(action)` is the single approval entry point for plans, file
writes/edits, commands, tests, undo, forget and setup downloads:

1. If already cancelled, return `False` without opening a dialog.
2. Flush any in-flight stream so the user can see the full preceding content.
3. Normalize `\r\n` to `\n` and refuse inputs that are empty/whitespace or
   whose sanitized form (`clean(review)`) differs from the exact text. The
   refusal emits `Action denied: the complete request cannot be displayed
   safely.` and returns `False`.
4. Parse the proposal with the classic `TerminalUI._parse_proposal` helper:
   - For `Plan:\n...`, require a `plan` proposal with non-empty, safely
     displayable steps; otherwise deny with `Plan denied: the steps are missing
     or unsafe to display.`
   - For `Runs with your privileges...`, require a `command` proposal with
     non-empty `argv`, `cwd` and `timeout`; otherwise deny with `Command
     denied: incomplete command, directory or timeout.`
5. If the proposal is a plan, append a `PlanCard` (informational only).
6. Open `ApprovalDialog(proposal)`. It shows the exact action kind/title, full
   details and path content/diff or command arguments, working directory,
   warnings and raw request text in a scrollable view. `Reject` has default
   focus; approval requires moving focus to the consent input and typing the
   exact lowercase text `yes` (paste/clipboard shortcuts fail closed; any other
   input including `1`, `Y E S`, `yes ` or Enter on an empty field rejects).
7. A `True` result is required; `accepted and not self.cancelled()` is
   returned. The resulting notice is `approved` or `rejected`.
8. Any exception in review, parsing, dialog creation/rendering or waiting is
   caught: `last_error` becomes `Approval failed (<Type>). Action denied.`,
   the cancel event is set and `False` is returned. No exception escapes into
   an implicit approval.

Consequences enforced by tests and by the shared controller:

- A plan approval grants **no** permission to subsequent edits, commands or
  tests; each action produces its own proposal and its own approval dialog.
- Stale hashes, protected paths, secret redaction and command validation remain
  the engine's responsibility before it ever asks for approval; the UI cannot
  bypass them and rejects any proposal it cannot display faithfully.
- `Ctrl+C`, `Esc`, `Ctrl+Q`, disconnect, window close or a typed-but-unsubmitted
  `yes` never approves and never mutates state.

## Session browser command queue

`sessions(rows, workspace)` opens the browser purely as a view. If it closes
with an action, `CyberUI` sets an internal `_queued` command:

| Browser action | Queued command | Validation |
| --- | --- | --- |
| Resume | `/resume <sid>` | `sid` must match `[A-Za-z0-9_-]+` |
| Forget | `/forget <sid>` | same id validation; controller still requires its own exact-`yes` approval |
| New task | `/clear` | — |
| Clear prior | `/clear` | — |
| Workspace | `/workspace` | — |

The next `read(multiline=True)` consumes `_queued` and returns it to the shared
controller exactly as if typed. `set_workspace()` clears any queued command.
Resume displays prior context read-only in Ask mode and never replays edits,
commands or approvals.

## Model policy

- `pick_model` treats listed `ModelInfo` entries as untrusted inputs and copies
  only reported fields (name, size, quantization, family, capabilities) plus
  derived display details.
- Entries matching `events.research_only(...)` (GPT-OSS family/name) are
  labeled research-only in the selector and cannot be chosen.
- `choose()` with the model-picker title also checks `can_select_model()`;
  selecting a research-only model returns `None` after an error notice.
- The TUI never downloads models, changes settings, or starts Ollama. Model
  selection remains a controller flow; `qwen3:1.7b` stays the production
  default and no GPT-OSS UI evaluation was performed.

## Read-only reuse and boundaries

CyberForge imports pure presentation/parsing helpers from `forgeai.ui` and
`forgeai.config.clean` (sanitization/secret redaction). It does not import or
call `Workspace`, `Registry`, `Store`, `LocalModel`, subprocess or network APIs
to perform engine work. The only filesystem inspection outside controller
events is `workspace_facts()` in `state.py`, which reads the safe `.git/HEAD`
text to show a branch name; change status comes solely from `/diff` and the
sidebar shows `not read by UI` until then.

This separation allowed the UI branch (base `4819d68`) to be combined with the
engine v0.2.0 work (`ae323e6`) without moving engine authority into the
renderer. The merge commit is `c3c6edf`; combined verification status, genuine
captures and remaining limitations are recorded in [UI_PROGRESS.md](UI_PROGRESS.md)
and [../UI_INTEGRATION.md](../UI_INTEGRATION.md). At merge time `main` was at
`ae323e6`; it was later fast-forwarded to `ebe5df6` and the v0.2.0
Experimental Preview prerelease was published on 2026-12-30.
