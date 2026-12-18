"""Vector output: the first frame as SVG, or every frame embedded as an animated SVG."""

from __future__ import annotations

import os

import cv2
import numpy as np

from .. import accel
from ..domain import ExportError


def _rgba_buffer(frame: np.ndarray) -> tuple[bytes, int, int]:
    """Frames cross the bridge as RGBA, whatever the source channel count."""
    height, width = frame.shape[:2]
    if frame.ndim == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    if frame.shape[2] == 4:
        rgba = np.ascontiguousarray(frame[:, :, [2, 1, 0, 3]])
    else:
        rgba = np.ascontiguousarray(frame[:, :, [2, 1, 0]])
    return rgba.tobytes(), width, height


def build_svg(frames: list[np.ndarray], delay_ms: int = 50) -> str:
    """Embed frames as PNG images inside SVG; cycle their visibility with SMIL."""
    if not frames:
        raise ExportError("cannot build SVG from an empty animation")
    height, width = frames[0].shape[:2]
    buffers = [_rgba_buffer(frame) for frame in frames]
    return accel.svg_document(buffers, width, height, delay_ms, len(frames) > 1)


def save_svg(frames: list[np.ndarray], path: str, delay_ms: int = 50) -> str:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    document = build_svg(frames, delay_ms)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(document)
    return path
