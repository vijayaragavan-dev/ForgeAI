# CyberForge testing and verification

All automated checks below are offline. They run in the dedicated Python 3.12
environment configured per PowerShell session:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:LOCALAPPDATA 'ForgeAI-UI\venv'
```

The engine was not modified on this branch; the full existing test suite plus
the new TUI and CLI-routing tests were run on the isolated
`feature/cyberforge-ui` tree.

## Final verification gates

| Gate | Command | Result |
| --- | --- | --- |
| Lock consistency | `uv lock --check --offline` | Passed: `Resolved 42 packages`, `Checked 1 package`. |
| Environment consistency | `uv pip check` | Passed: `All installed packages are compatible`. |
| Sync preview | `uv sync --locked --offline --dry-run` | Passed: 41 packages checked, `Would make no changes`. |
| Full offline tests + coverage | `uv run pytest -q --cov=forgeai --cov-fail-under=80` | **580 passed, 1 skipped, 1 warning in 139.23 s**; total coverage **85.38%** (required 80%). |
| Ruff lint | `uv run ruff check .` | Passed: `All checks passed!` |
| Ruff format | `uv run ruff format --check .` | Passed: `107 files already formatted`. |
| Temporary build | `uv build --offline --out-dir dist` in a temporary clean copy | Built `forgeai-0.1.1.tar.gz` (809,852 bytes) and `forgeai-0.1.1-py3-none-any.whl` (212,723 bytes). |
| Wheel contents | Zip inspection | 55 entries total, 31 under `forgeai/tui/`; `forgeai/tui/cyberforge.tcss`, `forgeai/tui/app.py` and `forgeai/THIRD_PARTY_NOTICES.md` present. |
| Wheel-target smoke | Install wheel into an isolated target dir with `uv pip install --target --no-deps --offline`, import with only that target first | `forgeai` imported from the target dir; CSS 6,453 bytes present; `forgeai.ui.TerminalUI` importable; headless packaged `CyberForgeApp` mounted `MainScreen` without error. |
| Headless layout audit (normal) | Local audit harness over demo scenes | `checked 114 scene/width combinations; failures=0` |
| Headless layout audit (ASCII) | Same with `FORGEAI_ASCII=1` | `checked 114 scene/width combinations; failures=0` |
| Protected v0.1.1 artifacts | SHA-256 + size of primary worktree `dist/` files | Unchanged; see table below. |

The skipped test is `tests/test_installer.py::test_inspect_payload_rejects_duplicates_symlinks_and_incomplete`
(a host-specific Windows case: "Windows zipfile normalizes backslash entry names
to slashes"). The single warning is the expected duplicate zip entry warning
from that same test. The first temporary build attempt used an incomplete copy
missing `THIRD_PARTY_NOTICES.md` and failed at Hatchling's forced-include check;
the build passed once the complete package input files were copied. No build
artifacts were written into the working repository.

### Protected primary artifacts

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `forgeai-0.1.1-py3-none-any.whl` | 126227 | `0fce6b7779557162c06b68a6ab6a48c3060cd6e20ddeafff4ad874423d789057` |
| `forgeai-0.1.1.tar.gz` | 702510 | `6316d08ed99aa0e89255456d1c33f19bc8a4ef943e8075661fff77e8649af338` |
| `ForgeAI-Setup-v0.1.1-windows-x64.exe` | 39735667 | `da054d5742ec88103c330eb6a7f7397910c67d38ee8c1a0c35f91e9c82b05c9f` |
| `dist/SHA256SUMS.txt` | 290 | `c394a32d0b9fc23f00cff278d0d4cb16f745c1093fc51602ecc7a95f3002e1b0` |

All four match the expected hashes recorded before UI work began.

## TUI test suite (`tests/test_tui.py`)

20 test functions, 26 collected tests with parametrization. All use offline
mocked controllers, disposable `tmp_path` workspaces and Textual's headless
`run_test` pilot; no live Ollama, subprocess work or network is needed.

| Test | What it verifies |
| --- | --- |
| `test_cold_start_at_40_columns` | Cold start at 40×22 renders the narrow welcome without overflow and keeps a usable composer. |
| `test_welcome_draft_breakpoints_and_keyboard` | Welcome content and quick starts; breakpoints at widths 130/100/80/60/40 map to full/compact/single/narrow with correct sidebar widths (34/26/none), hidden below 90, and header metadata fits; draft preservation across mode change, completion, resize; shortcut behavior. |
| `test_plan_does_not_approve_next_request` | A plan approval (`yes`) does not authorize the following `approve(...)`: Enter default, `1`, uppercase/extra keys and Esc/Ctrl+C all reject; only exact `yes` accepts the immediate request. |
| `test_close_with_unsubmitted_yes_releases_controller` | With `Ctrl+Q` or app disconnect/disconnect while `yes` is typed but Enter not pressed, the controller's pending approval resolves `False` and the worker is released. |
| `test_approval_rejects_bracketed_paste_and_clipboard_shortcut` | Bracketed paste and clipboard paste shortcuts cannot enter `yes`; approval stays disabled/rejects. |
| `test_real_controller_ask_resume_forget_and_workspace_reset` | Runs the real shared controller in a disposable repo with mocked `LocalModel.chat`/`catalog` and store: Ask turn, F4 mode switching, F5 resume read-only and cancelled `/forget` approval, `/clear`, F3 model pick, research-only GPT-OSS rejection, `/workspace none` reset and `/build` guard, `/theme high-contrast`, and `/exit`. |
| `test_recovery_and_read_only_overlays` | Onboarding/status lines and hidden composer while setup is active; recovery `ChooseDialog` selection; Escape on path input, installer-download `confirm` (same exact gate), plan draft and empty model selector returns safe negatives; diagnostics/status/about/commands/doctor overlays render reported checks; runtime error appears in the timeline. |
| `test_invalid_ui_even_without_a_tty` | Invalid `--ui` exits with code 2 before TTY checks. |
| `test_respects_plain_environment` | `NO_COLOR`, `TERM=dumb`, `FORGEAI_REDUCED_COLOR`, `FORGEAI_THEME=plain` and saved `color=False` route to classic. |
| `test_routing_checks_color_tty_and_missing_dependency` | `--no-color`, non-TTY, explicit classic, missing `textual` and plain environment all prevent Textual startup; eligible real-TTY path selects CyberForge. |
| `test_worker_terminal_check_unwraps_textual_stdout_capture` | In the controller worker, Textual's captured stdout (`isatty()==-1`, `fileno()==-1`) unwraps to real stdout TTY checks for both real-TTY values. |
| `test_cancel_stream_during_tool_activity` | `Ctrl+C` during streaming/tool activity sets cancel, preserves partial stream as interrupted/unverified, releases the controller and resets for the next turn. |
| `test_searchable_models_sessions_and_wide_diff` | Model selector search/details, session browser filter/actions queue real slash commands, wide diff viewer shows raw/split modes only at ≥160 columns. |
| `test_approval_review_all_lines_and_no_mutation_for_rejected_and_stale_writes` | Uses the real tools `Registry` in a disposable repo: plan approval is followed by two `write_file` proposals; the full 301-line content including `LAST LINE` is scrollable, Reject has default focus, Escape rejects the first, a concurrent edit makes the second stale and its `yes` approval fails, and the file remains the concurrent content. |
| `test_no_approval_for_unsafe_or_incomplete_preview` | Unsafe/unrenderable content (control sequences, private-key text), incomplete command payload and unsafe/empty plan steps all return `False` without opening an approval dialog. |
| `test_proposed_plan_evidence_and_safe_stream` | Plan card from numbered intent text; streamed Markdown with long code fence/link/ANSI escape is sanitized, link click is not opened, FAILED evidence shows reason/affected/acceptance/revisions and state, and the code fence fits at 48 columns. |
| `test_keyboard_scrollback_completion_and_themes` | Sets ASCII and reduced motion: verifies animation none and ASCII hero; timeline Home pauses follow and new output does not yank scroll; Ctrl+End resumes; slash completion via Tab; all six palette backgrounds apply through `apply_theme`; F2 toggles the sidebar at 120 columns. |
| `test_diff_navigation_includes_long_line_tails` | At 160 columns verifies the long-line tail is visible in unified and split views, `[`/`]`/arrows switch files, and `r` toggles the complete raw patch and back. |
| `test_controller_error_code_and_no_sensitive_trace` | A controller raising `typer.Exit(4)` preserves exit code 4 and its `last_error` text. |
| `test_research_label_and_plan_edit_are_not_permissions` | GPT-OSS/research-only model is labelled and rejected; plan draft editing is re-validated and grants no execution permission. |

## CLI regression suite (`tests/test_cli.py`)

26 tests (all passed in the full run) cover the classic interactive and
non-interactive CLI behavior preserved by the shared-controller refactor:
help/plan non-interactive paths, setup and private diagnostics, Ollama service
down, model details/details selection/cancel, sessions/commands/errors, build
approvals and undo, declined build, general chat without a project, workspace
switching and guards, startup errors/unavailable runtime, cancellation/EOF,
history errors, plain output, `NO_COLOR` invocation scoping and toolbar
metadata reuse. These tests passed on the refactored shared-controller
branch; new TUI routing and interface tests live in `tests/test_tui.py`.

## Layout audit

The headless audit (`audit_layout.py`, a local verification harness kept
outside the repository) drives the twelve demo scenes across widths
`40, 48, 60, 76, 80, 90, 100, 112, 120, 130, 160, 200` and appropriate row
counts. It asserts:

- the expected breakpoint class (`-narrow` <60, `-single` 60–89, `-compact`
  90–119, `-full` ≥120) is applied;
- header, timeline, composer dock, status bar and focused editor stay inside
  the viewport; editor width is at least `min(30, width - 4)`;
- sidebar is hidden below 90 columns and is exactly 26 columns (90–119) or 34
  columns (≥120) otherwise;
- header metadata cell length fits its widget; status bar does not overflow;
- dialogs fit the viewport, narrow dialogs (<60) use the full width, and split
  diff is never active below 160 columns;
- approval consent input stays on-screen.

All 114 combinations passed in normal Unicode mode and again with
`FORGEAI_ASCII=1`: **0 failures** in both runs. The audit also drove several
breakpoints on the 12 screenshots.

## Screenshots and manual verification

- 12 genuine PNG captures were taken from a Windows Terminal client running
  the real `CyberForgeApp` with `SYNTHETIC DEMO` fixtures; PNG dimensions and
  byte sizes match the capture logs, and logs recorded real-TTY routing. See
  [SCREENSHOTS.md](SCREENSHOTS.md).
- Responsive fixes identified visually (sidebar value wrapping, welcome hero
  fitting, composer hints) were re-verified by re-capturing screenshots and
  re-running the headless audit.
- Theme contrast ratios were computed from the final palette tokens with a
  local offline script ([THEMES.md](THEMES.md)).
- Performance was measured with `docs/ui/measure.py` on the formatted tree
  ([PERFORMANCE.md](PERFORMANCE.md)).

## Not run on this branch

These belong to the later integration/release gates in
`docs/UI_INTEGRATION.md` §7 and require explicit owner authorization:

- Live Ollama/model checks or `scripts/verify_environment.py` against real
  installed models through the combined engine; no live inference or model
  download was performed for this UI branch.
- `scripts/benchmark.py`, `scripts/evaluate.py` and
  `scripts/evaluate.py --variations` on a combined v0.2.0 engine + UI tree.
- Linux/macOS terminal verification, GPU-specific checks and formal
  screen-reader testing.
- Manual TTY verification of the combined branch after rebasing onto
  `ae323e6` (the branch remains isolated on base `4819d68`).
