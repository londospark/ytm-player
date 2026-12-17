"""Active Omarchy desktop theme loader.

Omarchy writes its active palette to ``colors.toml`` under the current theme
directory.  Selecting ``[ui] theme = "omarchy"`` turns that palette into a
Textual theme so ytm-player follows desktop theme switches instead of using
its bundled ytm-dark colours.  The palette is re-read while the app runs when
the file's mtime changes.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:
    # Python 3.10 backport via PyPI
    import tomli as tomllib  # pyright: ignore[reportMissingImports]

from textual.theme import Theme

OMARCHY_THEME_NAME = "omarchy"

_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?$")


def omarchy_colors_file() -> Path | None:
    """Return the active Omarchy colors.toml, or None when there isn't one."""
    candidates: list[Path] = []
    state_home = os.environ.get("XDG_STATE_HOME")
    if state_home:
        candidates.append(Path(state_home) / "omarchy" / "current" / "theme" / "colors.toml")
    home = Path.home()
    candidates.append(home / ".local" / "state" / "omarchy" / "current" / "theme" / "colors.toml")
    candidates.append(home / ".config" / "omarchy" / "current" / "theme" / "colors.toml")
    for path in candidates:
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    return None


def omarchy_theme_token() -> tuple[str, int, int] | None:
    """Return the active palette's (path, mtime_ns, size), or None."""
    path = omarchy_colors_file()
    if path is None:
        return None
    try:
        stat = path.stat()
    except OSError:
        return None
    return (str(path), stat.st_mtime_ns, stat.st_size)


def _pick(colors: dict[str, str], *keys: str) -> str | None:
    for key in keys:
        value = colors.get(key)
        if value:
            return value
    return None


def theme_from_omarchy_colors(data: dict[str, Any], name: str = OMARCHY_THEME_NAME) -> Theme | None:
    """Build a Textual Theme from parsed Omarchy colors.toml data.

    Returns None when the palette has no usable background, foreground or
    accent, so callers can leave the configured theme alone.
    """
    colors = {
        key: value.strip()
        for key, value in data.items()
        if isinstance(value, str) and _HEX_COLOR.match(value.strip())
    }
    background = _pick(colors, "background")
    foreground = _pick(colors, "foreground", "bright_foreground", "light_foreground")
    accent = _pick(colors, "accent", "blue", "cyan", "foreground")
    if background is None or foreground is None or accent is None:
        return None

    surface = _pick(colors, "lighter_background", "dark_background") or background
    secondary = _pick(colors, "dark_foreground", "light_foreground", "muted") or foreground
    muted = _pick(colors, "muted", "dark_foreground", "light_foreground") or secondary
    selection = _pick(colors, "selection", "lighter_background") or surface
    bright = _pick(colors, "bright_foreground", "light_foreground") or foreground
    light = _pick(colors, "light_foreground", "foreground") or foreground
    warning = _pick(colors, "yellow", "orange", "accent") or accent
    error = _pick(colors, "red", "bright_red", "accent") or accent
    success = _pick(colors, "green", "bright_green", "accent") or accent
    mode = data.get("mode")
    dark = not (isinstance(mode, str) and mode.strip().lower() == "light")

    return Theme(
        name=name,
        primary=accent,
        secondary=secondary,
        warning=warning,
        error=error,
        success=success,
        accent=accent,
        foreground=foreground,
        background=background,
        surface=surface,
        panel=surface,
        dark=dark,
        variables={
            "text": foreground,
            "text-muted": secondary,
            "border": muted,
            # Application-specific CSS variables (see ui/theme.py:ThemeColors).
            "playback-bar-bg": surface,
            "active-tab": bright,
            "inactive-tab": muted,
            "selected-item": selection,
            "progress-filled": accent,
            "progress-empty": muted,
            "lyrics-played": muted,
            "lyrics-current": accent,
            "lyrics-upcoming": foreground,
            # And the remaining shades the UI does not use directly but other
            # Textual widgets still pick up.
            "link-color": light,
        },
    )


def load_omarchy_theme(path: Path | None = None) -> Theme | None:
    """Read the active Omarchy palette and build its Theme, or None."""
    if path is None:
        path = omarchy_colors_file()
    if path is None:
        return None
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return theme_from_omarchy_colors(data)
