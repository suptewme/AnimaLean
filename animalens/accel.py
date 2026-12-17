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
import os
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


def write_gif(frames: list[bytes], width: int, height: int, delay_ms: int, path: str) -> int:
    """Encode RGBA frames into a looping GIF; returns the byte size."""
    if _core is not None and hasattr(_core, "write_gif"):
        return int(_core.write_gif(frames, width, height, delay_ms, path, 255))
    return _py_anim_write(frames, width, height, delay_ms, path, gif=True)


def write_apng(frames: list[bytes], width: int, height: int, delay_ms: int, path: str) -> int:
    """Encode RGBA frames into a looping APNG; returns the byte size."""
    if _core is not None and hasattr(_core, "write_apng"):
        return int(_core.write_apng(frames, width, height, delay_ms, path))
    return _py_anim_write(frames, width, height, delay_ms, path, gif=False)


def _py_anim_write(frames: list[bytes], width: int, height: int, delay_ms: int, path: str, *, gif: bool) -> int:
    from PIL import Image

    if not frames:
        raise ValueError("no frames to write")
    images = [Image.frombytes("RGBA", (width, height), frame) for frame in frames]
    images[0].save(
        path,
        format="GIF" if gif else "PNG",
        save_all=True,
        append_images=images[1:],
        duration=delay_ms,
        loop=0,
    )
    return os.path.getsize(path)


def write_sheet_png(
    frames: list[bytes],
    width: int,
    height: int,
    columns: int,
    rows: int,
    path: str,
    palette_size: int = 0,
) -> str:
    """Compose RGBA tiles into a grid and write the sheet PNG."""
    if _core is not None and hasattr(_core, "write_sheet_png"):
        _core.write_sheet_png(frames, width, height, columns, rows, path, palette_size)
        return path
    from PIL import Image

    canvas = grid_rgba(frames, width, height, columns, rows)
    image = Image.frombytes("RGBA", (width * columns, height * rows), canvas)
    if palette_size:
        image = image.quantize(colors=palette_size)
    image.save(path, optimize=True)
    return path


def png_data_uri(rgba: bytes, width: int, height: int) -> str:
    """``data:image/png;base64,...`` for a raw RGBA buffer."""
    if _core is not None and hasattr(_core, "png_data_uri"):
        return str(_core.png_data_uri(rgba, width, height))
    import base64
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.frombytes("RGBA", (width, height), rgba).save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def extract_base64_images(text: bytes, limit: int = 64) -> list[tuple[str, int, bytes]]:
    """``(kind, offset, data)`` for every embedded image in a JSON blob."""
    if _core is not None and hasattr(_core, "extract_base64_images"):
        return [
            (str(kind), int(offset), bytes(data)) for kind, offset, data in _core.extract_base64_images(text, limit)
        ]
    return _py_base64_images(text, limit)


def extract_first_base64_image(text: bytes) -> tuple[str, int, bytes] | None:
    if _core is not None and hasattr(_core, "extract_first_base64_image"):
        found = _core.extract_first_base64_image(text)
        if found is None:
            return None
        kind, offset, data = found
        return str(kind), int(offset), bytes(data)
    found = _py_base64_images(text, 1)
    return found[0] if found else None


def _py_base64_images(text: bytes, limit: int) -> list[tuple[str, int, bytes]]:
    import base64
    import re

    pattern = re.compile(rb"[A-Za-z0-9+/]{64,}")
    out: list[tuple[str, int, bytes]] = []
    for match in pattern.finditer(text):
        run = match.group(0)
        pad = (-len(run)) % 4
        try:
            raw = base64.b64decode(run + b"=" * pad)
        except ValueError:
            continue
        kind = sniff_bytes(raw)
        if kind in {"png", "jpeg", "gif", "webp"}:
            out.append((kind, match.start(), raw))
            if len(out) >= limit:
                break
    return out


def even_indices(total: int, count: int) -> list[int]:
    """Evenly spaced frame indices including both ends."""
    if _core is not None and hasattr(_core, "even_indices"):
        return [int(i) for i in _core.even_indices(total, count)]
    if total <= 0:
        raise ValueError("even_indices: empty source")
    if count <= 0 or total == 1:
        return [0] * max(0, count)
    return [round(i * (total - 1) / (count - 1)) for i in range(count)]


def median_delay(delays: list[int], fallback: int = 50) -> int:
    if _core is not None and hasattr(_core, "median_delay"):
        return int(_core.median_delay([int(d) for d in delays], int(fallback)))
    if not delays:
        return fallback
    ordered = sorted(delays)
    return int(ordered[len(ordered) // 2])


def delay_for_fps(fps: float, fallback: int = 50) -> int:
    if _core is not None and hasattr(_core, "delay_for_fps"):
        return int(_core.delay_for_fps(float(fps), int(fallback)))
    if fps <= 0:
        return max(1, fallback)
    return max(1, round(1000.0 / fps))


def sample_step(total_frames: int, max_frames: int) -> int:
    if _core is not None and hasattr(_core, "sample_step"):
        return int(_core.sample_step(int(total_frames), int(max_frames)))
    if total_frames <= 0 or max_frames <= 0:
        return 1
    return max(1, total_frames // max_frames)


def tile_offsets(frame_count: int, columns: int, tile_w: int, tile_h: int) -> list[tuple[int, int]]:
    """Top-left corner of every frame on a sheet with ``columns`` columns."""
    if _core is not None and hasattr(_core, "tile_offsets"):
        return [
            (int(x), int(y)) for x, y in _core.tile_offsets(int(frame_count), int(columns), int(tile_w), int(tile_h))
        ]
    if columns <= 0:
        return []
    return [((i % columns) * tile_w, (i // columns) * tile_h) for i in range(frame_count)]


def plan_grid(frame_count: int, frame_width: int, frame_height: int, max_columns: int = 64) -> tuple[int, int]:
    """Fewest empty cells first, then the squarest sheet."""
    if _core is not None and hasattr(_core, "plan_grid"):
        columns, rows = _core.plan_grid(int(frame_count), int(frame_width), int(frame_height), int(max_columns))
        return int(columns), int(rows)
    if frame_count <= 0:
        raise ValueError("frame_count must be positive")
    return _py_optimal_grid(frame_count, frame_width, frame_height)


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
    """Why a target cannot be offered for a source; empty when it can."""
    if _core is not None and hasattr(_core, "compatibility_reasons"):
        return [
            str(reason)
            for reason in _core.compatibility_reasons(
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
        ]
    reasons: list[str] = []
    if requires_animation and not is_animated:
        reasons.append("source is not animated")
    if not allows_still and source_kind == "static_image" and not is_animated:
        reasons.append("needs animation")
    if needs_alpha and not has_alpha and source_kind == "vector":
        reasons.append("vector sources are rasterised later; alpha depends on background")
    if is_vector and rejects_vector_still and not is_animated:
        reasons.append("vector stills should be exported as SVG")
    if source_kind == "json" and not accepts_json:
        reasons.append("JSON sources can only be re-exported as JSON")
    return reasons


def fit_inside(width: int, height: int, box_width: int, box_height: int, *, limit_one: bool = True) -> tuple[int, int]:
    """Largest size that fits the box with the source aspect ratio."""
    if _core is not None and hasattr(_core, "fit_inside"):
        w, h = _core.fit_inside(int(width), int(height), int(box_width), int(box_height), bool(limit_one))
        return int(w), int(h)
    if width <= 0 or height <= 0:
        return box_width, box_height
    scale = min(box_width / width, box_height / height, 1.0 if limit_one else float("inf"))
    return max(1, round(width * scale)), max(1, round(height * scale))


def byte_overflow_message(size_bytes: int, limit_bytes: int) -> str:
    """Human-readable overshoot of a hard size limit."""
    if _core is not None and hasattr(_core, "byte_overflow_message"):
        return str(_core.byte_overflow_message(int(size_bytes), int(limit_bytes)))
    overflow = size_bytes / limit_bytes - 1 if limit_bytes else 0.0
    return f"{size_bytes} bytes exceed the {limit_bytes} byte limit by {overflow:.0%}"


def clamp_span(start: int, end: int, total: int) -> tuple[int, int]:
    """Valid ``(start, end)`` with ``end`` exclusive inside ``[0, total]``."""
    if _core is not None and hasattr(_core, "clamp_span"):
        begin, stop = _core.clamp_span(int(start), int(end), int(total))
        return int(begin), int(stop)
    if total <= 0:
        return (0, 0)
    begin = max(0, min(int(start), total - 1))
    stop = max(begin + 1, min(int(end), total))
    return begin, stop


def parse_colour(value: str) -> tuple[int, int, int] | None:
    """``#rrggbb`` or ``#rgb`` as ``(r, g, b)``; ``None`` for bad input."""
    if _core is not None and hasattr(_core, "parse_colour"):
        return _core.parse_colour(value)
    text = value.strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return None
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except ValueError:
        return None


def fit_size(width: int, height: int, limit: int) -> tuple[int, int]:
    if _core is not None and hasattr(_core, "fit_size"):
        w, h = _core.fit_size(int(width), int(height), int(limit))
        return int(w), int(h)
    if width <= 0 or height <= 0:
        return limit, limit
    scale = min(limit / width, limit / height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def fps_step(delays: list[int], target_fps: int) -> tuple[int, int]:
    """``(frame step, delay_ms)`` for resampling to ``target_fps``."""
    if _core is not None and hasattr(_core, "fps_step"):
        step, delay = _core.fps_step([int(d) for d in delays], int(target_fps))
        return int(step), int(delay)
    delay = max(1, 1000 // max(1, target_fps))
    if not delays or target_fps <= 0:
        return 1, delay
    medium = median_delay(delays, 1)
    source_fps = 1000.0 / max(1, medium)
    if source_fps <= target_fps:
        return 1, delay
    return max(1, round(source_fps / target_fps)), delay


def engine_info() -> dict[str, Any]:
    return {
        "native": USING_NATIVE,
        "version": NATIVE_VERSION,
        "backend": "rust+rayon" if USING_NATIVE else "python",
    }


def sniff_bytes(head: bytes) -> str:
    """Format key for a file head; identical results with or without the kernel."""
    if _core is not None and hasattr(_core, "sniff_bytes"):
        return str(_core.sniff_bytes(head))
    return _py_sniff(head)


def _py_sniff(head: bytes) -> str:
    from .media.sniff_fallback import classify

    return classify(head)


def parse_version(text: str) -> tuple[int, ...]:
    """``v1.4.2`` to ``(1, 4, 2)``; trailing junk is dropped."""
    if _core is not None and hasattr(_core, "parse_version"):
        return tuple(int(part) for part in _core.parse_version(text))
    parts: list[int] = []
    for chunk in text.strip().lstrip("vV").split("."):
        digits = ""
        for char in chunk:
            if not char.isdigit():
                break
            digits += char
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts) if parts else (0,)


def version_is_newer(candidate: str, current: str) -> bool:
    if _core is not None and hasattr(_core, "version_is_newer"):
        return bool(_core.version_is_newer(candidate, current))
    left, right = parse_version(candidate), parse_version(current)
    width = max(len(left), len(right))
    return left + (0,) * (width - len(left)) > right + (0,) * (width - len(right))


def clean_alpha(rgba: bytes, width: int, height: int) -> bytes:
    """Zero the colour of fully transparent pixels."""
    if _core is not None and hasattr(_core, "clean_alpha"):
        return bytes(_core.clean_alpha(rgba, width, height))
    out = bytearray(rgba)
    for i in range(0, len(out), 4):
        if out[i + 3] == 0:
            out[i] = out[i + 1] = out[i + 2] = 0
    return bytes(out)


def flatten_rgba(frames: list[bytes], width: int, height: int, colour: tuple[int, int, int]) -> list[bytes]:
    """Composite RGBA frames over an RGB background, alpha forced to 255."""
    if _core is not None and hasattr(_core, "flatten_rgba"):
        red, green, blue = colour
        return [bytes(f) for f in _core.flatten_rgba(frames, width, height, red, green, blue)]
    red, green, blue = colour
    out: list[bytes] = []
    for frame in frames:
        if len(frame) != width * height * 4:
            raise ValueError("frame size does not match the declared dimensions")
        buffer = bytearray(len(frame))
        for i in range(0, len(frame), 4):
            alpha = frame[i + 3]
            keep = 255 - alpha
            buffer[i] = (frame[i + 2] * alpha + blue * keep) // 255
            buffer[i + 1] = (frame[i + 1] * alpha + green * keep) // 255
            buffer[i + 2] = (frame[i] * alpha + red * keep) // 255
            buffer[i + 3] = 255
        out.append(bytes(buffer))
    return out


def pad_rgba(rgba: bytes, width: int, height: int, pad: int, top: int, left: int) -> bytes:
    """Copy a frame onto a transparent canvas ``pad`` pixels larger on each side."""
    if _core is not None and hasattr(_core, "pad_rgba"):
        return bytes(_core.pad_rgba(rgba, width, height, pad, top, left))
    out_width = width + pad * 2
    out = bytearray((width + pad * 2) * (height + pad * 2) * 4)
    for y in range(height):
        dst = ((top + y) * out_width + left) * 4
        out[dst : dst + width * 4] = rgba[y * width * 4 : (y + 1) * width * 4]
    return bytes(out)


def grid_rgba(
    frames: list[bytes],
    frame_width: int,
    frame_height: int,
    columns: int,
    rows: int,
    background: tuple[int, int, int, int] = (0, 0, 0, 0),
) -> bytes:
    """Compose same-sized RGBA frames into a grid on a filled canvas."""
    if _core is not None and hasattr(_core, "grid_rgba"):
        return bytes(_core.grid_rgba(frames, frame_width, frame_height, columns, rows, background))
    return montage_rgba(frames, frame_width, frame_height, columns, rows)[0]


def index_plane(rgba: bytes, width: int, height: int, palette: list[tuple[int, int, int]]) -> bytes:
    """Nearest-colour lookup of every pixel against ``palette``."""
    if _core is not None and hasattr(_core, "index_plane"):
        data, _used = _core.index_plane(rgba, width, height, palette, 1)
        return bytes(data)
    out = bytearray(width * height)
    for i in range(width * height):
        r, g, b = rgba[i * 4 + 2], rgba[i * 4 + 1], rgba[i * 4]
        best, best_d = 0, None
        for index, (pr, pg, pb) in enumerate(palette):
            distance = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
            if best_d is None or distance < best_d:
                best, best_d = index, distance
        out[i] = best
    return bytes(out)
