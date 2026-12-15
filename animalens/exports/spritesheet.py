"""Raster sprite-sheet assembly and palette extraction."""

from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

from ..domain.spritesheet import GridLayout, validate_grid

MAX_SHEET_PIXELS = 16384 * 16384


def valid_sheet_size(width: int, height: int) -> bool:
    return width * height <= MAX_SHEET_PIXELS


def build_sheet(
    frames: list[np.ndarray],
    layout: GridLayout,
    *,
    background: tuple[int, int, int, int] = (0, 0, 0, 0),
) -> np.ndarray:
    """Compose ``frames`` into one RGBA array using ``layout``."""
    sheet_w, sheet_h = layout.sheet_size
    if not valid_sheet_size(sheet_w, sheet_h):
        raise ValueError(f"sprite sheet {sheet_w}×{sheet_h} exceeds the safety limit")
    sheet = np.zeros((sheet_h, sheet_w, 4), dtype=np.uint8)
    sheet[:, :] = background
    for frame, (x, y) in zip(frames, layout.offsets(), strict=False):
        tile = _resize_tile(frame, layout.frame_width, layout.frame_height)
        sheet[y : y + tile.shape[0], x : x + tile.shape[1]] = tile
    return sheet


def _resize_tile(frame: np.ndarray, width: int, height: int) -> np.ndarray:
    if frame.ndim == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGRA)
    elif frame.shape[2] == 3:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
    if frame.shape[0] == height and frame.shape[1] == width:
        return frame
    return cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)


def save_sheet(frames: list[np.ndarray], path: str, layout: GridLayout, *, palette_size: int | None = None) -> str:
    sheet = build_sheet(frames, layout)
    rgba = cv2.cvtColor(sheet, cv2.COLOR_BGRA2RGBA)
    image = Image.fromarray(rgba, "RGBA")
    if palette_size:
        image = image.quantize(colors=palette_size, method=Image.Quantize.FASTOCTREE)
    image.save(path, optimize=True, compress_level=9)
    return path


def quantise_rgb_buffer(rgb: np.ndarray, colours: int) -> tuple[np.ndarray, np.ndarray]:
    """Quantise an HxWx3 RGB array, using the native kernel when available."""
    from .. import accel

    contiguous = np.ascontiguousarray(rgb[..., :3], dtype=np.uint8)
    result = accel.quantise_rgb(contiguous.tobytes(), colours)
    indices = np.frombuffer(result.indices, np.uint8).reshape(contiguous.shape[:2])
    palette = np.frombuffer(result.palette, np.uint8).reshape(-1, 3)
    return indices, palette


def sheet_for(frames: list[np.ndarray], tile_w: int, tile_h: int) -> GridLayout:
    from .. import accel

    columns, rows = accel.optimal_grid(len(frames), tile_w, tile_h)
    return validate_grid(columns, rows, len(frames), tile_w, tile_h)


def manual_sheet(frames: list[np.ndarray], columns: int, rows: int, tile_w: int, tile_h: int) -> GridLayout:
    return validate_grid(columns, rows, len(frames), tile_w, tile_h)


def dominant_colours(frames: list[np.ndarray], limit: int = 10) -> list[str]:
    """Return up to ``limit`` hex colours ordered by frequency across all frames."""
    frequency: dict[tuple[int, int, int], int] = {}
    for frame in frames:
        rgb = frame[:, :, ::-1] if frame.ndim == 3 and frame.shape[2] >= 3 else frame
        rgb = rgb[:, :, :3].astype(np.uint8).reshape(-1, 3)
        quantised = (rgb // 32) * 32
        colours, counts = np.unique(quantised, axis=0, return_counts=True)
        for colour, count in zip(colours.tolist(), counts.tolist(), strict=False):
            key = (colour[0], colour[1], colour[2])
            frequency[key] = frequency.get(key, 0) + count
    top = sorted(frequency.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return ["#{:02x}{:02x}{:02x}".format(*colour) for colour, _ in top]
