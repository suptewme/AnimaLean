"""Vector output: the first frame as SVG, or every frame embedded as an animated SVG."""

from __future__ import annotations

import base64
import io
import os

import cv2
import numpy as np
from PIL import Image

from ..domain import ExportError


def _png_uri(frame: np.ndarray) -> str:
    if frame.ndim == 3 and frame.shape[2] == 4:
        image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA), "RGBA")
    else:
        image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), "RGB")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def _svg_document(width: int, height: int, body: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
        f"{body}</svg>\n"
    )


def build_svg(frames: list[np.ndarray], delay_ms: int = 50) -> str:
    """Embed frames as PNG images inside SVG; cycle their visibility with SMIL."""
    if not frames:
        raise ExportError("cannot build SVG from an empty animation")
    height, width = frames[0].shape[:2]
    total = len(frames) * max(delay_ms, 1)
    step = max(delay_ms, 1)

    def one(index: int, frame: np.ndarray) -> str:
        if len(frames) == 1:
            return f'  <image xlink:href="{_png_uri(frame)}" width="{width}" height="{height}" />\n'
        hole = index / len(frames)
        values = "visible;hidden;visible" if index == 0 else "hidden;visible;hidden"
        return (
            f'  <image xlink:href="{_png_uri(frame)}" width="{width}" height="{height}" '
            f'visibility="{1.0 if index == 0 else 0.0:.6f}">\n'
            '    <animate attributeName="visibility" '
            f'values="{values}" '
            f'keyTimes="0;{hole:.6f};{min(1.0, hole + step / total):.6f}" '
            f'dur="{total}ms" repeatCount="indefinite" />\n'
            "  </image>\n"
        )

    body = "".join(one(index, frame) for index, frame in enumerate(frames))
    return _svg_document(width, height, body)


def save_svg(frames: list[np.ndarray], path: str, delay_ms: int = 50) -> str:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(build_svg(frames, delay_ms))
    return path
