"""Appearance helpers: colour themes and accent selection."""

from __future__ import annotations

import sys
from dataclasses import dataclass

ACCENTS: dict[str, str] = {
    "blue": "#2f81f7",
    "green": "#3fb950",
    "red": "#f85149",
    "purple": "#a371f7",
    "orange": "#d29922",
    "cyan": "#39c5cf",
}

THEMES = ("dark", "light", "system")


@dataclass(frozen=True, slots=True)
class Theme:
    mode: str = "system"
    accent: str = "blue"

    def __post_init__(self) -> None:
        if self.mode not in THEMES:
            object.__setattr__(self, "mode", "system")
        if self.accent not in ACCENTS:
            object.__setattr__(self, "accent", "blue")

    @property
    def accent_color(self) -> str:
        return ACCENTS[self.accent]


def detect_system_theme() -> str:
    """Return ``dark`` or ``light`` based on the OS setting, defaulting to dark."""
    if sys.platform == "win32":
        return _windows_theme()
    if sys.platform == "darwin":
        return _macos_theme()
    return "dark"


def _windows_theme() -> str:
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        with key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return "light" if value == 1 else "dark"
    except OSError:
        return "dark"


def _macos_theme() -> str:
    try:
        import subprocess

        result = subprocess.run(
            ["defaults", "read", "-g", "AppleInterfaceStyle"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        return "dark" if "Dark" in result.stdout else "light"
    except (OSError, subprocess.SubprocessError):
        return "dark"


def resolve_mode(mode: str) -> str:
    return detect_system_theme() if mode == "system" else mode
