"""Frame-level transforms used by the exporter and the live preview."""

from __future__ import annotations

import cv2
import numpy as np

from .. import accel


def ensure_bgra(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 2:
        return cv2.cvtColor(frame, cv2.COLOR_GRAY2BGRA)
    if frame.shape[2] == 4:
        return frame
    return cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)


def _to_rgba(frame: np.ndarray) -> np.ndarray:
    return np.ascontiguousarray(ensure_bgra(frame)[:, :, [2, 1, 0, 3]])


def _from_rgba(data: bytes, width: int, height: int) -> np.ndarray:
    rgba = np.frombuffer(data, dtype=np.uint8).reshape(height, width, 4)
    return np.ascontiguousarray(rgba[:, :, [2, 1, 0, 3]])


def _resize_bgra(frame: np.ndarray, width: int, height: int) -> np.ndarray:
    """Resize through the kernel; the buffers cross as RGBA."""
    data = _to_rgba(frame)
    out = accel.resize_rgba(data.tobytes(), frame.shape[1], frame.shape[0], width, height)
    return _from_rgba(out, width, height)


def letterbox(frame: np.ndarray, width: int, height: int) -> np.ndarray:
    """Scale ``frame`` into ``width×height`` preserving aspect, centring on transparency."""
    h, w = frame.shape[:2]
    if h == 0 or w == 0:
        return np.zeros((height, width, 4), dtype=np.uint8)
    scale = min(width / w, height / h)
    new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
    resized = _to_rgba(_resize_bgra(frame, new_w, new_h))
    x0 = (width - new_w) // 2
    y0 = (height - new_h) // 2
    canvas = np.frombuffer(accel.pad_rgba(resized.tobytes(), new_w, new_h, 0, y0, x0), dtype=np.uint8)
    return _from_rgba(canvas.tobytes(), width, height)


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
        return _resize_bgra(source, width, height)
    if mode == "cover":
        scale = max(width / w, height / h)
        new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
        resized = _resize_bgra(source, new_w, new_h)
        x0 = (new_w - width) // 2
        y0 = (new_h - height) // 2
        return resized[y0 : y0 + height, x0 : x0 + width].copy()
    return letterbox(source, width, height)


def fit_size(width: int, height: int, limit: int) -> tuple[int, int]:
    return accel.fit_size(width, height, limit)


def normalise_fps(frames: list[np.ndarray], delays: list[int], target_fps: int) -> tuple[list[np.ndarray], list[int]]:
    """Drop or keep frames so the sequence plays at roughly ``target_fps``."""
    if not frames or target_fps <= 0:
        return frames, delays
    step, delay = accel.fps_step(delays, target_fps)
    kept = frames[::step]
    return kept, [delay] * len(kept)
