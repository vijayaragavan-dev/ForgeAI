# CyberForge UI progress

Status date: 2026-12-30. Branch: `feature/cyberforge-ui`, in a separate
isolated worktree. Branch base:
`4819d6874b20c48118c9f00f51e22d394ebfb897` (`Phase 22D: record verified live
GPT-OSS and paired Qwen3 results`, reports version `0.1.1`). Frozen engine
integration target: `main` at `ae323e6d133ecd973d8127ad275ec32480654697`
(Phase 24, v0.2.0 engine readiness and UI integration contract) in the
untouched primary worktree.

The branch is **not merged, rebased, pushed, tagged, released or published**.
No engine intelligence, planning, prompts, validation, storage, security or
classic CLI behavior was replaced. This file is the separate CyberForge
progress record under `docs/ui/`; shared `docs/PROGRESS.md` and
`docs/BENCHMARKS.md` were not edited.

## 1. Delivered on the branch

### Application and adapter

- `src/forgeai/tui/` — Textual application, screens, widgets, dialogs, themes
  and responsive stylesheet implementing the approved CyberForge design:
  - persistent header, 34/26-column sidebar (or F2 overlay below 90 columns),
    welcome hero with original angular hex/anvil emblem, tagline “Local
    intelligence. Your control.” and headline “What will you forge today?”,
    quick starts, persistent multiline composer, status/hint rail.
  - Ask/Plan/Build modes, conversation timeline, streamed Markdown with
    `open_links=False`, tool activity rows, plan cards, evidence cards,
    notices, scrollback with explicit follow pause/resume.
  - Models (searchable local selector with research-only labelling and
    blocking), sessions (read-only browser whose actions queue real slash
    commands), plan draft editor, diff viewer (unified/raw/file navigation;
    split only ≥160 columns), command palette backed by the real registry,
    help/commands/status/about/doctor/diagnostics/sidebar overlays, recovery
    choice, path input and exit dialog.
  - Approval dialog shared with `confirm`: full scrollable proposal
    (action, path/diff or command arguments, working directory, warnings, raw
    request), Reject focused by default, exact lowercase `yes` required,
    paste/clipboard blocked, fail-closed on unsafe/unrenderable/incomplete
    input, cancellation, close, disconnect or controller error. Plan approval
    grants no later permission.
  - Six themes (Copper default, Midnight Cyan, Obsidian Violet, Monochrome,
    High Contrast, Light) with legacy aliases, session-only `/theme`, measured
    contrast, color-independent labels/symbols, ASCII fallback, reduced-motion
    support and classic fallback on plain/no-color/non-TTY/missing-Textual
    paths.
- `src/forgeai/cli.py` — shared `run_interactive(ui, *, workspace=None,
  app_version=None)` controller for classic `TerminalUI` and `CyberUI`;
  `--ui cyberforge|classic`, `FORGEAI_UI`, `_ui_mode`,
  `_tui_environment_allows`, `_should_use_cyberforge`, `_real_tty`,
  capture-aware `_stdio_is_tty`, optional `set_workspace`/`theme_usage` hooks.
  Invalid explicit `--ui` exits 2. Classic path remains the fallback for
  `--no-color`, `NO_COLOR`, `TERM=dumb`, `FORGEAI_REDUCED_COLOR`,
  `FORGEAI_THEME=plain`, saved `color=false`, non-TTY stdio or unavailable
  `textual`.
- `pyproject.toml` / `uv.lock` — proposed runtime dependency
  `textual>=8.2,<9` (resolved 8.2.8 with MIT `linkify-it-py==2.2.3` and
  `mdit-py-plugins==0.8.0`), Hatchling sdist inclusion of `src/forgeai/tui/**`;
  wheel packaging includes all TUI modules and `cyberforge.tcss` plus the
  existing notices file.

### Tests, fixtures and documentation

- `tests/test_tui.py` — 20 test functions (26 collected tests) covering cold
  start/narrow layout, welcome/draft/breakpoints/keyboard, approval safety and
  plan-vs-next separation, paste/clipboard rejection, close/disconnect with
  unsubmitted `yes`, real shared-controller Ask/mode/session/model/workspace/
  theme flows, recovery/overlays, invalid `--ui`, plain environments, TTY/
  color/missing-dependency routing, Textual stdout-capture unwrap,
  cancellation during stream/tool activity, model/session/wide diff flows,
  full approval review without mutation (reject + stale hash), unsafe previews,
  sanitized plan/evidence/stream, follow mode, themes/ASCII/reduced motion,
  diff navigation/long tails, exit code preservation and research-only label/
  plan-edit boundaries.
- `docs/ui/CYBERFORGE_DESIGN.md` — approved design contract plus related-doc
  index, with the threading description aligned to the final implementation.
- `docs/ui/ARCHITECTURE.md`, `EVENT_INTEGRATION.md`, `THEMES.md`,
  `KEYBOARD.md`, `ACCESSIBILITY.md`, `SCREENSHOTS.md`, `PERFORMANCE.md`,
  `TESTING.md` — architecture, callback contract, palettes/contrast, keys,
  accessibility, screenshot provenance, measurements and verification.
- `docs/ui/demo.py` — offline synthetic scene controller (no engine/network/
  file writes) used for captures. `docs/ui/measure.py` — synthetic performance
  harness.
- `docs/ui/screenshots/` — 12 genuine Windows Terminal PNG captures from the
  real app with `SYNTHETIC DEMO` labelling and no private paths, usernames or
  credentials.

## 2. Final verification results (this branch)

Run in the dedicated project environment on the final tree (see the
environment setup commands in [TESTING.md](TESTING.md)):

| Check | Result |
| --- | --- |
| `uv lock --check --offline` | Passed (42 packages resolved; 1 checked). |
| `uv pip check` | Passed (all installed packages compatible). |
| `uv sync --locked --offline --dry-run` | 41 packages checked, no changes would be made. |
| Full offline pytest with coverage (`--cov=forgeai --cov-fail-under=80`) | **580 passed, 1 skipped, 1 warning in 139.23 s; 85.38% coverage** (threshold 80%). Skip: Windows zipfile backslash-normalization test in `tests/test_installer.py`; warning is the expected duplicate zip entry warning in that test. |
| `ruff check .` | Passed. |
| `ruff format --check .` | Passed (107 files already formatted). |
| Temporary `uv build --offline` in clean copy | Built `forgeai-0.1.1.tar.gz` (809,852 bytes) and `forgeai-0.1.1-py3-none-any.whl` (212,723 bytes). |
| Wheel contents + isolated target install/smoke | 55 wheel entries, 31 under `forgeai/tui/`; `cyberforge.tcss` (6,453 bytes), `app.py` and `THIRD_PARTY_NOTICES.md` present. Imported from target dir, `TerminalUI` importable, headless packaged `CyberForgeApp` mounted `MainScreen` without error. |
| Headless layout audit (normal and `AUDIT_ASCII=1`) | 114 scene/width combinations each, **0 failures** in both runs (widths 40–200; breakpoints, bounds, sidebar widths, header/status overflow, dialog bounds and split-diff guard). |
| Genuine Windows Terminal captures | 12 PNGs; sizes/dimensions matched capture logs that recorded real-TTY routing and the expected mounted screen. |
| Protected v0.1.1 artifacts in primary `dist/` | Unchanged sizes and SHA-256 for wheel, sdist, Windows setup exe and `SHA256SUMS.txt` (hashes in [TESTING.md](TESTING.md)). |

Performance (synthetic, `docs/ui/measure.py`, one Windows machine, headless
`run_test` 130×34): startup 1652.13 ms; idle working set 57.05 MiB at 0.31% of
one core; 1000 stream chunks enqueued in 3.39 ms; submit-to-first-stream
203.54 ms; cancel observed 0.49 ms / cancel-to-idle 97.97 ms; 200 history
events 1575.74 ms at 67.66 MiB; resizes 302–438 ms; 1000-line diff 1339.05 ms
at 85.64 MiB. Details and variance caveats are in
[PERFORMANCE.md](PERFORMANCE.md).

## 3. Compatibility with the frozen v0.2.0 engine (`ae323e6`)

The branch was developed against the frozen contract
`docs/UI_INTEGRATION.md` on `main` @ `ae323e6` without merging or copying
engine changes:

- `run_interactive(ui, *, workspace=None, app_version=None)` is the single
  controller entry point; `CyberUI` implements the full required callback
  surface, the optional `set_workspace`/`theme_usage` hooks and uses
  `forgeai.__version__` (branch reports `0.1.1`; no hardcoded `0.2.0`).
- Engine files changed between the branch base `4819d68` and `ae323e6` were
  only `agent.py`, `changes.py`, `task.py` and `tools.py`, plus version
  metadata and setup User-Agent strings per the contract. Classic `ui.py`,
  `startup.py`, `storage.py`, `model.py`, `config.py`, `context.py` and
  `workspace.py` were unchanged. The branch did not modify any engine
  internals; it adapts only `cli.py` and adds `tui/`.
- The classic CLI/UI and non-interactive paths run through the same refactored
  controller and all existing offline tests passed (580 total).
- **Not yet verified on a combined tree.** No rebase, merge, combined-engine
  test run, live Ollama check or manual combined-branch TTY session was
  performed; those remain integration gates requiring owner authorization.

## 4. Dependencies and decisions requiring owner acceptance

- Accepting `textual>=8.2,<9` (and lock entries `linkify-it-py==2.2.3`,
  `mdit-py-plugins==0.8.0`) into the main runtime dependency set requires
  explicit owner approval per `docs/UI_INTEGRATION.md` §1. The classic
  fallback when Textual is absent or disabled is covered by tests.
- The branch remains on base `4819d68`; rebasing/integrating onto `ae323e6`
  needs separate authorization. No merge, push, tag, release, PyPI publication,
  installer/release artifact rebuild, model download, paid service, new phase
  or architecture rewrite was performed.

## 5. Limitations and unverified areas

- Combined v0.2.0 engine + UI tree is untested; all UI testing used the
  branch's engine snapshot and mocked/available local code.
- No live model inference, live evaluation, benchmark, model download or
  GPT-OSS UI evaluation was run for this branch; `qwen3:1.7b` remains the
  production default and GPT-OSS remains research-only/blocked in the UI.
- Screenshots are synthetic Windows Terminal captures only;
  Linux/macOS/high-DPI/remote terminals were not verified.
- Layout was audited at widths 40–200 headlessly and visually at selected
  widths; real terminal font/emoji/color remapping can differ.
- Performance numbers are single-machine, headless, synthetic, with run-to-run
  variance; the timeline is not virtualized, so very long histories accumulate
  widgets/memory, and large multi-file diffs are not profiled.
- Accessibility verification is engineering-level (contrast computed from
  tokens, keyboard flows, ASCII/reduced-motion, layout audit); no formal WCAG
  audit or screen-reader testing was performed.
- AgentMemory: save/checkpoint calls were attempted through the configured MCP
  tool, but the local server at `http://localhost:3111` did not confirm saves
  and recall/audit returned no entries. Checkpoints were also written to a
  local fallback record the server does not read; do not assume server-side
  AgentMemory persistence until the server is available and reconfirmed.

## 6. Phase 23 integration and release gates (from `docs/UI_INTEGRATION.md` §7)

All items below are **pending** and require explicit owner authorization
before integration/release:

1. **Combined-tree gates:** run `uv sync --locked`, `uv lock --check`,
   `uv pip check`, `pytest -q --cov=forgeai --cov-fail-under=80`, Ruff
   lint/format, `scripts/benchmark.py`, `scripts/evaluate.py`,
   `scripts/evaluate.py --variations`, a temporary package build and
   wheel-target smoke, and protected artifact hash checks on the combined
   tree.
2. **UI integration tests on the combined tree:** full callback surface,
   thread-safe event delivery, blocking-dialog resolution on Escape/Ctrl+C/
   close, default rejection, plan-vs-action approval separation, workspace
   switch clearing state, model-picker cancellation, session resume/forget
   rules, plain/NO_COLOR/non-TTY fallback, invalid `--ui`, and CLI/startup/
   recovery flows; widths 40, 60, 80, 100 and 120 with ASCII and Unicode
   fallbacks. (This branch has its own equivalents in `tests/test_tui.py` and
   the headless audit, but they must be re-run against the combined engine.)
3. **Security regressions:** unsafe path/operation rejection, prompt-injection
   contexts, denied writes/commands leaving no side effects, stale-hash
   rejection, cancellation recovery, secret-free diagnostics and local-only
   inference.
4. **Manual/live verification:** Windows TTY verification of both CyberForge
   and classic paths; selected local live checks with cloud-disabled Ollama.
   Record GPU, Linux and macOS live coverage as unverified until tested.
5. **Stop before publication:** no commits on protected branches, pushes,
   tags, GitHub releases, PyPI publication, paid services or public
   announcements without explicit owner authorization.

## 7. Branch-readiness verdict

- **Implementation and documentation:** complete for the approved scope on
  this isolated branch.
- **Offline verification:** complete on this branch with the results above;
  no failing gates.
- **Engine `ae323e6` combination:** not yet performed; the branch is designed
  against the frozen contract but must pass the combined-tree Phase 23 gates
  and owner dependency approval before integration.
- **Release/publication readiness:** not ready and not authorized; nothing
  was merged, pushed, tagged, rebuilt or published.
