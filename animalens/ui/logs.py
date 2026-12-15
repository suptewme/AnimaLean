"""In-app log panel — the replacement for a hidden console window."""

from __future__ import annotations

import time
from collections import deque

import customtkinter as ctk

COLORS = {
    "info": "#c8d1dc",
    "ok": "#7fd08a",
    "warn": "#e0c060",
    "error": "#e07878",
}
MAX_LINES = 500


class LogPanel(ctk.CTkFrame):
    def __init__(self, master, *, height: int = 160, **kwargs) -> None:
        super().__init__(master, **kwargs)
        self._lines: deque[str] = deque(maxlen=MAX_LINES)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=8, pady=(6, 0))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="Логи", font=ctk.CTkFont(size=13, weight="bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(header, text="Копировать", width=90, command=self.copy_all).grid(row=0, column=1, padx=4)
        ctk.CTkButton(header, text="Очистить", width=80, command=self.clear).grid(row=0, column=2)

        self.text = ctk.CTkTextbox(self, height=height, activate_scrollbars=True)
        self.text.grid(row=1, column=0, sticky="nsew", padx=8, pady=6)
        self.text.configure(state="disabled")
        self.info("AnimaLean запущен")

    def append(self, level: str, message: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        line = f"[{stamp}] {message}"
        self._lines.append(line)
        self.text.configure(state="normal")
        tag = level.lower() if level.lower() in COLORS else "info"
        try:
            self.text.tag_config(tag, foreground=COLORS[tag] if hasattr(self, "tag_config") else COLORS[tag])
        except Exception:  # noqa: BLE001 - CTkTextbox tag API varies by version
            pass
        self.text.insert("end", line + "\n")
        self.text.see("end")
        self.text.configure(state="disabled")

    def info(self, message: str) -> None:
        self.append("info", message)

    def warning(self, message: str) -> None:
        self.append("warn", message)

    def error(self, message: str) -> None:
        self.append("error", message)

    def copy_all(self) -> None:
        self.clipboard_clear()
        self.clipboard_append("\n".join(self._lines))

    def clear(self) -> None:
        self._lines.clear()
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")


def append_log(panel: LogPanel | None, level: str, message: str) -> None:
    if panel is not None:
        panel.append(level, message)
