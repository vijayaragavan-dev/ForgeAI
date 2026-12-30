# CyberForge themes

Token source of truth: `src/forgeai/tui/themes/tokens.py`. Every palette is a
frozen `CyberPalette` mapped to a Textual `Theme` and to the CSS variables
consumed by `src/forgeai/tui/cyberforge.tcss`. All widgets read the live
`app.palette`, so a theme switch repaints the current screen in place without
restarting the session.

## Canonical themes

| Token | Copper (default) | Midnight Cyan | Obsidian Violet | Monochrome | High Contrast | Light |
| --- | --- | --- | --- | --- | --- | --- |
| Key | `copper` | `cyan` | `violet` | `mono` | `contrast` | `light` |
| Label | CyberForge Copper | Midnight Cyan | Obsidian Violet | Monochrome | High Contrast | CyberForge Light |
| Mode | dark | dark | dark | dark | dark | light |
| `bg` | `#0B0E14` | `#071018` | `#0D0A14` | `#0A0A0A` | `#000000` | `#F7F3EC` |
| `surface` | `#141923` | `#0D1A24` | `#171222` | `#141414` | `#0A0A0A` | `#FFFDF9` |
| `elevated` | `#1B202A` | `#132531` | `#211A30` | `#1E1E1E` | `#161616` | `#EFE8DC` |
| `copper` | `#E8A76A` | `#5CC9E8` | `#B69CFF` | `#E6E6E6` | `#FFD400` | `#9A4F12` |
| `highlight` | `#FFD4A3` | `#B9EEFF` | `#E4D7FF` | `#FFFFFF` | `#FFFFFF` | `#7A3A05` |
| `muted_copper` | `#9D7049` | `#3C7F96` | `#7B679F` | `#9A9A9A` | `#C8A800` | `#8A6A4E` |
| `text` | `#E4E8EE` | `#E6F1F6` | `#ECE8F5` | `#EDEDED` | `#FFFFFF` | `#1E1B18` |
| `secondary` | `#A6AFBD` | `#A9BDC8` | `#B5ACC8` | `#C4C4C4` | `#F2F2F2` | `#4A443D` |
| `muted` | `#929BA9` | `#8FA5B2` | `#978EAB` | `#A0A0A0` | `#C8C8C8` | `#655E55` |
| `border` | `#29313D` | `#203541` | `#302844` | `#3D3D3D` | `#8C8C8C` | `#CFC5B5` |
| `success` | `#62D6A4` | `#62D6A4` | `#6FD6A8` | `#D6D6D6` | `#00FF9C` | `#1C7A52` |
| `error` | `#E77878` | `#F07F7F` | `#EE7C8B` | `#FFFFFF` | `#FF6B6B` | `#B3261E` |
| `warning` | `#E9C46A` | `#E9C46A` | `#EBCB76` | `#BDBDBD` | `#FFD400` | `#7A5600` |
| `info` | `#79B8FF` | `#8EC5FF` | `#86B7FF` | `#D0D0D0` | `#7DD8FF` | `#1E5FA8` |
| `on_accent` | `#0B0E14` | `#04121A` | `#0A0712` | `#0A0A0A` | `#000000` | `#FFFFFF` |

Token roles:

- `bg` — application background; `surface` — cards, composer, sidebar base;
  `elevated` — dialogs, selected rows, elevated panels, status bar.
- `copper` — brand, focus, primary controls, active mode chip; `highlight` —
  key emphasis and focused border/glow; `muted_copper` — quiet rules, dialog
  overlines and other decorative brand detail only.
- `text` — body copy; `secondary` — supporting labels; `muted` — metadata,
  hints, disabled-adjacent text.
- `border` — decorative dividers and panel outlines.
- `success`, `error`, `warning`, `info` — semantic outcome tones. Every outcome
  also carries a text label and a symbol (see below), so color is never the
  only carrier of meaning.

## Selecting a theme

| Where | How | Persistence |
| --- | --- | --- |
| Startup | `FORGEAI_THEME=<name>` (read by `theme_for_environment()`) | environment only |
| Session | `/theme <name>` (handled by the shared controller via `CyberUI.set_theme`) | current session only; never written to config |
| Unknown startup value | falls back to `copper` | — |
| Unknown `/theme` value | rejected with the usage line `Theme: <current>. Usage: /theme copper\|cyan\|violet\|mono\|contrast\|light.` | — |

Names are trimmed, lowercased and underscores are normalized to hyphens before
alias lookup. Accepted aliases (exact entries from `ALIASES`):

| Canonical | Aliases |
| --- | --- |
| `copper` | `copper`, `cyberforge`, `cyberforge-copper`, `cyberforge copper`, `default`, `dark` |
| `cyan` | `cyan`, `midnight`, `midnight-cyan`, `midnight cyan` |
| `violet` | `violet`, `obsidian`, `obsidian-violet`, `obsidian violet` |
| `mono` | `plain`, `mono`, `monochrome` |
| `contrast` | `contrast`, `high-contrast`, `high contrast`, `highcontrast` |
| `light` | `light`, `cyberforge-light`, `cyberforge light` |

Legacy behavior:

- `/theme dark` selects Copper, `/theme light` selects Light, `/theme plain`
  selects Monochrome inside a running CyberForge session.
- `FORGEAI_THEME=plain` set **before startup** is treated as a plain-output
  request and routes the session to the classic `TerminalUI` instead of
  CyberForge (see below).
- The classic interface keeps its own `/theme dark|light|plain` behavior and
  is unchanged.

## Measured contrast

Ratios below use the WCAG 2.x relative-luminance formula on the final palette
values. Thresholds: 4.5:1 for normal text and 3:1 for large text/UI components.
They were computed from `THEMES` with a local offline script, not sampled from
screenshots.

### Body and semantic colors on `bg`

| Theme | `text` | `secondary` | `muted` | `copper` | `highlight` | `success` | `error` | `warning` | `info` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Copper | 15.71 | 8.73 | 6.88 | 9.35 | 13.98 | 10.74 | 6.77 | 11.56 | 9.30 |
| Midnight Cyan | 16.67 | 9.85 | 7.47 | 10.01 | 15.27 | 10.65 | 7.34 | 11.46 | 10.56 |
| Obsidian Violet | 16.28 | 9.06 | 6.33 | 8.58 | 14.44 | 11.08 | 7.37 | 12.46 | 9.56 |
| Monochrome | 16.91 | 11.35 | 7.57 | 15.86 | 19.80 | 13.62 | 19.80 | 10.54 | 12.84 |
| High Contrast | 21.00 | 18.76 | 12.55 | 14.67 | 21.00 | 15.78 | 7.57 | 14.67 | 13.14 |
| Light | 15.50 | 8.69 | 5.78 | 5.42 | 7.80 | 4.80 | 5.91 | 6.01 | 5.83 |

### Panel surfaces, selected controls and decorative pairs

| Theme | `text`/`surface` | `muted`/`surface` | `text`/`elevated` | `muted`/`elevated` | `copper`/`elevated` | `on_accent`/`copper` | `muted_copper`/`bg` | `border`/`bg` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Copper | 14.31 | 6.27 | 13.27 | 5.82 | 7.90 | 9.35 | 4.46 | 1.47 |
| Midnight Cyan | 15.35 | 6.88 | 13.67 | 6.13 | 8.21 | 9.92 | 4.26 | 1.50 |
| Obsidian Violet | 15.21 | 5.91 | 13.89 | 5.40 | 7.32 | 8.73 | 4.00 | 1.41 |
| Monochrome | 15.74 | 7.04 | 14.24 | 6.38 | 13.36 | 15.86 | 7.04 | 1.82 |
| High Contrast | 19.80 | 11.83 | 18.10 | 10.82 | 12.64 | 14.67 | 9.06 | 6.25 |
| Light | 16.87 | 6.29 | 14.08 | 5.25 | 4.93 | 6.00 | 4.46 | 1.54 |

Findings and limits:

- Every body, muted, copper and semantic color on `bg`, `surface` and
  `elevated` clears 4.5:1 in all six themes; the lowest text/surface pair is
  Light `muted` on `elevated` at 5.25:1 and the lowest semantic pair is Light
  `success` on `bg` at 4.80:1.
- Active mode chips use `on_accent` on `copper` (6.00:1–15.86:1).
- `muted_copper` is **decorative only** (dialog overlines, section accents,
  rules). It is below 4.5:1 on the dark `bg` in Copper (4.46:1), Midnight Cyan
  (4.26:1) and Obsidian Violet (4.00:1), so it is never the only color carrying
  required text or state.
- `border` is a decorative divider and is intentionally low contrast on the
  dark themes; High Contrast raises it to 6.25:1. Focus is additionally marked
  by a tall left border, a filled/selected row and the `>`/`▸` mode marker.
- Ratios measure token pairs, not real terminal font anti-aliasing or user
  terminal palettes. Terminals that remap ANSI colors or apply transparency can
  render differently; the classic plain interface remains available via
  `--ui classic`.

## Color-independent meaning

Labels are always rendered as text (`Completed`, `Failed`, `Waiting for
approval`, `ASK`, `PLAN`, `BUILD`, `Reject`, `Approve once`, `[Failed]`, …).
Symbols are an additional cue only:

| Tone | Unicode | ASCII (`FORGEAI_ASCII` or non-Unicode encoding) |
| --- | --- | --- |
| success | `✓` | `[OK]` |
| error | `✖` | `[X]` |
| warning | `▲` | `[!]` |
| info | `●` | `[i]` |
| copper | `◆` | `[*]` |
| muted | `·` | `-` |

| State | Unicode | ASCII |
| --- | --- | --- |
| `IDLE` | `○` | `o` |
| `PLANNING` | `◇` | `[~]` |
| `EXECUTING` | `◈` | `[>]` |
| `AWAITING_APPROVAL` | `▲` | `[!]` |
| `VERIFYING` | `◇` | `[~]` |
| `COMPLETED` | `✓` | `[OK]` |
| `FAILED` | `✖` | `[X]` |
| `BLOCKED` | `■` | `[#]` |
| `CANCELLED` | `–` | `-` |

## Plain, no-color and reduced-color fallback

CyberForge is only routed when a real color-capable terminal is detected. The
shared `interactive()` entry point falls back to the existing classic
`TerminalUI` when any of these hold:

| Condition | Checked by |
| --- | --- |
| `--ui classic` or `FORGEAI_UI=classic` | `_ui_mode` |
| `--no-color` | `interactive` / `ui_plain` |
| saved settings `color = false` | `config.Settings.color` |
| `NO_COLOR` present in the environment (any value, including empty) | `_tui_environment_allows` |
| `TERM=dumb` | `_tui_environment_allows` |
| `FORGEAI_REDUCED_COLOR` truthy (`1`, `true`, `yes`, `on`) | `_tui_environment_allows` |
| `FORGEAI_THEME=plain` | `_tui_environment_allows` |
| real stdio is not a TTY | `_real_tty` / `_stdio_is_tty` |
| `textual` cannot be imported | `_should_use_cyberforge` |

`--ui cyberforge` (or `FORGEAI_UI=cyberforge`) expresses a preference, not an
override: if the environment is plain, non-TTY or lacks Textual, the classic
interface still runs. Any other explicit `--ui` value fails with exit code 2
and the message `Choose --ui cyberforge or classic.` even without a TTY.

A subtlety fixed during implementation: inside the worker thread Textual
redirects `sys.stdout` to a capture object whose `isatty()` returns `-1` and
`fileno()` returns `-1`. `_stdio_is_tty()` unwraps that capture to
`sys.__stdout__` so the shared controller's `terminal()` / `_real_tty()` checks
keep real TTY semantics. A regression test covers both real-TTY values.

## ASCII fallback

ASCII mode is active when `FORGEAI_ASCII` is truthy or the output encoding
cannot encode the check string `▄█▀◆✓✖`. It affects CyberForge-authored text:

- Welcome/help emblem switches to the 7-line `.---------`/`||` anvil mark;
  the header compact mark becomes `[F]` instead of `◆`.
- Tone and state symbols use the ASCII tables above; the active mode marker is
  `>` instead of `▸`; dialog titles use `[*]` instead of `◆`.
- Dialog rules use `-` instead of `─`, the composer placeholder ends in `...`
  instead of `…`, and the approval confirmation indicator reads `[OK]`.
- The headless layout audit was run in both normal and `AUDIT_ASCII=1` modes
  across 114 scene/width combinations in addition to dedicated Unicode tests.

ASCII mode covers strings authored by CyberForge. Model-authored Markdown or
command output is still rendered as sanitized text and may itself contain
Unicode; CyberForge never adds decorative glyphs in that mode.

## Reduced motion and timing

`FORGEAI_REDUCED_MOTION` truthy (`1`, `true`, `yes`, `on`) sets Textual's
`animation_level = "none"` at app construction. CyberForge implements no
decorative spinners or transitions; visible updates are functional:

| Constant | Value | Purpose |
| --- | --- | --- |
| `STREAM_FLUSH_SECONDS` | 0.04 s | batch streamed chunks from the controller thread to one widget update |
| `ELAPSED_INTERVAL_SECONDS` | 0.5 s | refresh the real elapsed-time label while a task is active |
| Timeline scrolling | `animate=False` | no scroll animation; follow-mode jumps immediately |

The spinner constants exist in `tokens.py` but no animated spinner is mounted,
so reduced motion changes no status information. Elapsed time, streaming
delivery and cancellation behavior remain intact with reduced motion enabled.
