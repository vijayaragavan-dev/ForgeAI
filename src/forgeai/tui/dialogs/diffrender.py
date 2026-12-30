"""Shared pure diff renderers for the diff viewer and approval dialog.

Uses the engine's pure ``_parse_unified_diff`` / ``_highlight_rows`` helpers so
the classic UI and CyberForge agree on parsed hunks and line numbers.
"""

from __future__ import annotations

from itertools import zip_longest

from rich.console import Console
from rich.text import Text

from ...ui import (
    TerminalUI,
    _diff_summary,
    _highlight_rows,
    _parse_unified_diff,
    clean,
)
from ..themes.tokens import CyberPalette


def code_theme(palette: CyberPalette) -> str:
    return "monokai" if palette.dark else "friendly"


def parse_diff(text: str):
    return _parse_unified_diff(clean(text))


def diff_summary(text: str, files=None) -> str:
    cleaned = clean(text)
    parsed = parse_diff(cleaned) if files is None else list(files)
    if parsed:
        return _diff_summary(parsed)
    if cleaned.strip():
        count = len(cleaned.splitlines())
        return f"{count} diff line" + ("" if count == 1 else "s")
    return "no changes reported"


def change_type(item) -> str:
    if item.binary:
        return "Binary"
    if not item.old_path and item.new_path:
        return "Added"
    if item.old_path and not item.new_path:
        return "Deleted"
    if item.old_path or item.new_path or item.hunks:
        return "Modified"
    return "Changed"


def change_letter(item) -> str:
    return {"Added": "A", "Deleted": "D", "Binary": "B"}.get(change_type(item), "M")


def diff_total(files) -> int:
    return sum(len(hunk.lines) for item in files for hunk in item.hunks)


def fallback_lines(text: str, palette: CyberPalette) -> Text:
    """Render an unparsed patch honestly, line by line."""
    cleaned = clean(text)
    if not cleaned.strip():
        return Text("(no output)", style=palette.muted)
    out = Text()
    for index, line in enumerate(cleaned.splitlines()):
        if index:
            out.append("\n")
        if line.startswith("@@"):
            style = f"bold {palette.info}"
        elif line.startswith("+"):
            style = palette.success
        elif line.startswith("-"):
            style = palette.error
        elif line.startswith(("diff --git", "index ", "--- ", "+++ ")):
            style = palette.copper
        else:
            style = palette.secondary
        out.append(clean(line), style=style)
    return out


def render_file_unified(item, palette: CyberPalette) -> Text:
    """Full, untruncated unified rendering of one parsed diff file."""
    out = Text()
    label = change_type(item)
    out.append(f"{label} ", style=f"bold {palette.copper}")
    out.append(item.path or "(unknown file)", style=f"bold {palette.text}")
    out.append(f"   +{item.added} -{item.removed}\n", style=palette.muted)
    if item.binary:
        out.append("  Binary file changed; content not shown.\n", style=palette.muted)
    theme = code_theme(palette)
    for hunk in item.hunks:
        out.append(hunk.header + "\n", style=f"bold {palette.info}")
        codes = _highlight_rows(hunk.lines, item.path, theme) if hunk.lines else []
        for line, code in zip(hunk.lines, codes, strict=True):
            if line.tag == "\\":
                out.append(f"       \\ {line.text}\n", style=palette.muted)
                continue
            number = line.old_no if line.tag == "-" else line.new_no
            tone = {"+": palette.success, "-": palette.error}.get(
                line.tag, palette.muted
            )
            out.append(f"{number or ''!s:>4} {line.tag} ", style=f"bold {tone}")
            out.append_text(code)
            out.append("\n")
    if not item.hunks and not item.binary:
        out.append("  (no textual hunks in this file)\n", style=palette.muted)
    return out


def _split_cells(hunk, item, palette: CyberPalette):
    """Return paired old/new cell rows for one hunk."""
    theme = code_theme(palette)
    old_rows: list[tuple[int, str, str]] = []
    new_rows: list[tuple[int, str, str]] = []
    pairs: list[tuple[int | None, int | None]] = []

    lines = hunk.lines
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.tag == " ":
            old_rows.append((line.old_no or 0, " ", line.text))
            new_rows.append((line.new_no or 0, " ", line.text))
            pairs.append((len(old_rows) - 1, len(new_rows) - 1))
            index += 1
            continue
        if line.tag == "\\":
            pairs.append((None, None))
            index += 1
            continue
        dels: list = []
        adds: list = []
        while index < len(lines) and lines[index].tag == "-":
            dels.append(lines[index])
            index += 1
        while index < len(lines) and lines[index].tag == "+":
            adds.append(lines[index])
            index += 1
        if not dels and not adds:
            index += 1
            continue
        start_old = len(old_rows)
        for entry in dels:
            old_rows.append((entry.old_no or 0, "-", entry.text))
        start_new = len(new_rows)
        for entry in adds:
            new_rows.append((entry.new_no or 0, "+", entry.text))
        for offset in range(max(len(dels), len(adds))):
            oi = start_old + offset if offset < len(dels) else None
            ni = start_new + offset if offset < len(adds) else None
            pairs.append((oi, ni))

    old_codes = _highlight_rows(
        [line for line in lines if line.tag in (" ", "-")], item.path, theme
    )
    new_codes = _highlight_rows(
        [line for line in lines if line.tag in (" ", "+")], item.path, theme
    )
    return old_rows, new_rows, old_codes, new_codes, pairs


def _split_cell(
    number: int | None, tag: str, code: Text, palette: CyberPalette
) -> Text:
    cell = Text()
    if number is None:
        return cell
    color = {"+": palette.success, "-": palette.error}.get(tag, palette.muted)
    cell.append(f"{number:>4} {tag} ", style=f"bold {color}")
    cell.append_text(code)
    return cell


def render_file_split(item, palette: CyberPalette, width: int) -> Text:
    """Wide-terminal split rendering. Call only when width >= 160."""
    column = max(24, (width - 7) // 2)
    console = Console(width=column)

    def wrap(cell):
        return (
            [cell]
            if cell.cell_len <= column
            else cell.wrap(console, column, overflow="fold")
        )

    out = Text()
    label = change_type(item)
    out.append(f"{label} ", style=f"bold {palette.copper}")
    out.append(item.path or "(unknown file)", style=f"bold {palette.text}")
    out.append(f"   +{item.added} -{item.removed}\n", style=palette.muted)
    if item.binary:
        out.append("  Binary file changed; content not shown.\n", style=palette.muted)
        return out
    out.append(
        f"{'OLD (left)':<{column}} │ {'NEW (right)':<{column}}\n",
        style=f"bold {palette.info}",
    )
    for hunk in item.hunks:
        out.append(hunk.header + "\n", style=f"bold {palette.info}")
        old_rows, new_rows, old_codes, new_codes, pairs = _split_cells(
            hunk, item, palette
        )
        for old_index, new_index in pairs:
            if old_index is None and new_index is None:
                out.append("       \\ No newline at end of file\n", style=palette.muted)
                continue
            left = (
                _split_cell(
                    old_rows[old_index][0],
                    old_rows[old_index][1],
                    old_codes[old_index],
                    palette,
                )
                if old_index is not None
                else Text("")
            )
            right = (
                _split_cell(
                    new_rows[new_index][0],
                    new_rows[new_index][1],
                    new_codes[new_index],
                    palette,
                )
                if new_index is not None
                else Text("")
            )
            for old, new in zip_longest(wrap(left), wrap(right), fillvalue=Text()):
                out.append_text(old)
                out.append(" " * max(0, column - old.cell_len))
                out.append(" │ ", style=palette.border)
                out.append_text(new)
                out.append("\n")
    if not item.hunks and not item.binary:
        out.append("  (no textual hunks in this file)\n", style=palette.muted)
    return out


def render_patch(
    text: str, palette: CyberPalette, *, split: bool = False, width: int = 120
) -> Text:
    """Render an entire patch without truncation (split only when allowed)."""
    cleaned = clean(text)
    files = _parse_unified_diff(cleaned)
    if not files:
        return fallback_lines(cleaned, palette)
    use_split = bool(split) and width >= 160
    out = Text()
    for index, item in enumerate(files):
        if index:
            out.append("\n")
        if use_split:
            out.append_text(render_file_split(item, palette, width))
        else:
            out.append_text(render_file_unified(item, palette))
    return out


def proposal_diff_summary(proposal) -> str:
    return TerminalUI._approval_diff_summary(proposal)
