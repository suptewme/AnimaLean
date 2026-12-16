"""Preview widgets: first-frame thumbnail, source properties and animated previews.

All image work happens in the background; only small PIL images are handed to
Tk, so a 4K source never keeps a full frame alive in the UI thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import customtkinter as ctk
from PIL import Image

from ..domain import MediaProfile
from .utils import human_size


@dataclass(slots=True)
class PreviewInfo:
    thumbnail: Image.Image | None
    size_bytes: int


def load_thumbnail(path: str, size: tuple[int, int] = (260, 180)) -> Image.Image | None:
    """Return a downscaled RGBA thumbnail of the first frame, or ``None``."""
    from ..media.frames import decode_frames

    try:
        decoded = decode_frames(path, max_frames=1)
    except Exception:  # noqa: BLE001 - a broken file should not crash the UI
        return None
    if decoded.empty:
        return None
    frame = decoded.frames[0]
    import cv2

    rgba = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA) if frame.shape[2] == 4 else cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
    image = Image.fromarray(rgba, "RGBA")
    image.thumbnail(size, Image.Resampling.LANCZOS)
    return image


def frame_to_image(frame) -> Image.Image:
    """Convert a decoded BGRA/BGR frame into a PIL image."""
    import cv2
    import numpy as np

    if frame.ndim == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGRA)
    rgba = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA) if frame.shape[2] == 4 else cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
    return Image.fromarray(np.ascontiguousarray(rgba), "RGBA")


def load_filmstrip(path: str, limit: int = 24, size: tuple[int, int] = (56, 56)) -> list[Image.Image]:
    """Evenly spaced thumbnails across the whole clip."""
    from ..media.frames import decode_frames

    try:
        decoded = decode_frames(path, max_frames=max(limit, 1))
    except Exception:  # noqa: BLE001 - a broken file should not crash the UI
        return []
    images: list[Image.Image] = []
    for frame in decoded.frames[:limit]:
        try:
            images.append(frame_to_image(frame))
        except Exception:  # noqa: BLE001 - skip odd frame layouts
            continue
    return images


def load_frame_at(path: str, index: int, size: tuple[int, int] = (260, 180)) -> Image.Image | None:
    """Thumbnail of frame ``index``; falls back to the first frame."""
    from ..media.frames import decode_frames

    try:
        decoded = decode_frames(path, max_frames=max(index + 1, 1))
    except Exception:  # noqa: BLE001
        return None
    if decoded.empty:
        return None
    frame = decoded.frames[min(index, len(decoded.frames) - 1)]
    image = frame_to_image(frame)
    image.thumbnail(size, Image.Resampling.LANCZOS)
    return image


class PreviewPanel(ctk.CTkFrame):
    def __init__(self, master, **kwargs) -> None:
        super().__init__(master, **kwargs)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.image_label = ctk.CTkLabel(self, text="Превью появится здесь", fg_color="#111111", corner_radius=8)
        self.image_label.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self._photo: ctk.CTkImage | None = None

        self.props = ctk.CTkTextbox(self, height=110)
        self.props.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 6))
        self.props.configure(state="disabled")

    def set_image(self, image: Image.Image | None) -> None:
        if image is None:
            self.image_label.configure(image="", text="Не удалось прочитать превью")
            self._photo = None
            return
        photo = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
        self.image_label.configure(image=photo, text="")
        self._photo = photo

    def set_properties(self, profile: MediaProfile | None, path: str | None = None, size_bytes: int = 0) -> None:
        self.props.configure(state="normal")
        self.props.delete("1.0", "end")
        if profile is None:
            self.props.insert("end", "Нет данных")
        else:
            rows = [
                ("Файл", Path(path).name if path else "—"),
                ("Тип", profile.source_type.value),
                ("Разрешение", f"{profile.width}×{profile.height}"),
                ("Кадры", str(profile.frame_count)),
                ("FPS", f"{profile.fps:.2f}" if profile.fps else "—"),
                ("Длительность", f"{profile.duration:.2f} с" if profile.duration else "—"),
                ("Альфа", "да" if profile.has_alpha else "нет"),
                ("Размер", human_size(size_bytes) if size_bytes else "—"),
            ]
            self.props.insert("end", "\n".join(f"{key}: {value}" for key, value in rows))
        self.props.configure(state="disabled")
