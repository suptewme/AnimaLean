"""Frame filmstrip with start/end trim sliders."""

from __future__ import annotations

from collections.abc import Callable

import customtkinter as ctk
from PIL import Image

THUMB_SIZE = (56, 56)
MAX_STRIP = 80


class Filmstrip(ctk.CTkFrame):
    """Shows decoded frames as thumbnails and keeps a trim window."""

    def __init__(self, master, **kwargs) -> None:
        super().__init__(master, **kwargs)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._photos: list[ctk.CTkImage] = []
        self._on_seek: Callable[[int], None] | None = None
        self.on_change: Callable[[int, int], None] | None = None
        self.on_crop: Callable[[], None] | None = None
        self.crop_text = ""
        self.total = 0

        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=0, column=0, sticky="ew", padx=6, pady=(6, 0))
        controls.grid_columnconfigure(1, weight=1)
        controls.grid_columnconfigure(3, weight=1)
        self.start_label = ctk.CTkLabel(controls, text="1", width=44)
        self.start_label.grid(row=0, column=0)
        self.start_slider = ctk.CTkSlider(controls, from_=0, to=1, command=self._on_start)
        self.start_slider.grid(row=0, column=1, sticky="ew", padx=6)
        self.end_label = ctk.CTkLabel(controls, text="1", width=44)
        self.end_label.grid(row=0, column=2)
        self.end_slider = ctk.CTkSlider(controls, from_=0, to=1, command=self._on_end)
        self.end_slider.grid(row=0, column=3, sticky="ew", padx=6)

        self.strip = ctk.CTkScrollableFrame(self, orientation="horizontal", height=90)
        self.strip.grid(row=1, column=0, sticky="nsew", padx=6, pady=6)

        self.crop_btn = ctk.CTkButton(self, text="", command=self._request_crop)
        self.crop_btn.grid(row=2, column=0, sticky="ew", padx=6, pady=(0, 6))

    def load(self, frames: list[Image.Image], on_seek: Callable[[int], None] | None = None) -> None:
        for child in self.strip.winfo_children():
            child.destroy()
        self._photos.clear()
        self._on_seek = on_seek
        self.total = len(frames)
        for index, image in enumerate(frames[:MAX_STRIP]):
            thumb = image.copy()
            thumb.thumbnail(THUMB_SIZE, Image.Resampling.BILINEAR)
            photo = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=thumb.size)
            self._photos.append(photo)
            button = ctk.CTkButton(
                self.strip,
                image=photo,
                text="",
                width=THUMB_SIZE[0] + 8,
                height=THUMB_SIZE[1] + 8,
                fg_color="transparent",
                command=lambda i=index: self._seek(i),
            )
            button.grid(row=0, column=index, padx=2)
        self.start_slider.configure(to=max(1, self.total - 1))
        self.end_slider.configure(to=max(1, self.total))
        self.start_slider.set(0)
        self.end_slider.set(max(1, self.total))
        self.crop_btn.configure(text=self.crop_text)
        self._refresh_labels()

    @property
    def span(self) -> tuple[int, int]:
        start = int(self.start_slider.get())
        end = int(self.end_slider.get())
        if end <= start:
            end = min(self.total, start + 1)
        return start, end

    def set_span(self, start: int, end: int) -> None:
        self.start_slider.set(max(0, int(start)))
        self.end_slider.set(max(1, int(end)))
        self._refresh_labels()

    def _refresh_labels(self) -> None:
        start, end = self.span
        self.start_label.configure(text=str(start + 1))
        self.end_label.configure(text=str(end))

    def _notify(self) -> None:
        self._refresh_labels()
        if self.on_change is not None:
            self.on_change(*self.span)

    def _on_start(self, value: float) -> None:
        start = int(value)
        if start >= int(self.end_slider.get()):
            self.end_slider.set(min(self.total, start + 1))
        self._notify()

    def _on_end(self, value: float) -> None:
        end = int(value)
        if end <= int(self.start_slider.get()):
            self.start_slider.set(max(0, end - 1))
        self._notify()

    def _seek(self, index: int) -> None:
        if self._on_seek is not None:
            self._on_seek(index)

    def _request_crop(self) -> None:
        if self.on_crop is not None:
            self.on_crop()
