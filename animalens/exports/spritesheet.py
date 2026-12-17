"""Raster sprite-sheet assembly and palette extraction."""

from __future__ import annotations

import cv2
import numpy as np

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
    """Compose ``frames`` into one RGBA array using ``layout`` (native grid)."""
    from .. import accel

    sheet_w, sheet_h = layout.sheet_size
    if not valid_sheet_size(sheet_w, sheet_h):
        raise ValueError(f"sprite sheet {sheet_w}×{sheet_h} exceeds the safety limit")
    tiles = [_tile_to_rgba(frame, layout.frame_width, layout.frame_height) for frame in frames]
    canvas = accel.grid_rgba(
        [tile.tobytes() for tile in tiles],
        layout.frame_width,
        layout.frame_height,
        layout.columns,
        layout.rows,
        background,
    )
    sheet = np.frombuffer(canvas, dtype=np.uint8).reshape(sheet_h, sheet_w, 4)
    return cv2.cvtColor(sheet, cv2.COLOR_RGBA2BGRA)


def _tile_to_rgba(frame: np.ndarray, width: int, height: int) -> np.ndarray:
    """Resize and convert one frame to exactly ``width × height`` RGBA."""
    if frame.ndim == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGRA)
    elif frame.shape[2] == 3:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
    if frame.shape[0] != height or frame.shape[1] != width:
        frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
    return np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA))


def save_sheet(
    frames: list[np.ndarray],
    path: str,
    columns: int,
    rows: int,
    *,
    palette_size: int | None = None,
) -> str:
    """Compose and write the sheet PNG; quantisation happens in the kernel."""
    from .. import accel

    tile_h, tile_w = frames[0].shape[:2]
    layout = validate_grid(columns, rows, len(frames), tile_w, tile_h)
    if not valid_sheet_size(*layout.sheet_size):
        raise ValueError("sprite sheet exceeds the safety limit")
    tiles = [_tile_to_rgba(frame, tile_w, tile_h) for frame in frames]
    accel.write_sheet_png([tile.tobytes() for tile in tiles], tile_w, tile_h, columns, rows, path, palette_size or 0)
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
    from collections import Counter

    from .. import accel

    frequency: Counter[tuple[int, int, int]] = Counter()
    for frame in frames:
        rgb = frame[:, :, ::-1] if frame.ndim == 3 and frame.shape[2] >= 3 else frame
        rgb = np.ascontiguousarray(rgb[:, :, :3], dtype=np.uint8)
        quantised = accel.index_plane(rgb.tobytes(), rgb.shape[1], rgb.shape[0], _COARSE_PALETTE)
        candidates, counts = np.unique(np.frombuffer(quantised, np.uint8), return_counts=True)
        for index, count in zip(candidates.tolist(), counts.tolist(), strict=False):
            frequency[_COARSE_PALETTE[index]] += count
    top = frequency.most_common(limit)
    return ["#{:02x}{:02x}{:02x}".format(*colour) for colour, _ in top]


def _coarse_palette() -> list[tuple[int, int, int]]:
    return [(r, g, b) for r in range(16, 256, 32) for g in range(16, 256, 32) for b in range(16, 256, 32)]


_COARSE_PALETTE = _coarse_palette()
