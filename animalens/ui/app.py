"""AnimaLean desktop window (CustomTkinter).

The GUI is deliberately thin: it owns widgets and event wiring only. All
decoding, conversion and file handling is delegated to :mod:`animalens.engine`
and friends so the heavy lifting can later move to the Rust core untouched.
"""

from __future__ import annotations

import os
import queue
import threading
import time
import webbrowser
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image

from .. import __version__
from ..batch import QueueItem
from ..batch.archive import build_zip
from ..config import SettingsStore
from ..domain import AnimaLeanError, ExportSettings, MediaProfile
from ..domain.catalogue import TARGET_FORMATS
from ..domain.presets import PRESETS, get_preset
from ..engine import convert_file, profile_of
from ..i18n import LANGUAGES, Translator
from ..media.frames import decode_frames
from .theme import ACCENTS, Theme, resolve_mode
from .utils import human_size, open_in_file_manager, safe_filename

PREVIEW_FRAME_INTERVAL = 40
SETTINGS_KEY = "animalens.settings"

FORMAT_SUFFIX = {key: key.upper() for key in TARGET_FORMATS}
FIT_MODES = ("contain", "cover", "stretch")


BASE_WINDOW = ctk.CTk


class AnimaLeanApp(BASE_WINDOW):
    def __init__(self, enable_dnd: bool = False, initial: list[str] | None = None) -> None:
        super().__init__()
        self.title(f"AnimaLean {__version__}")
        self.geometry("1024x900")
        self.minsize(860, 720)

        self.queue: list[QueueItem] = []
        self.selected: QueueItem | None = None
        self.profile: MediaProfile | None = None
        self.busy = False
        self._result: list[str] = []
        self._after_ids: set[str] = set()
        self._last_size_text = "0 B"
        self._inbox: queue.Queue = queue.Queue()
        self._inbox_job: str | None = None
        self._update_job: str | None = None
        self.update_bar = None
        self._slider_labels: dict[str, object] = {}
        self.vars = {
            "frame_size": ctk.IntVar(value=128),
            "max_frames": ctk.IntVar(value=20),
            "delay": ctk.IntVar(value=50),
            "quality": ctk.StringVar(value="minimal"),
            "output": ctk.StringVar(value=os.path.join(os.getcwd(), "output")),
            "name": ctk.StringVar(value="animation"),
            "target": ctk.StringVar(value="tgs"),
            "language": ctk.StringVar(value="ru"),
            "theme": ctk.StringVar(value="system"),
            "accent": ctk.StringVar(value="blue"),
            "notify": ctk.StringVar(value="on"),
            "fit": ctk.StringVar(value="contain"),
            "trim_start": ctk.IntVar(value=0),
            "trim_end": ctk.IntVar(value=0),
            "background": ctk.StringVar(value=""),
        }
        self.i18n = Translator()
        self.theme = Theme()
        self.store = SettingsStore()
        self._build()
        self._bind_shortcuts()
        self._restore_settings()
        self._apply_theme()
        self._inbox_job = self.after(60, self._drain_inbox)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._update_job = self.after(1500, self._check_updates)
        if enable_dnd:
            self.enable_dnd()
        if initial:
            self._accept_external(initial)

    def t(self, key: str, **kwargs: object) -> str:
        return self.i18n(key, **kwargs)

    def _apply_theme(self) -> None:
        mode = resolve_mode(self.vars["theme"].get())
        ctk.set_appearance_mode(mode)
        accent = ACCENTS.get(self.vars["accent"].get(), ACCENTS["blue"])
        try:
            self.run_btn.configure(fg_color=accent, hover_color=accent)
        except (AttributeError, ValueError):
            pass

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 0))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="AnimaLean", font=ctk.CTkFont(size=22, weight="bold")).grid(
            row=0, column=0, padx=16, pady=8, sticky="w"
        )
        ctk.CTkButton(header, text=self.t("menu.add_files"), command=self.add_files).grid(row=0, column=1, padx=4)
        ctk.CTkButton(header, text=self.t("menu.add_folder"), command=self.add_folder).grid(row=0, column=2, padx=4)
        ctk.CTkButton(header, text=self.t("menu.clear"), command=self.clear_queue).grid(row=0, column=3, padx=4)
        ctk.CTkButton(header, text=self.t("menu.browse"), command=self.pick_output).grid(row=0, column=4, padx=4)
        self.theme_widget = ctk.CTkOptionMenu(
            header,
            values=["dark", "light", "system"],
            width=90,
            command=self._on_theme_change,
        )
        self.theme_widget.grid(row=0, column=5, padx=4)
        self.language_widget = ctk.CTkOptionMenu(
            header,
            values=list(LANGUAGES),
            width=70,
            command=self._on_language_change,
        )
        self.language_widget.grid(row=0, column=6, padx=4)
        ctk.CTkOptionMenu(
            header,
            values=[self.t("preset.none")] + list(PRESETS),
            width=150,
            command=self._on_preset_change,
        ).grid(row=0, column=7, padx=4)
        self.notify_widget = ctk.CTkSwitch(header, text=self.t("field.notify"), command=self._on_notify_toggle)
        self.notify_widget.grid(row=0, column=8, padx=4)
        ctk.CTkButton(header, text=self.t("action.reset"), width=90, command=self._reset_all).grid(
            row=0, column=9, padx=(4, 16)
        )
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=12, pady=8)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(0, weight=1)

        left_tabs = ctk.CTkTabview(left)
        left_tabs.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        queue_tab = left_tabs.add(self.t("tab.queue"))
        queue_tab.grid_columnconfigure(0, weight=1)
        queue_tab.grid_rowconfigure(1, weight=1)
        self.queue_label = ctk.CTkLabel(queue_tab, text=self.t("queue.count", count=0), anchor="w")
        self.queue_label.grid(row=0, column=0, sticky="ew", padx=6)
        self.queue_scroll = ctk.CTkScrollableFrame(queue_tab, label_text="")
        self.queue_scroll.grid(row=1, column=0, sticky="nsew", padx=2, pady=(4, 4))
        self.queue_scroll.grid_columnconfigure(0, weight=1)

        preview_tab = left_tabs.add(self.t("tab.preview"))
        preview_tab.grid_columnconfigure(0, weight=1)
        preview_tab.grid_rowconfigure(0, weight=1)
        from .preview import PreviewPanel

        self.preview = PreviewPanel(preview_tab)
        self.preview.grid(row=0, column=0, sticky="nsew")

        frames_tab = left_tabs.add(self.t("tab.frames"))
        frames_tab.grid_columnconfigure(0, weight=1)
        frames_tab.grid_rowconfigure(0, weight=1)
        from .filmstrip import Filmstrip

        self.filmstrip = Filmstrip(frames_tab)
        self.filmstrip.grid(row=0, column=0, sticky="nsew")
        self.filmstrip.crop_text = self.t("action.crop")
        self.filmstrip.on_crop = self._auto_crop
        self.filmstrip.on_change = self._sync_trim
        self.filmstrip.crop_btn.configure(text=self.t("action.crop"))
        self.tabs = left_tabs

        log_tab = left_tabs.add(self.t("tab.logs"))
        log_tab.grid_columnconfigure(0, weight=1)
        log_tab.grid_rowconfigure(0, weight=1)
        from .logs import LogPanel

        self.log_view = LogPanel(log_tab)
        self.log_view.grid(row=0, column=0, sticky="nsew")

        right = ctk.CTkFrame(body)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right.grid_columnconfigure(1, weight=1)

        self._add_slider(right, 0, self.t("field.frame_size"), "frame_size", 16, 512)
        self._add_slider(right, 1, self.t("field.frames"), "max_frames", 4, 120)
        self._add_slider(right, 2, self.t("field.delay"), "delay", 10, 300)

        ctk.CTkLabel(right, text=self.t("field.quality")).grid(row=3, column=0, sticky="w", padx=(12, 8), pady=6)
        quality = ctk.CTkSegmentedButton(
            right, values=["minimal", "balanced", "high"], command=lambda _v: self._refresh_settings()
        )
        quality.set("minimal")
        quality.grid(row=3, column=1, sticky="ew", padx=8, pady=6)
        self.quality_widget = quality

        ctk.CTkLabel(right, text=self.t("field.format")).grid(row=4, column=0, sticky="w", padx=(12, 8), pady=6)
        self.target_menu = ctk.CTkOptionMenu(
            right, values=sorted(TARGET_FORMATS), command=lambda _v: self._refresh_settings()
        )
        self.target_menu.set("tgs")
        self.target_menu.grid(row=4, column=1, sticky="ew", padx=8, pady=6)

        ctk.CTkLabel(right, text=self.t("field.name")).grid(row=5, column=0, sticky="w", padx=(12, 8), pady=6)
        self.name_entry = ctk.CTkEntry(right, textvariable=self.vars["name"])
        self.name_entry.grid(row=5, column=1, sticky="ew", padx=8, pady=6)

        ctk.CTkLabel(right, text=self.t("field.output")).grid(row=6, column=0, sticky="w", padx=(12, 8), pady=6)
        self.output_entry = ctk.CTkEntry(right, textvariable=self.vars["output"])
        self.output_entry.grid(row=6, column=1, sticky="ew", padx=8, pady=6)

        ctk.CTkLabel(right, text=self.t("field.fit")).grid(row=7, column=0, sticky="w", padx=(12, 8), pady=6)
        self.fit_menu = ctk.CTkOptionMenu(right, values=list(FIT_MODES), command=self._on_fit_change)
        self.fit_menu.set("contain")
        self.fit_menu.grid(row=7, column=1, sticky="ew", padx=8, pady=6)

        ctk.CTkLabel(right, text=self.t("field.background")).grid(row=8, column=0, sticky="w", padx=(12, 8), pady=6)
        background_row = ctk.CTkFrame(right, fg_color="transparent")
        background_row.grid(row=8, column=1, sticky="ew", padx=8, pady=6)
        background_row.grid_columnconfigure(0, weight=1)
        self.background_entry = ctk.CTkEntry(background_row, textvariable=self.vars["background"])
        self.background_entry.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(background_row, text="...", width=32, command=self._pick_background).grid(
            row=0, column=1, padx=(4, 0)
        )
        ctk.CTkButton(background_row, text="#", width=32, command=self._pick_colour).grid(row=0, column=2, padx=(4, 0))

        self.profile_label = ctk.CTkLabel(right, text=self.t("status.no_file"), anchor="w", justify="left")
        self.profile_label.grid(row=9, column=0, columnspan=2, sticky="ew", padx=12, pady=(12, 4))

        self.compat_label = ctk.CTkLabel(right, text="", anchor="w", justify="left", wraplength=380)
        self.compat_label.grid(row=10, column=0, columnspan=2, sticky="ew", padx=12)

        actions = ctk.CTkFrame(right, fg_color="transparent")
        actions.grid(row=11, column=0, columnspan=2, sticky="ew", padx=12, pady=12)
        actions.grid_columnconfigure(0, weight=1)
        self.run_btn = ctk.CTkButton(actions, text=self.t("action.convert"), height=44, command=self.start_conversion)
        self.run_btn.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(actions, text="ZIP", width=90, command=self.export_zip).grid(row=0, column=1, padx=(8, 0))
        ctk.CTkButton(actions, text=self.t("action.open_folder"), width=140, command=self.reveal_output).grid(
            row=0, column=2, padx=(8, 0)
        )

        self.status_label = ctk.CTkLabel(self, text=self.t("status.ready"), anchor="w")
        self.status_label.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 10))

    def _add_slider(self, parent, row, label, key, start, end) -> None:
        ctk.CTkLabel(parent, text=label).grid(row=row, column=0, sticky="w", padx=(12, 8), pady=6)
        value = ctk.CTkLabel(parent, text=str(self.vars[key].get()), width=48)
        value.grid(row=row, column=2, sticky="e", padx=(0, 12))
        self._slider_labels.setdefault(key, value)
        slider = ctk.CTkSlider(
            parent,
            from_=start,
            to=end,
            command=lambda v, k=key: (self.vars[k].set(int(v)), value.configure(text=str(int(v)))),
        )
        slider.set(self.vars[key].get())
        slider.grid(row=row, column=1, sticky="ew", padx=8, pady=6)

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-o>", lambda _e: self.add_files())
        self.bind("<Control-O>", lambda _e: self.add_files())
        self.bind("<Delete>", lambda _e: self.remove_selected())
        self.bind("<Control-Return>", lambda _e: self.start_conversion())
        self.bind("<Control-s>", lambda _e: self.export_zip())
        self.bind("<Control-S>", lambda _e: self.export_zip())
        self.bind("<Control-z>", lambda _e: self._reset_all())
        self.bind("<Control-Z>", lambda _e: self._reset_all())
        self.bind("<F1>", lambda _e: self._show_shortcuts())
        self.bind("<F5>", lambda _e: self._reload_preview())

    def _show_shortcuts(self) -> None:
        self.status_label.configure(text=self.t("status.shortcuts"))

    def _reload_preview(self) -> None:
        if self.selected is None:
            return
        index = self.queue.index(self.selected)
        self.select_index(index)

    def _track(self, delay_ms: int, callback) -> None:
        holder: dict[str, str] = {}

        def wrapper() -> None:
            self._after_ids.discard(str(holder.get("id")))
            callback()

        holder["id"] = self.after(delay_ms, wrapper)
        self._after_ids.add(str(holder["id"]))

    def _cancel_pending(self) -> None:
        for ident in list(self._after_ids):
            try:
                self.after_cancel(ident)
            except ValueError:
                pass
        self._after_ids.clear()

    def add_files(self) -> None:
        paths = filedialog.askopenfilenames(title=self.t("dialog.add_files"))
        self._enqueue(paths, base=None)

    def enable_dnd(self) -> bool:
        from .dnd import register

        ok = register(self, self._accept_external)
        self._log("info", self.t("dnd.ready" if ok else "dnd.unavailable"))
        return ok

    def _accept_external(self, paths: list[str]) -> None:
        files = [path for path in paths if os.path.isfile(path)]
        folders = [path for path in paths if os.path.isdir(path)]
        if files:
            self._enqueue(sorted(files), base=None)
        for folder in folders:
            self._enqueue_folder(folder)

    def _enqueue_folder(self, folder: str) -> None:
        found = []
        for root, _dirs, files in os.walk(folder):
            for name in files:
                found.append(os.path.join(root, name))
        self._enqueue(found, base=folder)

    def add_folder(self) -> None:
        folder = filedialog.askdirectory(title=self.t("menu.add_folder"))
        if not folder:
            return
        self._enqueue_folder(folder)

    def _enqueue(self, paths, base: str | None) -> None:
        added = 0
        for path in paths:
            rel = os.path.relpath(os.path.dirname(path), base) if base else ""
            if any(item.path == path for item in self.queue):
                continue
            self.queue.append(QueueItem(path=path, relative_subdir="" if rel == "." else rel))
            added += 1
        self._render_queue()
        self.status_label.configure(text=self.t("status.added", count=added))

    def clear_queue(self) -> None:
        self.queue.clear()
        self.selected = None
        self.profile = None
        self._render_queue()
        self.profile_label.configure(text=self.t("status.no_file"))
        self.compat_label.configure(text="")
        self.status_label.configure(text=self.t("status.cleared"))

    def remove_selected(self) -> None:
        if self.selected is None:
            return
        self.queue = [item for item in self.queue if item is not self.selected]
        self.selected = None
        self._render_queue()

    def _render_queue(self) -> None:
        for child in self.queue_scroll.winfo_children():
            child.destroy()
        self.queue_label.configure(text=self.t("queue.count", count=len(self.queue)))
        for index, item in enumerate(self.queue):
            button = ctk.CTkButton(
                self.queue_scroll,
                text=os.path.basename(item.path),
                anchor="w",
                fg_color="#2b2b2b",
                command=lambda i=index: self.select_index(i),
            )
            button.grid(row=index, column=0, sticky="ew", padx=4, pady=2)
        self.queue_scroll.grid_columnconfigure(0, weight=1)

    def select_index(self, index: int) -> None:
        if not 0 <= index < len(self.queue):
            return
        item = self.queue[index]
        self.selected = item
        self.vars["name"].set(os.path.splitext(item.display_name)[0])
        self.vars["target"].set(item.target)
        self.target_menu.set(item.target)
        try:
            self.profile = profile_of(item.path)
        except AnimaLeanError as exc:
            self.profile = None
            self.profile_label.configure(text=self.t("status.read_failed", error=exc))
            self._log("error", self.t("log.profile_error", error=exc))
            return
        size = os.path.getsize(item.path) if os.path.exists(item.path) else 0
        self.profile_label.configure(text=f"{item.display_name}\n{self.profile.describe()}")
        self.preview.set_properties(self.profile, item.path, size)
        self._load_preview(item.path)
        self._update_compatibility(item.target)
        self._log("info", self.t("log.selected", name=item.display_name))

    def _load_preview(self, path: str) -> None:
        def worker() -> None:
            from .preview import load_thumbnail

            thumb = load_thumbnail(path)
            self._call(self.preview.set_image, thumb)
            from .preview import load_filmstrip

            frames = load_filmstrip(path, limit=24)
            self._call(self._apply_filmstrip, frames)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_filmstrip(self, frames) -> None:
        self.filmstrip.load(frames, on_seek=self._on_frame_seek)

    def _show_crop(self, frame, box) -> None:
        from .preview import frame_to_image

        image = frame_to_image(frame)
        image.thumbnail((260, 180), Image.Resampling.LANCZOS)
        self.preview.set_image(image)
        self._log(
            "info",
            self.t("crop.done", left=box[0], top=box[1], right=box[2], bottom=box[3]),
        )

    def _on_frame_seek(self, index: int) -> None:
        if self.selected is None:
            return
        path = self.selected.path

        def worker() -> None:
            from .preview import load_frame_at

            image = load_frame_at(path, index)
            if image is not None:
                self._call(self.preview.set_image, image)

        threading.Thread(target=worker, daemon=True).start()

    def _show_result(self, produced: list[str]) -> None:
        image_output = next(
            (p for p in produced if Path(p).suffix.lower() in {".png", ".webp", ".gif", ".jpg", ".jpeg", ".bmp"}), None
        )
        if image_output is None:
            image_output = next(
                (p for p in produced if Path(p).suffix.lower() in {".mp4", ".avi", ".mov", ".mkv"}),
                None,
            )
        if image_output:
            self._load_preview(image_output)

    def _update_compatibility(self, target: str) -> None:
        if self.profile is None:
            self.compat_label.configure(text="")
            return
        from ..domain.matrix import evaluate

        result = evaluate(self.profile, target)
        if result.ok:
            self.compat_label.configure(text=f"\u2713 {self.t('status.compatible')}", text_color="#6dcf7a")
        else:
            self.compat_label.configure(text="✕ " + "; ".join(result.reasons), text_color="#d97070")

    def _refresh_settings(self) -> None:
        self.vars["quality"].set(self.quality_widget.get())
        self._update_compatibility(self.target_menu.get())

    def _collect_settings(self) -> ExportSettings:
        return ExportSettings(
            frame_size=max(16, int(self.vars["frame_size"].get())),
            max_frames=max(1, int(self.vars["max_frames"].get())),
            delay_ms=max(10, int(self.vars["delay"].get())),
            quality=self.vars["quality"].get(),
            fit=self.vars["fit"].get(),
            background=self.vars["background"].get() or None,
        )

    def _pick_background(self) -> None:
        path = filedialog.askopenfilename(title=self.t("field.background"))
        if path:
            self.vars["background"].set(path)
            self._refresh_preview_after_trim()

    def _pick_colour(self) -> None:
        from tkinter import colorchooser

        _rgb, code = colorchooser.askcolor(initialcolor="#ffffff", title=self.t("field.background"))
        if code:
            self.vars["background"].set(code)
            self._refresh_preview_after_trim()

    def _on_fit_change(self, mode: str) -> None:
        self.vars["fit"].set(mode)
        self._refresh_preview_after_trim()

    def _refresh_preview_after_trim(self) -> None:
        if self.selected is not None:
            self._reload_preview()

    def _sync_trim(self, start: int, end: int) -> None:
        self.vars["trim_start"].set(start)
        self.vars["trim_end"].set(end)
        self._refresh_preview_after_trim()

    def _auto_crop(self) -> None:
        from ..media.timeline import content_box, crop_frames, square_crop

        if self.selected is None:
            return
        path = self.selected.path
        limit = min(64, int(self.vars["max_frames"].get()))
        start, end = self.filmstrip.span

        def worker() -> None:
            try:
                decoded = decode_frames(path, max_frames=limit)
            except AnimaLeanError as exc:
                self._call(self._log, "error", str(exc))
                return
            frames = decoded.frames[start:end]
            if not frames:
                return
            height, width = frames[0].shape[:2]
            box = square_crop(content_box(frames), width, height)
            if box == (0, 0, width, height):
                self._call(self._log, "info", self.t("crop.nothing"))
                return
            cropped = crop_frames(frames, box)
            self._call(self._show_crop, cropped[0], box)

        threading.Thread(target=worker, daemon=True).start()

    def pick_output(self) -> None:
        folder = filedialog.askdirectory(title=self.t("field.output"))
        if folder:
            self.vars["output"].set(folder)

    def start_conversion(self) -> None:
        if self.busy:
            return
        if not self.queue:
            self.status_label.configure(text=self.t("status.empty"))
            return
        self.busy = True
        self.run_btn.configure(state="disabled", text=self.t("action.converting"))
        settings = self._collect_settings()
        target = self.target_menu.get()
        name = safe_filename(self.vars["name"].get())
        output = self.vars["output"].get()
        items = list(self.queue)
        threading.Thread(target=self._work, args=(items, settings, target, name, output), daemon=True).start()

    def _work(self, items, settings, target, name, output) -> None:
        started = time.perf_counter()
        produced: list[str] = []
        errors: list[str] = []
        for index, item in enumerate(items, start=1):
            self._call(self._set_status, f"[{index}/{len(items)}] {item.display_name}")
            directory = os.path.join(output, item.relative_subdir) if item.relative_subdir else output
            try:
                result = convert_file(
                    item.path, settings, output_dir=directory, target=target, name=name if len(items) == 1 else None
                )
                produced.extend(result.outputs)
            except (AnimaLeanError, OSError) as exc:
                errors.append(f"{item.display_name}: {exc}")
                self._call(self._log, "error", f"{item.display_name}: {exc}")
        elapsed = time.perf_counter() - started
        self._call(self._finished, produced, errors, elapsed)

    def _post(self, callback, *args, **kwargs) -> None:
        """Thread-safe: hand ``callback`` to the Tk loop from any thread."""
        self._inbox.put((callback, args, kwargs))

    _call = _post

    def _drain_inbox(self) -> None:
        try:
            while True:
                callback, args, kwargs = self._inbox.get_nowait()
                try:
                    callback(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001 - one bad callback must not kill the loop
                    if hasattr(self, "log_view"):
                        self.log_view.error(f"UI callback failed: {exc}")
        except queue.Empty:
            pass
        self._inbox_job = self.after(60, self._drain_inbox)

    def _set_status(self, text: str) -> None:
        self.status_label.configure(text=text)

    def _log(self, level: str, message: str) -> None:
        from .logs import append_log

        append_log(self.log_view, level, message)

    def _finished(self, produced: list[str], errors: list[str], elapsed: float) -> None:
        self.busy = False
        self._result = produced
        self.run_btn.configure(state="normal", text=self.t("action.convert"))
        total = sum(os.path.getsize(p) for p in produced if os.path.exists(p))
        source_bytes = sum(os.path.getsize(item.path) for item in self.queue if os.path.exists(item.path))
        savings = ""
        if source_bytes and total:
            change = (1 - total / source_bytes) * 100
            sign = "-" if change >= 0 else "+"
            savings = f" ({sign}{abs(change):.0f}%)"
        if errors:
            self.status_label.configure(text=self.t("status.errors", count=len(errors), first=errors[0]))
        else:
            self.status_label.configure(
                text=self.t("status.done", seconds=elapsed, files=len(produced), size=human_size(total)) + savings
            )
        self._last_size_text = human_size(total)
        self._show_result(produced)
        self._notify()

    def export_zip(self) -> None:
        if not self._result:
            self.status_label.configure(text=self.t("status.nothing_to_zip"))
            return
        folder = self.vars["output"].get()
        archive_path = os.path.join(folder, "animalens-bundle.zip")
        try:
            build_zip(self._result, archive_path, base_dir=folder)
        except OSError as exc:
            self.status_label.configure(text=self.t("status.zip_failed", error=exc))
            return
        self.status_label.configure(text=self.t("status.zip_done", size=human_size(os.path.getsize(archive_path))))

    def reveal_output(self) -> None:
        folder = self.vars["output"].get()
        if not os.path.isdir(folder):
            self.status_label.configure(text=self.t("status.no_output"))
            return
        open_in_file_manager(folder)

    def _on_notify_toggle(self) -> None:
        self.vars["notify"].set("on" if self.notify_widget.get() else "off")

    def _on_theme_change(self, mode: str) -> None:
        self.vars["theme"].set(mode)
        self._apply_theme()

    def _on_language_change(self, language: str) -> None:
        self.vars["language"].set(language)
        self.i18n.set_language(language)
        label = self.t("app.title")
        try:
            self.title(label)
        except Exception:  # noqa: BLE001 - Tk refuses non-BMP titles on some builds
            self.title(f"AnimaLean {__version__}")

    def _on_preset_change(self, preset_key: str) -> None:
        if preset_key not in PRESETS:
            return
        preset = get_preset(preset_key)
        settings = preset.settings
        self.vars["frame_size"].set(settings.frame_size)
        self.vars["max_frames"].set(settings.max_frames)
        self.vars["delay"].set(settings.delay_ms)
        self.vars["quality"].set(settings.quality.value)
        self.vars["target"].set(preset.target_format)
        self.quality_widget.set(settings.quality.value)
        self.target_menu.set(preset.target_format)
        self._refresh_slider_labels()
        self._refresh_settings()
        self._log(
            "info",
            self.t(
                "preset.applied",
                label=preset.label,
                width=preset.max_width,
                height=preset.max_height,
                size=human_size(preset.max_bytes),
            ),
        )

    def _refresh_slider_labels(self) -> None:
        for key, label in self._slider_labels.items():
            label.configure(text=str(self.vars[key].get()))

    def _notify(self) -> None:
        from .notify import flash_window, play_alert

        if self.vars.get("notify").get() == "on":
            play_alert(True)
            flash_window(self)

    def _reset_all(self) -> None:
        defaults = {
            "frame_size": 128,
            "max_frames": 20,
            "delay": 50,
            "quality": "minimal",
            "target": "tgs",
            "theme": "system",
            "accent": "blue",
            "language": "ru",
            "notify": "on",
            "fit": "contain",
            "trim_start": 0,
            "trim_end": 0,
            "background": "",
        }
        for key, value in defaults.items():
            self.vars[key].set(value)
        self.quality_widget.set("minimal")
        self.target_menu.set("tgs")
        self.fit_menu.set("contain")
        self.i18n.set_language("ru")
        self._refresh_slider_labels()
        self._apply_theme()
        self.status_label.configure(text=self.t("status.ready"))
        self._log("info", self.t("log.settings_reset"))

    def _restore_settings(self) -> None:
        saved = self.store.load()
        for key in (
            "frame_size",
            "max_frames",
            "delay",
            "quality",
            "output",
            "name",
            "target",
            "language",
            "theme",
            "accent",
            "notify",
            "fit",
            "trim_start",
            "trim_end",
            "background",
        ):
            if key in saved and saved[key] is not None:
                try:
                    self.vars[key].set(saved[key])
                except (ValueError, TypeError):
                    continue
        self.target_menu.set(self.vars["target"].get())
        self.quality_widget.set(self.vars["quality"].get())
        self.fit_menu.set(self.vars["fit"].get())
        self.i18n.set_language(self.vars["language"].get())
        self.language_widget.set(self.vars["language"].get())
        self.theme_widget.set(self.vars["theme"].get())
        if self.vars["notify"].get() == "on":
            self.notify_widget.select()
        else:
            self.notify_widget.deselect()

    def _check_updates(self) -> None:
        def worker() -> None:
            from ..updates import fetch_latest_release

            release = fetch_latest_release()
            if release is None:
                self._call(self._log, "info", self.t("update.offline"))
                return
            self._call(self._show_update, release)

        threading.Thread(target=worker, daemon=True).start()

    def _show_update(self, release) -> None:
        if not release.is_newer():
            self._log("info", self.t("update.latest", version=release.version))
            return
        self._log("info", self.t("update.available", version=release.version))
        if getattr(self, "update_bar", None) is not None:
            return
        self.update_bar = ctk.CTkButton(
            self,
            text=self.t("update.banner", version=release.version),
            fg_color="#3a6ea5",
            hover_color="#4a80bb",
            command=lambda: webbrowser.open(release.url or "https://github.com/suptewme/AnimaLean/releases"),
        )
        self.update_bar.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 12))

    def _on_close(self) -> None:
        try:
            self.store.save({key: var.get() for key, var in self.vars.items()})
        except Exception:  # noqa: BLE001 - closing must never raise
            pass
        self._cancel_pending()
        if self._inbox_job is not None:
            try:
                self.after_cancel(self._inbox_job)
            except ValueError:
                pass
        try:
            self.after_cancel(self._update_job)
        except (ValueError, AttributeError):
            pass
        try:
            self.destroy()
        except Exception:  # noqa: BLE001 - the interpreter may already be gone
            pass
