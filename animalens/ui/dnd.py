"""Drag and drop support without a custom Tk class.

On Windows the window is registered with the OLE drag target through the
``tkdnd`` Tcl extension, so files dropped from Explorer arrive as Tcl list
strings. The extension is optional: without it the "Add files" button still
works and the log explains why.
"""

from __future__ import annotations

import os
import sys
from typing import Any


def strip_url(text: str) -> str:
    """Turn ``file:///C:/x y/a.png`` style drops into plain filesystem paths."""
    source = text.strip().strip("{}")
    if not source:
        return ""
    if source.lower().startswith("file:///"):
        path = source[8:]
        if os.name == "nt":
            return path.replace("/", "\\")
        return "/" + path
    if source.lower().startswith("file://"):
        return source[7:]
    return source


def parse_drop(payload: Any) -> list[str]:
    """Normalise the many shapes a drop event hands us into existing files."""
    items: list[str] = []
    if payload is None:
        return items
    if isinstance(payload, str):
        raw = payload
    else:
        items.extend(str(chunk) for chunk in payload if isinstance(chunk, str))
        raw = ""
    raw = raw.replace("\r", "\n")
    token = ""
    in_braces = False
    for char in raw:
        if char == "{":
            in_braces = True
            continue
        if char == "}":
            in_braces = False
            token += "\n"
            continue
        if char in {"\n", " "} and not in_braces:
            if token.strip():
                items.append(token.strip())
            token = ""
            continue
        token += char
    if token.strip():
        items.append(token.strip())
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        path = os.path.normpath(strip_url(item))
        if not path or path in seen or not os.path.exists(path):
            continue
        seen.add(path)
        result.append(path)
    return result


def _extension_dir(tk) -> str | None:
    """Pick the ``tkdnd`` subdirectory that matches this Tk build."""
    try:
        from tkinterdnd2 import TkinterDnD
    except ImportError:
        return None
    base = os.path.join(os.path.dirname(TkinterDnD.__file__), "tkdnd")
    if sys.platform == "win32":
        machine = os.environ.get("PROCESSOR_ARCHITECTURE", "")
        names = {"AMD64": "win-x64", "ARM64": "win-arm64", "x86": "win-x86"}
        folder = names.get(machine)
        if folder is None:
            return None
        path = os.path.join(base, folder)
        if int(tk.eval("info tclversion").split(".")[0]) >= 9:
            tcl9 = path + "-tcl9"
            if os.path.isdir(tcl9):
                path = tcl9
        return path if os.path.isdir(path) else None
    if sys.platform == "darwin":
        return os.path.join(base, "osx-arm64" if "arm" in os.uname().machine else "osx-x64")
    return os.path.join(base, "linux-x64")


def load_extension(tk) -> bool:
    """Load ``tkdnd`` into ``tk``; ``False`` when the extension is missing."""
    folder = _extension_dir(tk)
    if folder is None:
        return False
    tk.call("lappend", "auto_path", folder)
    try:
        return bool(tk.eval("package require tkdnd"))
    except Exception:  # noqa: BLE001 - no tkdnd installed
        return False


def register(root, handler) -> bool:
    """Wire drop events on ``root``; returns ``False`` when unsupported."""
    if sys.platform != "win32":
        return False
    if not load_extension(root.tk):
        return False
    try:
        from tkinterdnd2 import TkinterDnD

        TkinterDnD.DnDWrapper._require = None
    except ImportError:
        pass
    widget = root._w
    try:
        root.tk.call("tkdnd::drop_target", "register", widget, "DND_Files")
        root.tk.createcommand(f"{widget}_drop", lambda data: handler(parse_drop(data)))
        root.tk.eval(f"bind {widget} <<Drop>> {{{widget}_drop %D}}")
        return True
    except Exception as exc:  # noqa: BLE001 - the Tcl side may refuse odd paths
        print(f"drag and drop unavailable: {exc}")
        return False
