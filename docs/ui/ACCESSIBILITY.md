# CyberForge accessibility

CyberForge is a terminal interface, so accessibility depends on both the TUI's
own design choices and the terminal/OS environment. This page records what the
UI implements, what was measured, and what remains environment-dependent or
untested. It is an engineering record, not a formal WCAG conformance
certification.

## Color and contrast

- **Six themes**, including **High Contrast** (pure black background, bright
  yellow brand/accent, 21:1 body text) and **Light**, let users match their
  terminal and vision needs. Full palettes and token roles are in
  [THEMES.md](THEMES.md).
- **Measured token contrast:** all body (`text`), supporting (`secondary`),
  metadata (`muted`), brand (`copper`) and semantic (`success`, `error`,
  `warning`, `info`) colors clear 4.5:1 on `bg`, `surface` and `elevated` in
  every theme. The lowest pairs are Light `muted` on `elevated` (5.25:1),
  Light `success` on `bg` (4.80:1) and Light `copper` on `elevated` (4.93:1).
  Active mode chips use `on_accent` on `copper` (6.00:1–15.86:1).
- **Decorative colors are not text carriers:** `muted_copper` (<4.5:1 on dark
  `bg` in Copper, Cyan and Violet) is used only for dialog overlines/section
  accents; `border` is a low-contrast decorative divider. Required focus and
  state are conveyed independently of these tones.
- **Color is never the only signal.** Every mode (`ASK`/`PLAN`/`BUILD`), task
  state, tool status and approval outcome carries a text label and a symbol.
  Semantic tones pair with both:

  | Tone | Unicode | ASCII |
  | --- | --- | --- |
  | success | `✓` | `[OK]` |
  | error | `✖` | `[X]` |
  | warning | `▲` | `[!]` |
  | info | `●` | `[i]` |
  | copper | `◆` | `[*]` |
  | muted | `·` | `-` |

  State badges also have ASCII forms (`[~]`, `[>]`, `[!]`, `[OK]`, `[X]`,
  `[#]`, `-`), and tool/evidence cards spell out `Completed`, `Failed`,
  `Waiting for approval`, `Answer returned. No tests run.`, etc.
- **Plain/color-free path:** `--ui classic`, `--no-color`, `NO_COLOR`,
  `TERM=dumb`, `FORGEAI_REDUCED_COLOR`, `FORGEAI_THEME=plain`, color-disabled
  settings, non-TTY streams or missing Textual all route to the classic
  `TerminalUI`, preserving existing plain-output behavior and never starting
  Textual.
- **Terminal caveat:** contrast ratios were computed from the palette tokens,
  not sampled from pixels. Terminals that remap ANSI colors, apply
  transparency, use unusual fonts or ignore 24-bit color can change the
  rendered result; the Light, High Contrast and classic plain paths are the
  intended fallbacks.

## Keyboard operability

Every workflow is keyboard-operable; the mouse is never required:

- Global shortcuts use `Textual` priority bindings so a focused editor cannot
  swallow `Ctrl+C` or `Ctrl+Q`: `F1` Help, `F2` Sidebar/overlay, `F3` Models,
  `F4` next mode, `F5` Sessions, `Ctrl+P` Command palette, `Ctrl+C` Cancel,
  `Ctrl+Q` Quit, `Ctrl+Y` copy latest response, `Ctrl+End` resume follow.
- Composer: `Enter` submits, `Ctrl+J` inserts a newline, `Up`/`Down` navigate
  history at boundaries, `Tab` accepts slash completion or advances focus,
  `Esc` dismisses completion, `/` on an empty composer opens the command
  palette. Drafts survive mode changes, completion, cancellation, resizes and
  modal open/close.
- Timeline: `Up`/`Down`, `PgUp`/`PgDn`, `Home`, `End`, `Ctrl+End`; scrolling up
  pauses follow mode with a visible `SCROLL PAUSED · Ctrl+End follow` status so
  new output never moves content while reading; `Ctrl+End` resumes.
- Tool rows: `Enter`/`Space` expand and collapse sanitized details.
- Dialogs: focused controls, `Tab`/`Shift+Tab` traversal, `Enter` activation,
  `Esc` cancel/close. Informational overlays scroll with `Up`/`Down`/`PgUp`/
  `PgDn` and close with `Esc`/`Enter`.
- Diff viewer: `[`/`]` or `Left`/`Right` switch files, `r` toggles the full raw
  patch, `s` toggles split only at ≥160 columns, `Esc` closes. Long lines and
  diff tails remain reviewable rather than truncated.
- Full reference: [KEYBOARD.md](KEYBOARD.md).

No `Alt` combinations, `Ctrl+S`/`Ctrl+X`/`Ctrl+Z`/`Ctrl+D` or Nerd Font/emoji
glyphs are required, reducing conflicts with terminal menus and shells.

## Focus, defaults and error prevention

- Focused panels/controls use a copper/highlight border, a tall left accent
  and a `>`/`▸` marker, not only a color shift.
- **Approval dialogs default focus to Reject.** Approving requires explicitly
  moving focus (`Shift+Tab`) into the consent input and typing the exact
  lowercase `yes`. Empty input, other text, `1`, `Y E S`, pasted content,
  `Esc`, `Ctrl+C`, `Ctrl+Q`, window close or disconnect all reject.
  Bracket paste and clipboard shortcuts are blocked in the consent field.
- Approval content is never truncated: the full action, path/diff or command
  arguments, working directory, warnings and raw request are scrollable. If
  the full request cannot be rendered safely (sanitization would alter it,
  missing/incomplete command fields, empty or unsafe plan steps), approval is
  denied before the dialog opens.
- Plan approval is informational only and grants no permission for later
  edits, commands or tests; each action asks again.
- Destructive/session operations (forget, undo, workspace switch where
  confirmed, setup download/install) use the same exact gate.
- Failure messages use plain language and actionable hints (for example
  `Check local setup and retry.`); unexpected controller exceptions show only
  the exception type and a classic-UI retry suggestion, never a traceback with
  paths or data.

## Layout, resizing and small screens

- Responsive breakpoints: ≥120 full layout (34-column sidebar, two-column quick
  starts); 90–119 compact (26-column sidebar, wrapped sidebar values);
  60–89 single column (sidebar hidden, `F2` overlay, two-row header); <60
  narrow (one-row compact header, no emblem hero, single-column quick starts,
  near-full-width dialogs, hint rail hidden). Below 90 columns the sidebar is
  available as an overlay, and split diff is disabled below 160 columns.
- Sidebar values wrap within a fixed cell budget (22 cells compact, 30 cells
  full); header metadata is measured to avoid overflowing its cell width;
  welcome hero drops the emblem when emblem plus copy cannot fit side by side.
- Resizing preserves the composer draft, timeline content and follow state;
  the timeline is not rebuilt. A focused test and the headless layout audit
  exercised widths from 40 to 160 columns in normal and ASCII modes (see
  [TESTING.md](TESTING.md)).

## ASCII, encoding and motion

- **ASCII fallback:** when `FORGEAI_ASCII` is truthy or the output encoding
  cannot encode `▄█▀◆✓✖`, CyberForge uses an ASCII emblem/frame, `[F]` mark,
  `>` mode marker, `[*]` dialog mark, hyphen rules, `...` placeholder, `[OK]`
  confirmations and the ASCII tone/state tables above. Model-authored output
  may still contain its own Unicode; CyberForge adds none in this mode.
- **Reduced motion:** `FORGEAI_REDUCED_MOTION` truthy sets Textual's
  `animation_level = "none"`. CyberForge mounts no decorative spinner or
  transition animation; visible updates are functional (0.04 s stream flush,
  0.5 s elapsed label while active, immediate timeline follow with
  `animate=False`). Reduced motion does not hide status or delay
  cancellation.
- **Copy latest response:** `Ctrl+Y` requests `copy_to_clipboard`, which relies
  on the terminal's OSC 52 support; if unsupported, nothing is copied and the
  UI still reports that a copy was requested from the terminal.

## Verification coverage and limits

Verified by pre-merge audits and combined-candidate tests/captures:

- Keyboard flows, default rejection, exact-`yes` gating, paste/clipboard
  blocking, close/disconnect/cancel denial, draft preservation, follow-mode
  scroll behavior and dialog resolution are covered in `tests/test_tui.py`
  and pass in the combined 616-test suite.
- Pre-merge normal and ASCII layout audits covered 114 scene/width
  combinations without overflow. The combined frozen packaged executable was
  also checked at 40, 60, 80, 100 and 120 columns with ASCII and classic
  fallbacks, and 17 genuine v0.2.0 captures were added under
  `docs/screenshots/` alongside the 12 synthetic `docs/ui/screenshots/`
  fixtures.
- Contrast values were computed directly from the six token palettes.

Not verified or environment-dependent:

- No screen-reader testing (NVDA, JAWS, VoiceOver, Orca) was performed. TUI
  accessibility depends on how the terminal exposes the cell grid to assistive
  technology; Textual's screen-reader support and terminal settings were not
  evaluated in this candidate pass.
- No formal audit against WCAG 2.2, EN 301 549 or platform accessibility
  guidelines was performed; contrast measurement covers token pairs, not
  every rendered state or user-remapped terminal palette.
- No user testing with low-vision, motor or cognitive-disability participants
  was conducted.
- Linux/macOS terminals, high-contrast OS terminal themes, font fallback for
  block-drawing glyphs and mouse-only accessibility were not tested live.
- Terminal zoom, OS high-contrast mode integration and IME behavior are
  terminal-owned and were not audited.
- The 12 screenshots under `docs/ui/screenshots/` are synthetic fixtures; the
  17 genuine v0.2.0 captures under `docs/screenshots/` are functional
  evidence. Neither replaces assistive-technology testing on a real workflow.
