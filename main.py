"""First-party packaging entry point.

Kept tiny on purpose: it performs a lazy import so ``python main.py`` shows a
clear error dialog instead of a traceback when a dependency is missing.
"""

from __future__ import annotations

import sys


def main() -> int:
    missing = []
    for module in ("customtkinter", "cv2", "PIL", "numpy"):
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    if missing:
        _report_missing(missing)
        return 1
    from animalens.gui_entry import run

    return run()


def _report_missing(missing: list[str]) -> None:
    message = (
        "AnimaLean cannot start because these packages are missing:\n\n"
        + "\n".join(f"  • {name}" for name in missing)
        + "\n\nInstall them with:  python -m pip install -r requirements.txt"
    )
    print(message, file=sys.stderr)
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("AnimaLean", message)
        root.destroy()
    except Exception:  # noqa: BLE001 - no display available, console output stands
        pass


if __name__ == "__main__":
    raise SystemExit(main())
