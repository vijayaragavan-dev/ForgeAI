# Engine / CyberForge UI integration contract

Status: **v0.2.0 CyberForge Edition, experimental integration candidate**
(2026-12-30). `forgeai.tui.run_cyberforge` starts the Textual application.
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

## 6. v0.2.0 compatibility snapshot

- The common base is `4819d68`. Integration combines engine `ae323e6`
  with UI implementation `404eacc` and documentation at `8a799ed`.
  The CLI refactor preserves the engine's agent, task, changes and tools
  modules. No model, storage or permission logic moved into the renderer.
- v0.2.0 bumped version metadata to `0.2.0` in `pyproject.toml`,
  `src/forgeai/__init__.py` and `uv.lock`, and setup User-Agent strings to
  `ForgeAI-Setup/0.2.0`. No runtime dependency, protocol schema, approval,
  storage or security gate changed for the version bump.
- Stage v0.2.0 artifacts separately from the protected v0.1.1 set.
  Integration is local; publication needs separate authorization.

## 7. Integration and release gates

Before merging or releasing a UI integration:

1. Run the full offline engine gates on the combined tree: `uv sync --locked`,
   `uv lock --check`, `uv pip check`, `pytest -q --cov=forgeai
   --cov-fail-under=80`, Ruff lint/format, `scripts/benchmark.py`,
   `scripts/evaluate.py`, `scripts/evaluate.py --variations`, a temporary
   package build and wheel-target smoke, and protected artifact hash checks.
2. Add UI tests for the full required callback surface, thread-safe event
   delivery, blocking-dialog resolution on Escape/Ctrl+C/close, default
   rejection, plan-vs-action approval separation, workspace switch clearing
   state, model-picker cancellation, session resume/forget rules, plain/
   NO_COLOR/non-TTY fallback, invalid `--ui`, and CLI/startup/recovery flows.
   Exercise widths 40, 60, 80, 100 and 120 columns with ASCII and Unicode
   fallbacks.
3. Re-run security regressions: unsafe path/operation rejection, prompt
   injection contexts, denied writes/commands leaving no side effects, stale
   hash rejection, cancellation recovery, secret-free diagnostics and
   local-only inference.
4. Complete manual Windows TTY verification of both CyberForge and classic
   paths and repeat selected local live checks with cloud-disabled Ollama.
   Record GPU, Linux and macOS live coverage as unverified until tested.
5. Stop before commits on protected branches, pushes, tags, GitHub releases,
   PyPI publication, paid services or public announcements without explicit
   owner authorization.
