"""Accelerated kernel bridge.

Every hot path has a pure-Python reference implementation. When the compiled
``animalens_core`` extension is present these calls are routed through it; when
it is missing (fresh clone, CI without a Rust toolchain, unusual platform) the
package keeps working with the Python versions.

The switch is never silent: :data:`USING_NATIVE` is exported for the GUI and the
CLI so the user knows which engine is active.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

try:  # pragma: no cover - exercised only when the extension is built
    from . import animalens_core as _core  # type: ignore[attr-defined]

    USING_NATIVE = True
    NATIVE_VERSION = getattr(_core, "__version__", "unknown")
except ImportError:  # pragma: no cover - default in CI
    _core = None
    USING_NATIVE = False
    NATIVE_VERSION = ""

MAX_COLUMNS = 64


def _py_optimal_grid(frame_count: int, frame_width: int, frame_height: int) -> tuple[int, int]:
    import math

    if frame_count <= 0:
        raise ValueError("frame_count must be positive")
    best: tuple[int, int] | None = None
    best_score = (frame_count + 1, float("inf"))
    for columns in range(1, min(frame_count, MAX_COLUMNS) + 1):
        rows = math.ceil(frame_count / columns)
        empty = columns * rows - frame_count
        aspect = (columns * frame_width) / max(1, rows * frame_height)
        skew = abs(math.log(aspect))
        score = (empty, skew)
        if score < best_score:
            best_score = score
            best = (columns, rows)
    return best if best else (1, frame_count)


def optimal_grid(frame_count: int, frame_width: int = 1, frame_height: int = 1) -> tuple[int, int]:
    if _core is not None:
        return tuple(_core.optimal_grid(frame_count, frame_width, frame_height, MAX_COLUMNS))
    return _py_optimal_grid(frame_count, frame_width, frame_height)


def pack_offsets(
    columns: int, rows: int, frame_count: int, frame_width: int, frame_height: int
) -> list[tuple[int, int]]:
    if _core is not None:
        return list(_core.pack_offsets(columns, rows, frame_count, frame_width, frame_height))
    if columns < 1 or rows < 1:
        raise ValueError("columns and rows must be positive")
    if columns * rows < frame_count:
        raise ValueError("grid is too small for the frame count")
    return [((index % columns) * frame_width, (index // columns) * frame_height) for index in range(frame_count)]


def content_hash(path: str) -> str:
    if _core is not None:
        return _core.blake3_hex(path)
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def content_hashes(paths: list[str]) -> list[str | None]:
    if _core is not None:
        return list(_core.blake3_hex_many(paths))
    results: list[str | None] = []
    for path in paths:
        try:
            results.append(content_hash(path))
        except OSError:
            results.append(None)
    return results


@dataclass(frozen=True, slots=True)
class QuantiseResult:
    indices: bytes
    palette: bytes


def quantise_rgb(rgb: bytes, colours: int) -> QuantiseResult:
    """Reduce an RGB byte buffer to ``colours`` indexed entries."""
    if _core is not None:
        indices, palette = _core.quantise_rows(rgb, colours)
        return QuantiseResult(indices=bytes(indices), palette=bytes(palette))
    return _py_quantise(rgb, colours)


def _py_quantise(rgb: bytes, colours: int) -> QuantiseResult:
    from collections import Counter

    if len(rgb) % 3:
        raise ValueError("buffer length must be a multiple of 3")
    if not 2 <= colours <= 256:
        raise ValueError("colours must be between 2 and 256")
    counts: Counter[tuple[int, int, int]] = Counter()
    for index in range(0, len(rgb), 3):
        counts[(rgb[index], rgb[index + 1], rgb[index + 2])] += 1
    ordered = counts.most_common(colours)
    palette = [colour for colour, _ in ordered]
    lookup = {colour: i for i, colour in enumerate(palette)}
    indices = bytearray(len(rgb) // 3)
    for pixel, index in enumerate(range(0, len(rgb), 3)):
        key = (rgb[index], rgb[index + 1], rgb[index + 2])
        if key not in lookup:
            lookup[key] = _nearest(palette, key)
        indices[pixel] = lookup[key]
    flat = bytes(channel for colour in palette for channel in colour)
    return QuantiseResult(indices=bytes(indices), palette=flat)


def _nearest(palette: list[tuple[int, int, int]], colour: tuple[int, int, int]) -> int:
    best, best_distance = 0, None
    for index, candidate in enumerate(palette):
        distance = sum((a - b) ** 2 for a, b in zip(candidate, colour, strict=True))
        if best_distance is None or distance < best_distance:
            best, best_distance = index, distance
    return best


def _py_resize_rgba(rgba: bytes, width: int, height: int, out_width: int, out_height: int) -> bytes:
    if width <= 0 or height <= 0 or out_width <= 0 or out_height <= 0:
        raise ValueError("image dimensions must be positive")
    if len(rgba) != width * height * 4:
        raise ValueError(f"expected {width * height * 4} bytes for RGBA data, got {len(rgba)}")
    x_map = [(x * width // out_width) for x in range(out_width)]
    out = bytearray(out_width * out_height * 4)
    for y in range(out_height):
        source_y = min(y * height // out_height, height - 1)
        source_row = source_y * width * 4
        row_start = y * out_width * 4
        for x, source_x in enumerate(x_map):
            src = source_row + source_x * 4
            dst = row_start + x * 4
            out[dst : dst + 4] = rgba[src : src + 4]
    return bytes(out)


def resize_rgba(rgba: bytes, width: int, height: int, out_width: int, out_height: int) -> bytes:
    """Nearest-neighbour resize of a flat RGBA buffer."""
    if _core is not None and hasattr(_core, "resize_rgba"):
        return bytes(_core.resize_rgba(rgba, width, height, out_width, out_height))
    return _py_resize_rgba(rgba, width, height, out_width, out_height)


def montage_rgba(
    frames: list[bytes], frame_width: int, frame_height: int, columns: int, rows: int
) -> tuple[bytes, int, int]:
    """Place equally sized RGBA frames into a ``columns x rows`` transparent canvas."""
    if columns <= 0 or rows <= 0:
        raise ValueError("grid must be non-empty")
    if not frames:
        raise ValueError("no frames supplied")
    if _core is not None and hasattr(_core, "montage_rgba"):
        data, canvas_width, canvas_height = _core.montage_rgba(frames, frame_width, frame_height, columns, rows)
        return bytes(data), int(canvas_width), int(canvas_height)
    stride = frame_width * 4
    canvas_width = frame_width * columns
    canvas_height = frame_height * rows
    canvas = bytearray(canvas_width * canvas_height * 4)
    for index, frame in enumerate(frames[: columns * rows]):
        if len(frame) != frame_width * frame_height * 4:
            raise ValueError("frame size does not match the declared dimensions")
        column, row = index % columns, index // columns
        for line in range(frame_height):
            src = line * stride
            dst_y = row * frame_height + line
            dst = (dst_y * canvas_width + column * frame_width) * 4
            canvas[dst : dst + stride] = frame[src : src + stride]
    return bytes(canvas), canvas_width, canvas_height


def alpha_bounds(frames: list[bytes], width: int, height: int) -> tuple[int, int, int, int]:
    """Union bounding box of visible pixels across ``frames`` (exclusive maxima)."""
    if width <= 0 or height <= 0:
        raise ValueError("image dimensions must be positive")
    if not frames:
        return (0, 0, 0, 0)
    if _core is not None and hasattr(_core, "alpha_bounds"):
        return tuple(int(v) for v in _core.alpha_bounds(frames, width, height))  # type: ignore[return-value]
    min_x, min_y, max_x, max_y = width, height, 0, 0
    for frame in frames:
        if len(frame) != width * height * 4:
            raise ValueError(f"expected {width * height * 4} bytes, got {len(frame)}")
        alphas = frame[3::4]
        for y in range(height):
            row_start = y * width
            row = alphas[row_start : row_start + width]
            if not any(row):
                continue
            left = next(x for x, value in enumerate(row) if value)
            right = left
            for x in range(width - 1, left - 1, -1):
                if row[x]:
                    right = x + 1
                    break
            min_x = min(min_x, left)
            max_x = max(max_x, right)
            min_y = min(min_y, y)
            max_y = max(max_y, y + 1)
    if max_x <= min_x or max_y <= min_y:
        return (0, 0, 0, 0)
    return (min_x, min_y, max_x, max_y)


def engine_info() -> dict[str, Any]:
    return {
        "native": USING_NATIVE,
        "version": NATIVE_VERSION,
        "backend": "rust+rayon" if USING_NATIVE else "python",
    }
