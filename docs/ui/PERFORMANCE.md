# CyberForge performance

Performance was measured with `docs/ui/measure.py`, a synthetic in-process
harness that drives the real `CyberForgeApp` through `app.run_test(size=(130,
34))`. It uses synthetic public events only: no Ollama inference, no model
weights, no shell commands, no network and no workspace writes. Numbers are
local measurements from one Windows machine, not vendor guarantees or
cross-platform claims.

## What the harness measures

| Metric | How it is measured |
| --- | --- |
| Startup | `perf_counter()` from the start of `measure()` (interpreter already running) through imports of `CyberForgeApp`/dialogs and first mount until the controller enters `read()`: effectively import + Textual app mount + first frame. |
| Idle memory | Windows `GetProcessMemoryInfo` working set of the current process once idle at the prompt. |
| Idle CPU | `time.process_time()` delta over a 5-second `asyncio.sleep(5)` divided by wall time, as a percentage of one core. |
| Enqueue 1000 chunks | Controller-thread time to call `ui.stream("word ")` 1000 times (lock-protected buffer + one posted flush request). |
| Submit-to-stream | Wall time from `submit_composer("stream")` to the first streamed text appearing (`app.state.stream_active`), including the 0.04 s flush timer and render scheduling. |
| Cancel observed | Latency from `app.action_cancel()` until the synthetic controller loop notices `ui.cancelled()`. |
| Cancel-to-idle | Total time from `Ctrl+C` action until the composer is reading again (`app.state.reading`), including stream finalization and state reset. |
| 200 history events | Time to deliver 200 `ui.info(...)` notices until the controller asks for input again, and working set afterwards. |
| Resizes | Wall time for `pilot.resize_terminal(width, 28)` + `pause()` at widths 100, 76, 48 and 130. |
| 1000-line diff | Time from `submit_composer("diff")` until `DiffViewer` is mounted, and working set afterwards; asserts the last line (`value_999`) is rendered. |

The harness also asserts the 1000 streamed chunks reconstruct to exactly
`"word " * 1000`, that all 200 notices exist, and that the controller thread
joins within 2 seconds after quit.

## Measured run (pre-merge UI branch, formatted tree)

These synthetic-harness numbers were recorded on the pre-merge
`feature/cyberforge-ui` branch on this Windows machine, Python 3.12, Textual
8.2.8, using `uv run python docs/ui/measure.py`. Fresh-process startup medians
for the integrated frozen/CLI/combined-UI entry points are reported separately
in [../BENCHMARKS.md](../BENCHMARKS.md); they measure different scopes and are
not directly comparable.

| Metric | Result |
| --- | --- |
| Startup (imports + mount to first prompt) | **1652.13 ms** |
| Idle working set | **57.05 MiB** |
| Idle CPU (5 s average) | **0.31%** of one core |
| Enqueue 1000 stream chunks | **3.39 ms** |
| Submit-to-stream (first text visible) | **203.54 ms** |
| Cancel observed by controller | **0.49 ms** |
| Cancel-to-idle (composer ready again) | **97.97 ms** |
| 200 history events | **1575.74 ms** (≈ 7.9 ms/event) |
| Working set after 200 history events | **67.66 MiB** |
| Resize 100 → 76 → 48 → 130 cols (height 28) | **315.81 / 420.75 / 302.22 / 437.67 ms** |
| 1000-line `DiffViewer` open | **1339.05 ms** |
| Working set after diff viewer | **85.64 MiB** |

An earlier run on the same tree before final formatting gave: startup
1590.38 ms, idle 57.03 MiB at 0.0% core, enqueue 2.92 ms, submit-to-stream
130.3 ms, cancel observed 1.9 ms / cancel-to-idle 113.67 ms, 200 history
events 1603.77 ms at 67.86 MiB, and 1000-line diff 1320.56 ms at 86.17 MiB.
Startup, submit-to-stream and cancellation varied noticeably between runs;
memory stayed within about 1 MiB and event/diff timings within roughly 5%.

## Interpretation

- **Startup (~1.6 s)** is dominated by importing Textual/Rich/Markdown and
  mounting the initial screen. It is a UI-only measurement with the Python
  interpreter already running; real CLI startup adds interpreter, Typer and
  config/Ollama discovery time. It is acceptable for a local interactive
  session but is not instant. Classic `TerminalUI` remains the fallback for
  constrained environments.
- **Idle footprint (~57 MiB)** is the process working set with the synthetic
  prompt open, including Python, Textual, Rich and Markdown. Idle CPU was near
  zero (0.0–0.3% of one core) because no animated spinner or background timer
  runs unless a task is active (the 0.5 s elapsed timer only runs during an
  active task).
- **Streaming** enqueue is effectively free (1000 chunks in ~3 ms on the
  controller thread); the first visible text latency (~130–200 ms) is mostly
  the 40 ms coalescing timer plus Textual message/frame scheduling under the
  test driver. Batching keeps widget updates bounded instead of re-rendering
  per chunk.
- **Cancellation** reaches the controller in under 2 ms and returns the UI to
  an idle prompt in ~100 ms by discarding final buffered output, marking the
  partial message as interrupted/unverified, and resetting state.
- **History** costs ~1.6 s and ~10 MiB for 200 rich notice cards on top of the
  baseline. This is the slowest interactive path measured; the timeline is
  not virtualized, so very long sessions will accumulate widgets and memory.
  Normal task histories are far smaller than 200 full cards.
- **Resize** reflows the responsive layout in roughly 0.3–0.45 s per step
  under the test driver. The composer draft, timeline content and follow
  state are preserved; the measurement includes the driver's pause and full
  reflow, not just a CSS class toggle.
- **Large diffs** (one file, 1000 added lines) open in ~1.3 s and add ~18 MiB
  for syntax-highlighted rendering. Long lines and tails were verified by
  logic tests; very large multi-file patches are not virtualized.

## Limitations and unmeasured areas

- Single Windows machine, single harness, no statistical repetitions,
  confidence intervals or profiling breakdown. Values are indicative, not
  release SLAs.
- Headless `run_test` timing is not the same as a real Windows Terminal frame
  rate; terminal emulator rendering cost (especially for very large scrollback)
  is outside the harness.
- This synthetic harness does not include live model inference: real Ollama
  time-to-first-token, long real tool outputs and concurrent engine load are
  not included. The integrated pass separately ran bounded live checks with
  `qwen3:1.7b` (timings in [../BENCHMARKS.md](../BENCHMARKS.md)), not a
  statistical performance benchmark. `qwen3:1.7b` remains the production
  default; research-only GPT-OSS models were not evaluated in the UI.
- Linux, macOS, low-memory machines, high-DPI rendering and remote/SSH
  terminals were not measured.
- Idle CPU excludes terminal emulator process CPU.
