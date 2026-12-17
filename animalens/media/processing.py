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
    """BGR(A) frame → RGBA buffer; buffers cross the kernel in that order."""
    bgra = ensure_bgra(frame)
    return np.ascontiguousarray(bgra[:, :, [2, 1, 0, 3]])


def _from_rgba(data: bytes, width: int, height: int) -> np.ndarray:
    """Kernel RGBA output → BGR(A) frame."""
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
    tile = _resize_bgra(frame, max(1, round(w * scale)), max(1, round(h * scale)))
    return _compose_on_canvas(tile, width, height)


def _compose_on_canvas(tile: np.ndarray, width: int, height: int) -> np.ndarray:
    """Centre ``tile`` on a transparent canvas, clipping any overflow."""
    tile_height, tile_width = tile.shape[:2]
    x0 = (width - tile_width) // 2
    y0 = (height - tile_height) // 2
    canvas = np.zeros((height, width, 4), dtype=np.uint8)
    dst_x0, dst_y0 = max(0, x0), max(0, y0)
    src_x0, src_y0 = max(0, -x0), max(0, -y0)
    columns = min(tile_width - src_x0, width - dst_x0)
    rows = min(tile_height - src_y0, height - dst_y0)
    if columns > 0 and rows > 0:
        canvas[dst_y0 : dst_y0 + rows, dst_x0 : dst_x0 + columns] = tile[
            src_y0 : src_y0 + rows, src_x0 : src_x0 + columns
        ]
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
