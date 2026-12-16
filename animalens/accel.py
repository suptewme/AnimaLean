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


def engine_info() -> dict[str, Any]:
    return {
        "native": USING_NATIVE,
        "version": NATIVE_VERSION,
        "backend": "rust+rayon" if USING_NATIVE else "python",
    }
