# CyberForge keyboard reference

Every primary action is reachable from the keyboard. `CyberForgeApp` installs
its global shortcuts as Textual priority bindings so a focused editor cannot
swallow `Ctrl+C` or `Ctrl+Q`. This page documents keys as implemented in
`src/forgeai/tui/app.py`, `widgets/composer.py`, `widgets/timeline.py`,
`widgets/welcome.py`, `widgets/activity.py` and `dialogs/*.py`.

## Global shortcuts (available on the main screen)

| Key | Action | Notes |
| --- | --- | --- |
| `F1` | Help overlay | Only when the main screen is active; closes with `Esc` or `Enter`. |
| `F2` | Toggle sidebar | At ≥90 columns toggles the docked sidebar; below 90 columns opens `SidebarOverlay` (close with `F2` or `Esc`). |
| `F3` | Models | Submits the real `/model` command as a shortcut; keeps any composer draft; blocked with a status flash while the controller is busy. |
| `F4` | Change mode | Submits `/ask`, `/plan` or `/build` for the next mode in ASK → PLAN → BUILD order; the controller validates workspace requirements and updates mode only through its own events. Draft preserved. |
| `F5` | Sessions | Submits `/sessions`; controller opens `SessionBrowser`. Draft preserved. |
| `Ctrl+P` | Command palette | Opens the registry-backed palette while the controller is reading on the main screen. Ignored inside modals; flashes `Waiting for the controller. Draft kept.` when busy. |
| `Ctrl+C` | Cancel | While a task runs: sets the controller cancel event, flashes `Cancellation requested`, and closes any open modal with its negative result. While idle on the main screen: dismisses slash completion and flashes `Idle. Draft kept.`. The composer draft is never cleared. |
| `Ctrl+Q` | Quit | Stops the controller, closes any modal with its negative result, and exits with code 0. A typed but unsubmitted `yes` in an approval does not approve. |
| `Ctrl+Y` | Copy latest response | Requests a terminal clipboard copy of the newest assistant message (`copy_to_clipboard`), flashes `Copy requested from terminal.` or `No response to copy.`. Actual clipboard support depends on the terminal's OSC 52 support. |
| `Ctrl+End` | Resume follow | In the main screen, jumps the timeline to the bottom and resumes follow mode. |

Priority note: `Ctrl+P` opens the palette only from the main screen; inside a
modal it is a no-op rather than stacking dialogs. `F3`–`F5` and `F4` queue
real controller slash commands instead of mutating UI state directly, so the
engine remains the single authority for model, mode and session changes.

## Composer (multi-line prompt editor)

| Key | Action |
| --- | --- |
| `Enter` | Submit the composer text. Empty/whitespace input is ignored. While the controller is busy or setup is active, nothing is sent and the draft is kept with a status flash. |
| `Ctrl+J` | Insert a newline (when the editor is editable). |
| `Up` / `Down` | If the slash-completion popup is open: move the completion highlight. Otherwise, on the first/last line: recall previous/next prompt history (memory-only, capped at 100 entries, current draft preserved and restored; values that fail sanitization are not recorded). Elsewhere: move the cursor. |
| `Tab` | Accept the highlighted slash-completion candidate when the popup is open; otherwise move focus to the next widget. |
| `Shift+Tab` | Move focus to the previous widget. |
| `Esc` | Dismiss the slash-completion popup if open; otherwise bubbles to the active screen/modal. Never sends. |
| `/` on an empty composer | Opens the command palette (when the controller is reading). The composer stays empty. |
| Text matching `/...` (no whitespace) | Filters registered slash commands inline; up to 5 rows are shown above the hint rail. Mouse click or `Tab` accepts a candidate. |
| Any text | Persists across mode changes, task completion, cancellation, resizes and modal open/close until submitted or cleared. |

## Timeline, activity rows and quick actions

| Context | Key | Action |
| --- | --- | --- |
| Timeline focused | `Up` / `Down`, `PgUp` / `PgDn` | Scroll the conversation. |
| Timeline focused | `Home` | Jump to the top (pauses follow mode). |
| Timeline focused | `End` / `Ctrl+End` | Jump to the bottom and resume follow mode. |
| Timeline (mouse) | Scroll wheel / scrollbar | Scrolling up pauses follow mode; scrolling to the bottom resumes it. New output never yanks a reader who scrolled up. Status rail shows `SCROLL PAUSED · Ctrl+End follow`. |
| Tool activity row focused | `Enter` / `Space` / click | Expand or collapse full sanitized tool output and details. |
| Welcome quick action focused | `Enter` / `Space` / click | Fill the composer with the corresponding slash-command starter (never submits). If a draft exists, focus returns to the editor and a flash asks to clear it first; workspace-only starters require a workspace. |

## Command palette

| Key | Action |
| --- | --- |
| Typing | Filter commands by name or description. |
| `Up` / `Down` | Move the highlighted command (the detail pane updates with usage and whether it runs or inserts text). |
| `Enter` | Choose the highlighted command: run it immediately or insert its prefix into the composer (for example `/theme`, `/workspace`). |
| `Esc` | Close without choosing. |

## Approval dialog (also used for `confirm`)

Default focus is the **Reject / Esc** button. Approve requires exact lowercase
`yes` typed into the consent field.

| Key | Action |
| --- | --- |
| `Shift+Tab` (from Reject) | Move focus to the consent input (Tab order: scroll body → input → Reject → Approve). |
| Type `yes` | Enables `Approve once` and shows the confirmation status. Any other value (`1`, `Y E S`, `yes `, `y`, `Yes`) keeps approval disabled. |
| `Enter` in the consent input | Approves **only** when the field is exactly `yes`; otherwise dismisses as rejected. |
| `Enter` on `Approve once` | Approves only if the field is still exactly `yes`; otherwise rejected. |
| `Enter` on `Reject / Esc` | Rejects. |
| `Esc` | Rejects. |
| `Ctrl+C` / `Ctrl+Q` / window close / app disconnect | Rejects; a typed but unsubmitted `yes` is discarded. |
| `Tab` in scroll body | Moves focus to the next control; the scroll body itself is focusable and scrollable with `Up`/`Down`, `PgUp`/`PgDn`, `Home`/`End`. |
| Bracketed paste / `Ctrl+V` | Cleared and ignored; a multiline paste cannot smuggle in `yes`. |

The approval text itself (exact action, path, hashes, full diff, command argv,
working directory, warnings and raw request text) is never truncated by the
dialog; it is scrollable. Each approval callback is single-use; plan approval
never authorizes a later edit or command.

## Diff viewer (read-only)

| Key | Action |
| --- | --- |
| `[` / `Left` | Previous file in the patch. |
| `]` / `Right` | Next file in the patch. |
| `r` | Toggle the full raw patch view across all files (`r` again returns to per-file view). |
| `s` | Toggle split (side-by-side) view when the terminal is at least 160 columns wide; otherwise shows a flash explaining the requirement and stays unified. Resizing below 160 columns disables split automatically. |
| `Up` / `Down`, `PgUp` / `PgDn` | Scroll the focused diff body (long lines are not truncated; horizontal overflow wraps/extends so the start and tail of added/removed lines remain reviewable — a focused test covers long-line tails). |
| `Esc` / Close button | Close the viewer. |
| `Prev [` / `Next ]` / `Split (s)` / `Close` buttons | Mouse equivalents. |

## Model selector

| Key | Action |
| --- | --- |
| Typing in search | Filter installed models by name and metadata. |
| `Up` / `Down` | Move the highlighted model and refresh the detail pane. |
| `Enter` | Select the highlighted model (returns its name to the controller as the result of the existing model picker). |
| `Esc` | Cancel; returns `None` so the current model is unchanged. |

Research-only models (GPT-OSS) are visibly labelled and cannot be selected;
attempting to select one only scrolls the details pane to the warning. `qwen3:1.7b`
remains the production default.

## Session browser

| Key | Action |
| --- | --- |
| Typing in filter | Filter rows by id, mode, model, status or updated time. |
| `Up` / `Down` | Move the highlighted session and refresh details. |
| `Enter` (search focused) | Resume the highlighted session: queues `/resume <id>` through the controller (read-only context in ASK mode). |
| `Tab` / `Shift+Tab` | Move to the action buttons. |
| Buttons | Resume, Forget (queues `/forget <id>`; the controller still requires the exact-`yes` approval), New task (`/new`), Clear prior (`/clear`), Workspace (`/workspace`), Close. |
| `Esc` | Close without action. |

The browser itself never writes storage; the controller performs every action.

## Plan draft editor

| Key | Action |
| --- | --- |
| Text editing | One plan step per line. |
| `Enter` | Insert a newline in the editor. |
| `Ctrl+J` | Also inserts a newline (explicit binding). |
| `Tab` / `Shift+Tab` | Move focus between the editor and the `Keep draft [Esc]` / `Apply edits` buttons. |
| `Keep draft [Esc]` | Keep the original steps unchanged. |
| `Apply edits` | Send the edited steps back to the engine for re-validation. Empty lines/steps are rejected in-dialog with a warning; no execution happens here and no approval is granted. |

## Startup / recovery choice dialog

| Key | Action |
| --- | --- |
| `Up` / `Down` | Move the highlighted choice. |
| `Enter` | Select the choice. |
| `Tab` | Move focus to the filter field (when more than 6 options exist) or buttons. |
| `Esc` / Cancel | Cancel when the controller allows it (`None`); otherwise no cancel button is shown. |

Path input: type the path (inner spaces preserved, outer whitespace trimmed),
`Enter` to confirm, `Esc` to cancel with an empty string. Consent and download
confirmation use the approval dialog above.

## Informational overlays and exit dialog

| Overlay | Keys |
| --- | --- |
| Help / Commands / Status / About / Doctor / Diagnostics (`ScrollableInfo`) | `Up`/`Down`/`PgUp`/`PgDn` scroll; `Esc` or `Enter` closes. |
| Sidebar overlay (<90 columns) | `Esc` or `F2` closes; button `Close [F2 / Esc]`; `Up`/`Down` scroll the panel. |
| Exit dialog (non-zero controller exit) | `Enter` or `Esc` closes and exits with the controller code; button `Close [Enter]`. |
| Empty/failed model selector or session browser | Only cancel/close paths remain; `Esc` always resolves the worker's pending `Future`. |

## Terminal conflicts avoided

CyberForge does not use `Ctrl+S`, `Ctrl+X`, `Ctrl+Z` or `Ctrl+D` as primary
shortcuts, does not require `Alt` combinations (terminal menu conflicts), and
does not require emoji or Nerd Font glyphs. `F1`–`F5` and `Ctrl+P/C/Q/Y/End`
are the complete global set.
