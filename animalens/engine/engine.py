"""High-level conversion pipeline used by the GUI, the CLI and batch mode."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from .. import accel
from ..domain import ExportSettings, MediaProfile
from ..exports import (
    save_apng,
    save_avif,
    save_gif,
    save_sheet,
    save_svg,
    save_video,
    save_webp,
)
from ..formats import (
    AnimationMeta,
    build_angular,
    build_css,
    build_godot,
    build_html,
    build_json_base64,
    build_react,
    build_sprite_json,
    build_svelte,
    build_unity,
    build_vue,
    encode_png_data_uri,
    write_json,
    write_lottie,
)
from ..media.background import apply_background
from ..media.frames import Frames, decode_frames
from ..media.processing import fit_frame, normalise_fps

LOTTIE_TARGETS = frozenset({"tgs", "lottie"})
SHEET_TARGETS = frozenset({"spritesheet", "css", "html", "react", "vue", "svelte", "angular", "godot", "unity"})
CODE_TARGETS = {
    "css": (".css", build_css),
    "html": (".html", build_html),
    "react": (".jsx", build_react),
    "vue": (".vue", build_vue),
    "svelte": (".svelte", build_svelte),
    "angular": (".component.ts", build_angular),
    "godot": (".gd", build_godot),
    "unity": (".cs", build_unity),
}

SUPPORTED_TARGETS = frozenset(
    {
        "tgs",
        "lottie",
        "spritesheet",
        "css",
        "html",
        "react",
        "vue",
        "svelte",
        "angular",
        "godot",
        "unity",
        "webp",
        "svg",
        "avif",
        "json_base64",
        "gif",
        "apng",
        "mp4",
    }
)


@dataclass(slots=True)
class ConversionResult:
    source: str
    target: str
    outputs: list[str] = field(default_factory=list)
    frame_count: int = 0
    total_bytes: int = 0

    @property
    def ok(self) -> bool:
        return bool(self.outputs)

    def add(self, path: str | None) -> None:
        if not path or not os.path.exists(path):
            return
        self.outputs.append(path)
        self.total_bytes += os.path.getsize(path)


def _stem(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


def _timed_frames(decoded: Frames, settings: ExportSettings) -> tuple[list, int]:
    frames, delays = normalise_fps(
        decoded.frames, [decoded.delay_ms] * len(decoded.frames), settings.target_fps if settings.target_fps else 0
    )
    delay = delays[0] if delays else settings.delay_ms
    return frames, delay


def convert_file(
    source: str, settings: ExportSettings, *, output_dir: str, target: str, name: str | None = None
) -> ConversionResult:
    """Convert ``source`` to ``target`` inside ``output_dir``.

    The function never mutates its inputs and raises a typed ``AnimaLeanError``
    subclass for any recoverable problem.
    """
    if target not in SUPPORTED_TARGETS:
        from ..domain import UnsupportedFormatError

        raise UnsupportedFormatError(target)

    settings.validate()
    name = name or _stem(source)
    decoded = decode_frames(source, max_frames=settings.max_frames)
    if decoded.empty:
        from ..domain import DecodeError

        raise DecodeError(f"no frames decoded from {source}")

    frames, delay = _timed_frames(decoded, settings)
    frames = [fit_frame(frame, settings.frame_size, settings.frame_size, settings.fit.value) for frame in frames]
    frames = apply_background(frames, settings.background)
    columns, rows = accel.optimal_grid(len(frames), settings.frame_size, settings.frame_size)
    meta = AnimationMeta(
        name=name,
        frame_count=len(frames),
        width=settings.frame_size,
        height=settings.frame_size,
        delay_ms=delay,
        columns=columns,
        rows=rows,
    )

    os.makedirs(output_dir, exist_ok=True)
    result = ConversionResult(source=source, target=target, frame_count=len(frames))

    def output(suffix: str) -> str:
        return os.path.join(output_dir, f"{name}{suffix}")

    if target in LOTTIE_TARGETS:
        encoded = [encode_png_data_uri(frame, meta.width, meta.height) for frame in frames]
        suffix = ".tgs" if target == "tgs" else ".json"
        result.add(write_lottie(encoded, meta, output(suffix)))
        return result
    if target == "json_base64":
        encoded = [encode_png_data_uri(frame, meta.width, meta.height) for frame in frames]
        result.add(write_json(build_json_base64(encoded, meta), output("_base64.json")))
        return result
    if target in SHEET_TARGETS:
        sheet_path = output("_sprite.png")
        result.add(save_sheet(frames, sheet_path, columns, rows, palette_size=settings.effective_palette_size))
        sheet_name = os.path.basename(sheet_path)
        if target == "spritesheet":
            result.add(write_json(build_sprite_json(meta, sheet_name), output("_data.json")))
            return result
        suffix, builder = CODE_TARGETS[target]
        path = output(suffix)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(builder(meta, sheet_name))
        result.add(path)
        return result
    if target == "gif":
        result.add(save_gif(frames, output(".gif"), delay))
    elif target == "apng":
        result.add(save_apng(frames, output(".png"), delay))
    elif target == "webp":
        result.add(save_webp(frames, output(".webp"), delay))
    elif target == "svg":
        result.add(save_svg(frames, output(".svg"), delay))
    elif target == "avif":
        result.add(save_avif(frames, output(".avif"), delay))
    elif target == "mp4":
        audio = source if settings.preserve_audio else None
        result.add(save_video(frames, output(".mp4"), 1000.0 / delay, audio_from=audio))

    return result


def profile_of(source: str) -> MediaProfile:
    from ..media.frames import describe

    return describe(source)
