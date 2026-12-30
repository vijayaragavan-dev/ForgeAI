# CyberForge testing and verification

This page covers the integrated v0.2.0 CyberForge Edition release (merge
`c3c6edf`, published as an Experimental Preview GitHub prerelease at commit
`ebe5df6`). The pre-merge branch results are preserved at the end as a
historical record.

All automated checks below are offline unless explicitly marked as bounded
local live checks. They run in the dedicated Python 3.12 environment configured
per PowerShell session (Never create a second environment):

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:LOCALAPPDATA 'ForgeAI\venv'
```

## Combined verification gates

Windows 11 x64, CPython 3.12.16, 42-package lock:

| Gate | Command | Result |
| --- | --- | --- |
| Lock consistency | `uv lock --check --offline` | Passed: 42 packages resolved, 1 checked. |
| Environment consistency | `uv sync --locked --offline`, `uv pip check` | Passed; 41 installed packages compatible. |
| Full offline tests + coverage | `uv run --locked pytest -q --cov=forgeai --cov-fail-under=80` | **616 passed, 1 skipped, 1 warning in 195.58 s**; **85.60%** coverage (required 80%). |
| Separate offline research tests | `uv run --locked python -m pytest -q research/kaggle` | **62 passed**. |
| Ruff lint | `uv run --locked ruff check .` | Passed. |
| Ruff format | `uv run --locked ruff format --check .` | Passed; 111 files formatted. |
| Scripted benchmark | `uv run --locked python scripts/benchmark.py` | **7/7**. |
| Scripted fixed evaluation | `uv run --locked python scripts/evaluate.py` | **20/20**, 156/156 assertions, 19/19 valid tool calls, 41 model calls, zero unnecessary calls/retries/security violations, one repair revision, one policy rejection, **19.608 s**. |
| Separate scripted variations | `uv run --locked python scripts/evaluate.py --variations` | **4/4** (`sequence`, `signed`, `context`, `prerequisite`); excluded from fixed-suite totals. |
| Temporary combined build + strict verifier | `uv build --offline` + `scripts/verify_release.py --directory` | Passed with 40 locked dependencies: archive content, isolated wheel origin, TUI import, `cyberforge.tcss`, console launcher, help, config and non-TTY denial. |
| Frozen Windows package | `scripts/build_windows_installer.py` + `verify_release.py --windows-installer` | Installer **about 41.4 MB**; 128 payload files / about 51 MB uncompressed; CSS, `python312.dll`, Textual data and license notices present; payload ZIP integrity and byte match with frozen app passed. Final archives are rebuilt from the release commit and verified before handoff. |
| Protected v0.1.1 artifacts | SHA-256 + size of primary worktree `dist/` files | Unchanged; see table below. |

The skipped test is
`tests/test_installer.py::test_inspect_payload_rejects_duplicates_symlinks_and_incomplete`
(a host-specific Windows case: “Windows zipfile normalizes backslash entry
names to slashes”). The single warning is the expected duplicate ZIP entry
warning from that same test.

### Protected primary artifacts

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `forgeai-0.1.1-py3-none-any.whl` | 126227 | `0fce6b7779557162c06b68a6ab6a48c3060cd6e20ddeafff4ad874423d789057` |
| `forgeai-0.1.1.tar.gz` | 702510 | `6316d08ed99aa0e89255456d1c33f19bc8a4ef943e8075661fff77e8649af338` |
| `ForgeAI-Setup-v0.1.1-windows-x64.exe` | 39735667 | `da054d5742ec88103c330eb6a7f7397910c67d38ee8c1a0c35f91e9c82b05c9f` |
| `dist/SHA256SUMS.txt` | 290 | `c394a32d0b9fc23f00cff278d0d4cb16f745c1093fc51602ecc7a95f3002e1b0` |

All four match the hashes recorded before UI work began.

## TUI test suite (`tests/test_tui.py`)

20 test functions, 26 collected tests with parametrization, all part of the
combined suite. They use offline mocked controllers, disposable `tmp_path`
workspaces and Textual's headless `run_test` pilot; no live Ollama, subprocess
work or network is needed.

| Test | What it verifies |
| --- | --- |
| `test_cold_start_at_40_columns` | Cold start at 40×22 renders the narrow welcome without overflow and keeps a usable composer. |
| `test_welcome_draft_breakpoints_and_keyboard` | Welcome content and quick starts; breakpoints at widths 130/100/80/60/40 map to full/compact/single/narrow with correct sidebar widths (34/26/none), hidden below 90, and header metadata fits; draft preservation across mode change, completion, resize; shortcut behavior. |
| `test_plan_does_not_approve_next_request` | A plan approval (`yes`) does not authorize the following `approve(...)`: Enter default, `1`, uppercase/extra keys and Esc/Ctrl+C all reject; only exact `yes` accepts the immediate request. |
| `test_close_with_unsubmitted_yes_releases_controller` | With `Ctrl+Q` or app disconnect while `yes` is typed but Enter not pressed, the controller's pending approval resolves `False` and the worker is released. |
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

26 tests (all passed in the combined full run) cover the classic interactive
and non-interactive CLI behavior preserved by the shared-controller refactor:
help/plan non-interactive paths, setup and private diagnostics, Ollama service
down, model details/details selection/cancel, sessions/commands/errors, build
approvals and undo, declined build, general chat without a project, workspace
switching and guards, startup errors/unavailable runtime, cancellation/EOF,
history errors, plain output, `NO_COLOR` invocation scoping and toolbar
metadata reuse. New TUI routing and interface tests live in `tests/test_tui.py`.

## Real terminal and live verification

- **Frozen executable terminal matrix:** default CyberForge started and exited
  cleanly at real 40, 60, 80, 100 and 120 columns (40 in dedicated `conhost.exe`
  consoles because Windows Terminal enforces a 46-column minimum); ASCII at all
  five; classic `--ui classic` with startup/`/status`/`/exit` at all five;
  reduced color at all five; plain at 100; `NO_COLOR` at 60. Offline recovery
  at 100 with Ollama stopped exited 0 on Escape without writing `setup.json`;
  declining the default model download on Enter left inventory unchanged.
- **Frozen packaged app chat:** a real local `qwen3:1.7b` answer at 120 columns
  returned 3 in 16.4 s with tools/workspace disabled and a clean exit.
- **Bounded live harness:** real shared controller and `CyberForgeApp` with
  real `qwen3:1.7b` in disposable synthetic workspaces and isolated state
  verified Build approvals/edit/tests/diff at 120, general chat/model picker/
  multiline/streaming/cancel at 120, repository explanation/plan/session
  browser/workspace reset at 100, unsafe rejection at 100 and missing/cancelled
  model handling at 80. Details and timings are in
  [BENCHMARKS.md](../BENCHMARKS.md) and
  [UI_INTEGRATION.md](../UI_INTEGRATION.md#8-verification-and-packaging-evidence-2026-12-30).
- **Installer and lifecycle:** genuine unsigned v0.2.0 preflight rendered on
  Windows 11 (`NotSigned`) and closed without installing. A private
  simulated-Windows-backend check passed v0.1.1 install (101 paths), v0.2.0
  upgrade/repair/fresh install (128 paths) and removal with minimal-PATH
  launcher version checks and preserved history, recent-project, workspace and
  model sentinels. The simulation is not genuine OS installation evidence.

## Layout audit (pre-merge record)

The headless audit (`audit_layout.py`, a local verification harness kept
outside the repository) drove the twelve synthetic demo scenes across widths
`40, 48, 60, 76, 80, 90, 100, 112, 120, 130, 160, 200` and appropriate row
counts. On the pre-merge UI branch it asserted breakpoint classes, viewport
bounds, sidebar widths/visibility, header/status fit, dialog bounds, split-diff
guard and approval input visibility; **114 combinations passed in Unicode and
ASCII modes, 0 failures**. It was not rerun as a standalone script in the
combined pass; combined `tests/test_tui.py` and real terminal checks cover the
integrated layout.

## Screenshots and provenance

- 17 reviewed genuine integrated v0.2.0 captures were added under
  `docs/screenshots/`: six frozen-app, one masked installer preflight and ten
  live-harness captures (using real local inference through the shared
  controller and real app). See
  [UI_INTEGRATION.md §9](../UI_INTEGRATION.md#9-genuine-v020-captures).
- All 28 tracked PNGs (17 new plus 11 historical v0.1.x) pass the release
  verifier's private-data scan.
- 12 pre-merge synthetic fixture PNGs remain under `docs/ui/screenshots/` with
  `SYNTHETIC DEMO` badges; they are not live evidence. See
  [SCREENSHOTS.md](SCREENSHOTS.md).

## Not run / pending

- Genuine clean Windows x64 interactive acceptance with no preinstalled
  ForgeAI, Python, uv, Ollama or weights and one consented fresh
  `qwen3:1.7b` pull. This is the mandatory release blocker.
- Hosted CI passed all four jobs (Ubuntu, macOS, Windows, Windows
  installer/release verification) on PR #1 and is re-run on the final branch
  tip. Linux/macOS live terminal/Ollama checks and GPU-specific checks remain
  unverified.
- A new full 20-case live evaluation on this integrated revision; earlier
  full live results and Qwen3 limitations remain in
  [BENCHMARKS.md](../BENCHMARKS.md).
- Formal WCAG audit, screen-reader testing (NVDA, JAWS, VoiceOver, Orca), and
  manual accessibility testing with users.
- Publication, merge to `main`, tag, release or main fast-forward.

## Historical pre-merge branch record

The isolated `feature/cyberforge-ui` branch (`8a799ed`, base `4819d68`) ran
against its branch engine snapshot and recorded: 42 packages resolved, 41
installed compatible, **580 passed, 1 skipped, 85.38% coverage in 139.23 s**,
Ruff lint/format clean (107 files), a temporary build producing
`forgeai-0.1.1.tar.gz` (809,852 bytes) and
`forgeai-0.1.1-py3-none-any.whl` (212,723 bytes), 55 wheel entries with 31
under `forgeai/tui/` and `cyberforge.tcss` (6,453 bytes), isolated-target
import/mount smoke, 114-combination Unicode+ASCII layout audits, 12 synthetic
demo PNGs, synthetic performance measurements, and unchanged protected v0.1.1
artifacts. The combined results above supersede that branch's test/build
totals.
