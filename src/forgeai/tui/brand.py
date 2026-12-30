"""Original forge-inspired CyberForge branding for terminal surfaces."""

from __future__ import annotations

import os
import sys

from rich.text import Text

from ..ui import _env_flag, _supports_unicode
from .themes.tokens import (
    DESIGN_SYSTEM,
    HEADLINE,
    PRODUCT,
    TAGLINE,
    CyberPalette,
)

# A 7-line angular hex silhouette with an anvil-like center and spark column.
EMBLEM_UNICODE_SEGMENTS: tuple[tuple[tuple[str, str], ...], ...] = (
    (("      ▄▄▄▄▄▄▄▄▄      ", "copper"),),
    (("    ▄█▀▀▀▀▀▀▀▀▀█▄    ", "copper"),),
    (("   ██  ", "copper"), ("▄▄▄▄▄▄▄", "muted_copper"), ("  ██   ", "copper")),
    (
        ("   ██ ", "copper"),
        ("▀▀▀", "muted_copper"),
        ("███", "highlight"),
        ("▀▀▀", "muted_copper"),
        (" ██   ", "copper"),
    ),
    (("   ██    ", "copper"), ("███", "highlight"), ("    ██   ", "copper")),
    (("    ▀█▄ ", "copper"), ("▐███▌", "highlight"), (" ▄█▀    ", "copper")),
    (("      ▀▀▀▀▀▀▀▀▀      ", "copper"),),
)

EMBLEM_ASCII_SEGMENTS: tuple[tuple[tuple[str, str], ...], ...] = (
    (("    .---------.    ", "copper"),),
    (("  ./           \\.  ", "copper"),),
    (("  ||  ", "copper"), ("#######", "muted_copper"), ("  ||  ", "copper")),
    (("  ||  ", "copper"), ("=======", "highlight"), ("  ||  ", "copper")),
    (("  ||    ", "copper"), ("###", "highlight"), ("    ||  ", "copper")),
    (("  \\#  ", "copper"), ("[###]", "highlight"), ("  #/  ", "copper")),
    (("    `---------`    ", "copper"),),
)

EMBLEM_UNICODE = tuple(
    "".join(text for text, _ in row) for row in EMBLEM_UNICODE_SEGMENTS
)
EMBLEM_ASCII = tuple("".join(text for text, _ in row) for row in EMBLEM_ASCII_SEGMENTS)
COMPACT_UNICODE = "◆"
COMPACT_ASCII = "[F]"


def brand_ascii_only(encoding: str | None = None) -> bool:
    """True when ASCII-safe branding is requested or the console cannot encode it."""
    if _env_flag("FORGEAI_ASCII"):
        return True
    encoding = encoding or getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        "▄█▀◆✓✖".encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return True
    return False


def emblem_lines(ascii_only: bool = False) -> tuple[str, ...]:
    return EMBLEM_ASCII if ascii_only else EMBLEM_UNICODE


def _style(palette: CyberPalette, key: str, *, bold: bool = False) -> str:
    color = getattr(palette, key, palette.text)
    return f"bold {color}" if bold else color


def render_emblem(palette: CyberPalette, ascii_only: bool = False) -> Text:
    """Multi-line copper emblem, or the ASCII-safe fallback."""
    rows = EMBLEM_ASCII_SEGMENTS if ascii_only else EMBLEM_UNICODE_SEGMENTS
    out = Text()
    for index, segments in enumerate(rows):
        if index:
            out.append("\n")
        for text, key in segments:
            out.append(text, style=_style(palette, key, bold=key == "highlight"))
    return out


def render_compact_mark(palette: CyberPalette, ascii_only: bool = False) -> Text:
    mark = COMPACT_ASCII if ascii_only else COMPACT_UNICODE
    return Text(mark, style=_style(palette, "copper", bold=True))


def render_header_brand(
    palette: CyberPalette,
    *,
    ascii_only: bool = False,
    compact: bool = False,
) -> Text:
    """One-line compact brand used by the persistent header."""
    out = render_compact_mark(palette, ascii_only)
    out.append(" ")
    out.append(PRODUCT, style=_style(palette, "copper", bold=True))
    if not compact:
        out.append("  ")
        out.append("CYBERFORGE", style=_style(palette, "muted_copper", bold=True))
    return out


def render_welcome_copy(
    palette: CyberPalette,
    version: str,
    *,
    ascii_only: bool = False,
    narrow: bool = False,
) -> Text:
    """Brand copy beside/below the full emblem on the welcome panel."""
    out = Text()
    if narrow:
        out.append(PRODUCT, style=_style(palette, "copper", bold=True))
        out.append("  ")
        out.append("CYBERFORGE", style=_style(palette, "muted_copper", bold=True))
    else:
        out.append(
            "  ".join(DESIGN_SYSTEM), style=_style(palette, "muted_copper", bold=True)
        )
    out.append("\n")
    out.append(PRODUCT, style=_style(palette, "copper", bold=True))
    out.append(f"  v{version}", style=_style(palette, "muted"))
    out.append("\n")
    out.append(TAGLINE, style=_style(palette, "secondary"))
    out.append("\n\n")
    out.append(HEADLINE, style=_style(palette, "text", bold=True))
    return out


def terminal_supports_brand_unicode(stream=None) -> bool:
    return _supports_unicode(stream or sys.stdout)


def ascii_environment_default() -> bool:
    return brand_ascii_only(os.environ.get("PYTHONIOENCODING") or None)
