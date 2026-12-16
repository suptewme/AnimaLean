"""Completion feedback that works on Windows, macOS and Linux desktops."""

from __future__ import annotations

import os
import subprocess
import sys

SOUND_FILES = (
    "/System/Library/Sounds/Glass.aiff",
    "/usr/share/sounds/freedesktop/stereo/complete.oga",
    "/usr/share/sounds/gnome/default/alerts/glass.ogg",
)


def play_alert(enabled: bool = True) -> None:
    """Play a short system alert, ignoring every failure."""
    if not enabled:
        return
    try:
        if sys.platform == "win32":
            import winsound

            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            return
        for candidate in SOUND_FILES:
            if not os.path.exists(candidate):
                continue
            player = "afplay" if sys.platform == "darwin" else "paplay"
            subprocess.Popen(  # noqa: S603 - fixed binary and path
                [player, candidate],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
    except Exception:  # noqa: BLE001 - feedback is optional
        return


def flash_window(window) -> None:
    """Make the taskbar entry blink so a user in another app notices."""
    try:
        if sys.platform == "win32":
            window.attributes("-topmost", True)
            window.after(400, lambda: window.attributes("-topmost", False))
            window.deiconify()
            window.lift()
        elif sys.platform == "darwin":
            window.lift()
    except Exception:  # noqa: BLE001 - window manager may refuse
        return
