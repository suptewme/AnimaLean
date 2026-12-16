"""GUI launcher that can pre-load the TkDND interpreter."""

from __future__ import annotations

import os
import sys


def _run(use_dnd: bool, initial: list[str]) -> int:
    if use_dnd:
        try:
            from tkinterdnd2 import TkinterDnD
        except ImportError:
            use_dnd = False
        else:
            import animalens.ui.app as app_module

            app_module.BASE_WINDOW = TkinterDnD.Tk
    from animalens.ui.app import AnimaLeanApp

    AnimaLeanApp(enable_dnd=use_dnd, initial=initial).mainloop()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    use_dnd = "--no-dnd" not in args
    paths = [item for item in args if not item.startswith("-") and os.path.exists(item)]
    try:
        return _run(use_dnd, paths)
    except Exception as exc:  # noqa: BLE001 - report startup failures to the console
        print(f"AnimaLean failed to start: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
