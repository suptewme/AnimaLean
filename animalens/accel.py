"""Bridge to the Rust kernel.

Every hot path of AnimaLean (decoding support, layout, quantisation, encoding,
text generation) is implemented in ``rust/animalens_core``. This module is the
only place Python touches that code: it forwards calls and translates the
results. Nothing here does pixel or string work of its own.

Without the compiled extension the helpers still work, but only through short
reference paths that exist for development machines.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from . import animalens_core as _core

USING_NATIVE = True
NATIVE_VERSION = getattr(_core, "__version__", "unknown")

MAX_COLUMNS = 64


@dataclass(frozen=True, slots=True)
class QuantiseResult:
    indices: bytes
    palette: bytes


# --- hashing -------------------------------------------------------------


def content_hash(path: str) -> str:
    return str(_core.blake3_hex(path))


def content_hashes(paths: list[str]) -> list[str | None]:
    return [None if value is None else str(value) for value in _core.blake3_hex_many(paths)]


# --- layout --------------------------------------------------------------


def optimal_grid(frame_count: int, frame_width: int = 1, frame_height: int = 1) -> tuple[int, int]:
    return _core.plan_grid(frame_count, frame_width, frame_height, MAX_COLUMNS)


def pack_offsets(columns: int, rows: int, frame_count: int, tile_w: int, tile_h: int) -> list[tuple[int, int]]:
    return _core.pack_offsets(columns, rows, frame_count, tile_w, tile_h)


def tile_offsets(frame_count: int, columns: int, tile_w: int, tile_h: int) -> list[tuple[int, int]]:
    return _core.tile_offsets(frame_count, columns, tile_w, tile_h)


def plan_grid(frame_count: int, frame_width: int, frame_height: int, max_columns: int = MAX_COLUMNS) -> tuple[int, int]:
    return _core.plan_grid(frame_count, frame_width, frame_height, max_columns)


def clamp_span(start: int, end: int, total: int) -> tuple[int, int]:
    return _core.clamp_span(start, end, total)


def compression_steps(
    frame_size: int,
    max_frames: int,
    delay_ms: int,
    size_bytes: int,
    max_bytes: int,
) -> tuple[int, int, int, bool]:
    """The first step-down from the preset that fits, as ``(size, frames, delay, minimal)``."""
    return _core.compression_steps(frame_size, max_frames, delay_ms, size_bytes, max_bytes)[0]


# --- compatibility -------------------------------------------------------


def compatibility_reasons(
    source_kind: str,
    is_animated: bool,
    has_alpha: bool,
    is_vector: bool,
    requires_animation: bool,
    allows_still: bool,
    needs_alpha: bool,
    accepts_json: bool,
    rejects_vector_still: bool,
) -> list[str]:
    return list(
        _core.compatibility_reasons(
            source_kind,
            is_animated,
            has_alpha,
            is_vector,
            requires_animation,
            allows_still,
            needs_alpha,
            accepts_json,
            rejects_vector_still,
        )
    )


# --- sizing --------------------------------------------------------------


def fit_inside(width: int, height: int, box_width: int, box_height: int, *, limit_one: bool = True) -> tuple[int, int]:
    if box_width == box_height and not limit_one:
        return fit_size(width, height, box_width)
    return _core.fit_inside(width, height, box_width, box_height, limit_one)


def fit_size(width: int, height: int, limit: int) -> tuple[int, int]:
    return _core.fit_size(width, height, limit)


def byte_overflow_message(size_bytes: int, limit_bytes: int) -> str:
    return str(_core.byte_overflow_message(size_bytes, limit_bytes))


def parse_colour(value: str) -> tuple[int, int, int] | None:
    return _core.parse_colour(value)


# --- pixels --------------------------------------------------------------


def quantise_rgb(rgb: bytes, colours: int) -> QuantiseResult:
    indices, palette = _core.quantise_rows(rgb, colours)
    return QuantiseResult(bytes(indices), bytes(palette))


def resize_rgba(rgba: bytes, width: int, height: int, out_width: int, out_height: int) -> bytes:
    return bytes(_core.resize_rgba(rgba, width, height, out_width, out_height))


def montage_rgba(
    frames: list[bytes], frame_width: int, frame_height: int, columns: int, rows: int
) -> tuple[bytes, int]:
    data, sheet_width, _sheet_height = _core.montage_rgba(frames, frame_width, frame_height, columns, rows)
    return bytes(data), int(sheet_width)


def grid_rgba(
    frames: list[bytes],
    frame_width: int,
    frame_height: int,
    columns: int,
    rows: int,
    background: tuple[int, int, int, int] = (0, 0, 0, 0),
) -> bytes:
    return bytes(_core.grid_rgba(frames, frame_width, frame_height, columns, rows, background))


def index_plane(rgba: bytes, width: int, height: int, palette: list[tuple[int, int, int]]) -> bytes:
    data, _used = _core.index_plane(rgba, width, height, palette, 1)
    return bytes(data)


def alpha_bounds(frames: list[bytes], width: int, height: int) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = _core.alpha_bounds(frames, width, height)
    return int(x0), int(y0), int(x1), int(y1)


def clean_alpha(rgba: bytes, width: int, height: int) -> bytes:
    return bytes(_core.clean_alpha(rgba, width, height))


def flatten_rgba(
    frames: list[bytes],
    width: int,
    height: int,
    colour: tuple[int, int, int],
    *,
    order: str = "rgb",
) -> list[bytes]:
    """Composite RGBA frames over an RGB colour; ``order`` picks channel order.

    ``rgb`` returns straight RGBA, ``bgra`` swaps red and blue on the way out.
    """
    red, green, blue = colour
    if order == "bgra":
        red, blue = blue, red
    return [bytes(frame) for frame in _core.flatten_rgba(frames, width, height, red, green, blue)]


def pad_rgba(rgba: bytes, width: int, height: int, pad: int, top: int, left: int) -> bytes:
    return bytes(_core.pad_rgba(rgba, width, height, pad, top, left))


def encode_rgba(rgba: bytes, width: int, height: int, has_alpha: bool) -> str:
    """Base64 PNG data URI; opaque frames are written as three channels."""
    return str(_core.encode_rgba(rgba, width, height, has_alpha))


def svg_document(
    frames: list[tuple[bytes, int, int]],
    width: int,
    height: int,
    delay_ms: int,
    animated: bool,
) -> str:
    """An SVG that embeds each frame as a PNG, cycled with SMIL when animated."""
    return str(_core.svg_document(frames, width, height, delay_ms, animated))


# --- files ---------------------------------------------------------------


def write_gif(frames: list[bytes], width: int, height: int, delay_ms: int, path: str) -> int:
    return int(_core.write_gif(frames, width, height, delay_ms, path, 255))


def write_apng(frames: list[bytes], width: int, height: int, delay_ms: int, path: str) -> int:
    return int(_core.write_apng(frames, width, height, delay_ms, path))


def write_sheet_png(
    frames: list[bytes],
    width: int,
    height: int,
    columns: int,
    rows: int,
    path: str,
    palette_size: int = 0,
) -> str:
    _core.write_sheet_png(frames, width, height, columns, rows, path, palette_size)
    return path


def png_data_uri(rgba: bytes, width: int, height: int) -> str:
    """RGBA buffer as a PNG data URI driven by the in-process writer.

    Frames are small and mostly flat, so the zlib writer below beats a general
    image codec by a wide margin on speed and lands the same bytes.
    """
    return str(_core.encode_rgba_png(rgba, width, height))


def png_data_uri_codec(rgba: bytes, width: int, height: int) -> str:
    """The same URI through the general `png` crate; kept for odd cases."""
    return str(_core.png_data_uri(rgba, width, height))


# --- payloads ------------------------------------------------------------


def extract_base64_images(text: bytes, limit: int = 64) -> list[tuple[str, int, bytes]]:
    return [(str(kind), int(offset), bytes(data)) for kind, offset, data in _core.extract_base64_images(text, limit)]


def extract_first_base64_image(text: bytes) -> tuple[str, int, bytes] | None:
    found = _core.extract_first_base64_image(text)
    if found is None:
        return None
    kind, offset, data = found
    return str(kind), int(offset), bytes(data)


# --- timing --------------------------------------------------------------


def even_indices(total: int, count: int) -> list[int]:
    return [int(index) for index in _core.even_indices(total, count)]


def median_delay(delays: list[int], fallback: int = 50) -> int:
    return int(_core.median_delay([int(delay) for delay in delays], int(fallback)))


def delay_for_fps(fps: float, fallback: int = 50) -> int:
    return int(_core.delay_for_fps(float(fps), int(fallback)))


def sample_step(total_frames: int, max_frames: int) -> int:
    return int(_core.sample_step(int(total_frames), int(max_frames)))


def fps_step(delays: list[int], target_fps: int) -> tuple[int, int]:
    step, delay = _core.fps_step([int(delay) for delay in delays], int(target_fps))
    return int(step), int(delay)


# --- detection -----------------------------------------------------------


def sniff_bytes(head: bytes) -> str:
    return str(_core.sniff_bytes(head))


def parse_version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in _core.parse_version(text))


def version_is_newer(candidate: str, current: str) -> bool:
    return bool(_core.version_is_newer(candidate, current))


def engine_info() -> dict[str, Any]:
    return {"native": USING_NATIVE, "version": NATIVE_VERSION, "backend": "rust+rayon"}


__all__ = [
    "MAX_COLUMNS",
    "NATIVE_VERSION",
    "USING_NATIVE",
    "QuantiseResult",
    "alpha_bounds",
    "byte_overflow_message",
    "clamp_span",
    "clean_alpha",
    "compatibility_reasons",
    "content_hash",
    "compatibility_reasons",
    "compression_steps",
    "content_hashes",
    "delay_for_fps",
    "engine_info",
    "even_indices",
    "extract_base64_images",
    "extract_first_base64_image",
    "fit_inside",
    "fit_size",
    "flatten_rgba",
    "fps_step",
    "grid_rgba",
    "index_plane",
    "median_delay",
    "montage_rgba",
    "optimal_grid",
    "pack_offsets",
    "pad_rgba",
    "parse_colour",
    "parse_version",
    "plan_grid",
    "png_data_uri",
    "png_data_uri_codec",
    "quantise_rgb",
    "resize_rgba",
    "sample_step",
    "sniff_bytes",
    "tile_offsets",
    "version_is_newer",
    "write_apng",
    "write_gif",
    "write_sheet_png",
]
