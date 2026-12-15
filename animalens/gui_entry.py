"""Launch the AnimaLean desktop window (``python -m animalens``)."""

from __future__ import annotations

import sys

import customtkinter as ctk


def run() -> int:
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    try:
        from .ui.app import AnimaLeanApp
    except ImportError as exc:
        print(f"AnimaLean failed to start: missing dependency ({exc})", file=sys.stderr)
        return 1
    AnimaLeanApp().mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(run())
