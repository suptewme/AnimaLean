"""AVIF stills and animations through Pillow's libavif plugin."""

from __future__ import annotations

import os

import cv2
import numpy as np
from PIL import Image

from ..domain import ExportError


def avif_available() -> bool:
    try:
        Image.init()
        return "AVIF" in Image.registered_extensions().values()
    except Exception:  # noqa: BLE001 - broken Pillow plugin registry
        return False


def _to_image(frame: np.ndarray) -> Image.Image:
    if frame.ndim == 2:
        return Image.fromarray(frame, "L")
    if frame.shape[2] == 4:
        return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA), "RGBA")
    return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), "RGB")


def save_avif(frames: list[np.ndarray], path: str, delay_ms: int = 50, quality: int = 80) -> str:
    """Write a single still or a looping animation; needs Pillow with libavif."""
    if not frames:
        raise ExportError("cannot write an empty AVIF")
    if not avif_available():
        raise ExportError("this Pillow build has no AVIF support (upgrade Pillow to 11.3+)")
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    images = [_to_image(frame) for frame in frames]
    first, rest = images[0], images[1:]
    options = {"quality": int(max(1, min(100, quality)))}
    try:
        if rest:
            first.save(
                path,
                format="AVIF",
                save_all=True,
                append_images=rest,
                duration=max(10, int(delay_ms)),
                loop=0,
                **options,
            )
        else:
            first.save(path, format="AVIF", **options)
    except OSError as exc:
        raise ExportError(f"cannot write AVIF: {exc}") from exc
    return path
