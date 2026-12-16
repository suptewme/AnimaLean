"""Timeline trim for clips: pick the visible span of frames and of the canvas."""

from __future__ import annotations

import cv2
import numpy as np

from .. import accel
from ..domain import AnimaLeanError


def clamp_span(start: int, end: int, total: int) -> tuple[int, int]:
    """Return a valid ``(start, end)`` pair with ``end`` exclusive inside ``[0, total]``."""
    if total <= 0:
        return (0, 0)
    start = max(0, min(int(start), total - 1))
    end = max(start + 1, min(int(end), total))
    return (start, end)


def trim_frames(frames: list[np.ndarray], start: int, end: int) -> list[np.ndarray]:
    """Slice ``frames`` to ``[start, end)`` and refuse empty results."""
    begin, stop = clamp_span(start, end, len(frames))
    if not frames:
        raise AnimaLeanError("clip is empty")
    return list(frames[begin:stop])


def _bgra_to_bytes(frames: list[np.ndarray]) -> bytes:
    return b"".join(cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA).tobytes() for frame in frames)


def content_box(frames: list[np.ndarray], threshold: int = 1) -> tuple[int, int, int, int]:
    """Bounding box shared by every frame, exclusive maxima.

    ``threshold`` drops nearly transparent pixels that only carry soft shadows,
    which keeps the crop tight on sticker animations.
    """
    if not frames:
        return (0, 0, 0, 0)
    height, width = frames[0].shape[:2]
    union: tuple[int, int, int, int] | None = None
    for frame in frames:
        if frame.ndim == 2:
            alpha = frame
        elif frame.shape[2] == 4:
            alpha = frame[:, :, 3]
        else:
            alpha = np.full(frame.shape[:2], 255, dtype=np.uint8)
        if threshold > 1:
            alpha = np.where(alpha >= threshold, 255, 0).astype(np.uint8)
        rgba = np.zeros((height, width, 4), dtype=np.uint8)
        rgba[:, :, 3] = alpha
        box = accel.alpha_bounds([rgba.tobytes()], width, height)
        if box == (0, 0, 0, 0):
            continue
        union = (
            box
            if union is None
            else (min(union[0], box[0]), min(union[1], box[1]), max(union[2], box[2]), max(union[3], box[3]))
        )
    return union or (0, 0, 0, 0)


def square_crop(box: tuple[int, int, int, int], width: int, height: int) -> tuple[int, int, int, int]:
    """Expand ``box`` into the largest square that fits the canvas."""
    min_x, min_y, max_x, max_y = box
    side = max(max_x - min_x, max_y - min_y)
    if side <= 0:
        return (0, 0, width, height)
    side = min(side, width, height)
    centre_x = (min_x + max_x) // 2
    centre_y = (min_y + max_y) // 2
    left = max(0, min(centre_x - side // 2, width - side))
    top = max(0, min(centre_y - side // 2, height - side))
    return (left, top, left + side, top + side)


def crop_frames(frames: list[np.ndarray], box: tuple[int, int, int, int]) -> list[np.ndarray]:
    left, top, right, bottom = box
    if right <= left or bottom <= top:
        return list(frames)
    return [frame[top:bottom, left:right].copy() for frame in frames]
