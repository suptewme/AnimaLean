"""Small, dependency-free helpers used across the GUI."""

from __future__ import annotations

import os
import sys
import unicodedata

INVALID_FILENAME_CHARS = set('<>:"/\\|?*')


def safe_filename(name: str, fallback: str = "animation") -> str:
    """Return a filesystem-safe name that cannot escape the output directory."""
    if not name:
        return fallback
    cleaned = "".join(ch for ch in name if ch not in INVALID_FILENAME_CHARS and ord(ch) >= 32)
    cleaned = cleaned.strip(" .")
    if not cleaned:
        return fallback
    if os.path.isdir(cleaned):
        return fallback
    return unicodedata.normalize("NFC", cleaned)


def human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / 1024 / 1024:.1f} MB"
    return f"{size / 1024 / 1024 / 1024:.1f} GB"


def is_windows() -> bool:
    return sys.platform == "win32"


def open_in_file_manager(path: str) -> bool:
    """Reveal ``path`` in the OS file manager without shell=True."""
    if not os.path.exists(path):
        return False
    try:
        if is_windows():
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            import subprocess

            subprocess.Popen(["open", path])
        else:
            import subprocess

            subprocess.Popen(["xdg-open", path])
        return True
    except OSError:
        return False


def relative_display(path: str, base: str | None = None, limit: int = 48) -> str:
    shown = os.path.relpath(path, base) if base else path
    if len(shown) <= limit:
        return shown
    return "…" + shown[-(limit - 1) :]
