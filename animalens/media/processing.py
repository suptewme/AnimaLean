"""Frame-level transforms used by the exporter and the live preview."""

from __future__ import annotations

import cv2
import numpy as np


def ensure_bgra(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 2:
        return cv2.cvtColor(frame, cv2.COLOR_GRAY2BGRA)
    if frame.shape[2] == 4:
        return frame
    return cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)


def letterbox(frame: np.ndarray, width: int, height: int) -> np.ndarray:
    """Scale ``frame`` into ``width×height`` preserving aspect, centring on transparency."""
    canvas = np.zeros((height, width, 4), dtype=np.uint8)
    h, w = frame.shape[:2]
    if h == 0 or w == 0:
        return canvas
    scale = min(width / w, height / h)
    new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
    resized = cv2.resize(ensure_bgra(frame), (new_w, new_h), interpolation=cv2.INTER_AREA)
    x0 = (width - new_w) // 2
    y0 = (height - new_h) // 2
    canvas[y0 : y0 + new_h, x0 : x0 + new_w] = resized
    return canvas


def fit_frame(frame: np.ndarray, width: int, height: int, mode: str = "contain") -> np.ndarray:
    """Place ``frame`` inside ``width×height`` using one of the :class:`Fit` modes.

    ``contain`` keeps the aspect ratio and pads with transparency, ``cover``
    fills the cell and crops the overflow, ``stretch`` ignores the ratio.
    """
    source = ensure_bgra(frame)
    h, w = source.shape[:2]
    if h == 0 or w == 0:
        return np.zeros((height, width, 4), dtype=np.uint8)
    if mode == "stretch":
        return cv2.resize(source, (width, height), interpolation=cv2.INTER_AREA)
    if mode == "cover":
        scale = max(width / w, height / h)
        new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
        resized = cv2.resize(source, (new_w, new_h), interpolation=cv2.INTER_AREA)
        x0 = max(0, (new_w - width) // 2)
        y0 = max(0, (new_h - height) // 2)
        return resized[y0 : y0 + height, x0 : x0 + width].copy()
    return letterbox(source, width, height)


def fit_size(width: int, height: int, limit: int) -> tuple[int, int]:
    if width <= 0 or height <= 0:
        return limit, limit
    scale = min(limit / width, limit / height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def normalise_fps(frames: list[np.ndarray], delays: list[int], target_fps: int) -> tuple[list[np.ndarray], list[int]]:
    """Drop or keep frames so the sequence plays at roughly ``target_fps``."""
    if not frames or target_fps <= 0:
        return frames, delays
    source_fps = 1000.0 / max(1, int(np.median(delays))) if delays else 0.0
    if source_fps <= 0 or source_fps <= target_fps:
        return frames, [int(1000 / target_fps)] * len(frames)
    step = max(1, round(source_fps / target_fps))
    return frames[::step], [int(1000 / target_fps)] * len(frames[::step])
