"""High-level conversion pipeline used by the GUI, the CLI and batch mode."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from ..domain import ExportSettings, MediaProfile
from ..exports import (
    save_apng,
    save_avif,
    save_gif,
    save_sheet,
    save_svg,
    save_video,
    save_webp,
    sheet_for,
)
from ..formats import (
    AnimationMeta,
    build_android,
    build_angular,
    build_css,
    build_godot,
    build_html,
    build_json_base64,
    build_react,
    build_sprite_json,
    build_svelte,
    build_swift,
    build_unity,
    build_vue,
    encode_png_data_uri,
    layout_meta,
    write_json,
    write_lottie,
)
from ..media.background import apply_background
from ..media.frames import Frames, decode_frames
from ..media.processing import fit_frame, normalise_fps

SUPPORTED_TARGETS = frozenset(
    {
        "tgs",
        "lottie",
        "spritesheet",
        "css",
        "html",
        "android",
        "ios",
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
    layout = sheet_for(frames, settings.frame_size, settings.frame_size)
    meta = AnimationMeta(
        name=name,
        frame_count=len(frames),
        width=settings.frame_size,
        height=settings.frame_size,
        delay_ms=delay,
        columns=layout.columns,
        rows=layout.rows,
    )

    os.makedirs(output_dir, exist_ok=True)
    result = ConversionResult(source=source, target=target, frame_count=len(frames))

    if target in {"tgs", "lottie"}:
        encoded = [encode_png_data_uri(frame) for frame in frames]
        ext = ".tgs" if target == "tgs" else ".json"
        result.add(write_lottie(encoded, meta, os.path.join(output_dir, f"{name}{ext}")))
    elif target == "json_base64":
        encoded = [encode_png_data_uri(frame) for frame in frames]
        result.add(write_json(build_json_base64(encoded, meta), os.path.join(output_dir, f"{name}_base64.json")))
    elif target in {
        "spritesheet",
        "css",
        "html",
        "android",
        "ios",
        "react",
        "vue",
        "svelte",
        "angular",
        "godot",
        "unity",
    }:
        sheet_path = os.path.join(output_dir, f"{name}_sprite.png")
        result.add(save_sheet(frames, sheet_path, layout, palette_size=settings.effective_palette_size))
        sheet_meta = layout_meta(meta, layout)
        image_name = os.path.basename(sheet_path)
        code_targets = {
            "css": (".css", build_css),
            "html": (".html", build_html),
            "android": (".xml", build_android),
            "ios": (".swift", build_swift),
            "react": (".jsx", build_react),
            "vue": (".vue", build_vue),
            "svelte": (".svelte", build_svelte),
            "angular": (".component.ts", build_angular),
            "godot": (".gd", build_godot),
            "unity": (".cs", build_unity),
        }
        if target == "spritesheet":
            result.add(
                write_json(
                    build_sprite_json(sheet_meta, image_name),
                    os.path.join(output_dir, f"{name}_data.json"),
                )
            )
        elif target in {"android", "ios"}:
            suffix, builder = code_targets[target]
            path = os.path.join(output_dir, f"{name}{suffix}")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(builder(sheet_meta, image_name))
            result.add(path)
        else:
            suffix, builder = code_targets[target]
            path = os.path.join(output_dir, f"{name}{suffix}")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(builder(sheet_meta, image_name))
            result.add(path)
    elif target == "gif":
        result.add(save_gif(frames, os.path.join(output_dir, f"{name}.gif"), delay))
    elif target == "apng":
        result.add(save_apng(frames, os.path.join(output_dir, f"{name}.png"), delay))
    elif target == "webp":
        result.add(save_webp(frames, os.path.join(output_dir, f"{name}.webp"), delay))
    elif target == "svg":
        result.add(save_svg(frames, os.path.join(output_dir, f"{name}.svg"), delay))
    elif target == "avif":
        result.add(save_avif(frames, os.path.join(output_dir, f"{name}.avif"), delay))
    elif target == "mp4":
        source_audio = source if settings.preserve_audio else None
        result.add(save_video(frames, os.path.join(output_dir, f"{name}.mp4"), 1000.0 / delay, audio_from=source_audio))

    return result


def profile_of(source: str) -> MediaProfile:
    from ..media.frames import describe

    return describe(source)
