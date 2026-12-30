"""Central CyberForge design tokens and Textual themes."""

from __future__ import annotations

import os
from dataclasses import dataclass

from textual.theme import Theme

DEFAULT_THEME = "copper"
TAGLINE = "Local intelligence. Your control."
HEADLINE = "What will you forge today?"
PRODUCT = "FORGEAI"
DESIGN_SYSTEM = "CYBERFORGE"


@dataclass(frozen=True)
class CyberPalette:
    """One complete terminal palette. Values are CSS hex colors."""

    key: str
    label: str
    dark: bool
    bg: str
    surface: str
    elevated: str
    copper: str
    highlight: str
    muted_copper: str
    text: str
    secondary: str
    muted: str
    border: str
    success: str
    error: str
    warning: str
    info: str
    on_accent: str = "#0B0E14"

    def variables(self) -> dict[str, str]:
        """CSS variables exposed to Textual stylesheets and themes."""
        return {
            "cyber-bg": self.bg,
            "cyber-surface": self.surface,
            "cyber-elevated": self.elevated,
            "cyber-copper": self.copper,
            "cyber-highlight": self.highlight,
            "cyber-muted-copper": self.muted_copper,
            "cyber-text": self.text,
            "cyber-secondary": self.secondary,
            "cyber-muted": self.muted,
            "cyber-border": self.border,
            "cyber-success": self.success,
            "cyber-error": self.error,
            "cyber-warning": self.warning,
            "cyber-info": self.info,
            "cyber-on-accent": self.on_accent,
            "markdown-h1-color": self.copper,
            "markdown-h2-color": self.highlight,
            "markdown-h3-color": self.copper,
            "markdown-h4-color": self.text,
            "markdown-h5-color": self.secondary,
            "markdown-h6-color": self.muted,
        }


COPPER = CyberPalette(
    key="copper",
    label="CyberForge Copper",
    dark=True,
    bg="#0B0E14",
    surface="#141923",
    elevated="#1B202A",
    copper="#E8A76A",
    highlight="#FFD4A3",
    muted_copper="#9D7049",
    text="#E4E8EE",
    secondary="#A6AFBD",
    muted="#929BA9",
    border="#29313D",
    success="#62D6A4",
    error="#E77878",
    warning="#E9C46A",
    info="#79B8FF",
    on_accent="#0B0E14",
)

CYAN = CyberPalette(
    key="cyan",
    label="Midnight Cyan",
    dark=True,
    bg="#071018",
    surface="#0D1A24",
    elevated="#132531",
    copper="#5CC9E8",
    highlight="#B9EEFF",
    muted_copper="#3C7F96",
    text="#E6F1F6",
    secondary="#A9BDC8",
    muted="#8FA5B2",
    border="#203541",
    success="#62D6A4",
    error="#F07F7F",
    warning="#E9C46A",
    info="#8EC5FF",
    on_accent="#04121A",
)

VIOLET = CyberPalette(
    key="violet",
    label="Obsidian Violet",
    dark=True,
    bg="#0D0A14",
    surface="#171222",
    elevated="#211A30",
    copper="#B69CFF",
    highlight="#E4D7FF",
    muted_copper="#7B679F",
    text="#ECE8F5",
    secondary="#B5ACC8",
    muted="#978EAB",
    border="#302844",
    success="#6FD6A8",
    error="#EE7C8B",
    warning="#EBCB76",
    info="#86B7FF",
    on_accent="#0A0712",
)

MONO = CyberPalette(
    key="mono",
    label="Monochrome",
    dark=True,
    bg="#0A0A0A",
    surface="#141414",
    elevated="#1E1E1E",
    copper="#E6E6E6",
    highlight="#FFFFFF",
    muted_copper="#9A9A9A",
    text="#EDEDED",
    secondary="#C4C4C4",
    muted="#A0A0A0",
    border="#3D3D3D",
    success="#D6D6D6",
    error="#FFFFFF",
    warning="#BDBDBD",
    info="#D0D0D0",
    on_accent="#0A0A0A",
)

CONTRAST = CyberPalette(
    key="contrast",
    label="High Contrast",
    dark=True,
    bg="#000000",
    surface="#0A0A0A",
    elevated="#161616",
    copper="#FFD400",
    highlight="#FFFFFF",
    muted_copper="#C8A800",
    text="#FFFFFF",
    secondary="#F2F2F2",
    muted="#C8C8C8",
    border="#8C8C8C",
    success="#00FF9C",
    error="#FF6B6B",
    warning="#FFD400",
    info="#7DD8FF",
    on_accent="#000000",
)

LIGHT = CyberPalette(
    key="light",
    label="CyberForge Light",
    dark=False,
    bg="#F7F3EC",
    surface="#FFFDF9",
    elevated="#EFE8DC",
    copper="#9A4F12",
    highlight="#7A3A05",
    muted_copper="#8A6A4E",
    text="#1E1B18",
    secondary="#4A443D",
    muted="#655E55",
    border="#CFC5B5",
    success="#1C7A52",
    error="#B3261E",
    warning="#7A5600",
    info="#1E5FA8",
    on_accent="#FFFFFF",
)

THEMES: dict[str, CyberPalette] = {
    palette.key: palette for palette in (COPPER, CYAN, VIOLET, MONO, CONTRAST, LIGHT)
}
THEME_ORDER = ("copper", "cyan", "violet", "mono", "contrast", "light")
ALIASES = {
    "copper": "copper",
    "cyberforge": "copper",
    "cyberforge-copper": "copper",
    "cyberforge copper": "copper",
    "default": "copper",
    "dark": "copper",
    "cyan": "cyan",
    "midnight": "cyan",
    "midnight-cyan": "cyan",
    "midnight cyan": "cyan",
    "violet": "violet",
    "obsidian": "violet",
    "obsidian-violet": "violet",
    "obsidian violet": "violet",
    "plain": "mono",
    "mono": "mono",
    "monochrome": "mono",
    "contrast": "contrast",
    "high-contrast": "contrast",
    "high contrast": "contrast",
    "highcontrast": "contrast",
    "light": "light",
    "cyberforge-light": "light",
    "cyberforge light": "light",
}
THEME_USAGE_KEYS = "copper|cyan|violet|mono|contrast|light"

# Functional motion: short, bounded and disabled by FORGEAI_REDUCED_MOTION.
STREAM_FLUSH_SECONDS = 0.04
ELAPSED_INTERVAL_SECONDS = 0.5
SPINNER_INTERVAL_SECONDS = 0.16
SPINNER_FRAMES_UNICODE = ("-", "\\", "|", "/")
SPINNER_FRAMES_ASCII = ("-", "\\", "|", "/")


def resolve_theme(value: str | None) -> str:
    """Return a canonical CyberForge theme key or the default."""
    normalized = str(value or "").strip().lower().replace("_", "-")
    return ALIASES.get(normalized, DEFAULT_THEME)


def theme_for_environment(value: str | None = None) -> str:
    """Resolve a user or environment theme name to a canonical key."""
    raw = os.environ.get("FORGEAI_THEME", "") if value is None else value
    return resolve_theme(raw)


def palette(key: str) -> CyberPalette:
    return THEMES.get(str(key or "").strip().lower(), THEMES[DEFAULT_THEME])


def reduced_motion_enabled() -> bool:
    """Reduced-motion opt-in through environment (also used by tests)."""
    return os.environ.get("FORGEAI_REDUCED_MOTION", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def default_variables() -> dict[str, str]:
    """Fallback values so CSS parses before a theme is registered."""
    return COPPER.variables()


def textual_theme(key: str) -> Theme:
    """Build a Textual Theme object from one CyberForge palette."""
    item = palette(key)
    return Theme(
        name=item.key,
        primary=item.copper,
        secondary=item.secondary,
        warning=item.warning,
        error=item.error,
        success=item.success,
        accent=item.highlight,
        foreground=item.text,
        background=item.bg,
        surface=item.surface,
        panel=item.elevated,
        dark=item.dark,
        variables=item.variables(),
    )


def all_textual_themes() -> tuple[Theme, ...]:
    return tuple(textual_theme(key) for key in THEME_ORDER)


def theme_display_name(key: str) -> str:
    return palette(key).label
