"""Structured output formats: Lottie, CSS, React, JSON descriptors.

Every generator is a thin call into the native kernel; the templates and the
sprite math live in ``rust/animalens_core/src/textgen.rs``. This module only
carries the description object and the atomic file writes.
"""

from __future__ import annotations

import gzip
import json
import os
from dataclasses import dataclass
from pathlib import Path

from .. import accel
from ..domain.spritesheet import GridLayout

NATIVE = hasattr(accel._core, "build_css") if accel._core is not None else False


@dataclass(slots=True)
class AnimationMeta:
    """Shared description consumed by every code generator."""

    name: str
    frame_count: int
    width: int
    height: int
    delay_ms: int
    columns: int
    rows: int

    @property
    def duration_ms(self) -> int:
        return self.frame_count * self.delay_ms

    @property
    def fps(self) -> float:
        return 1000.0 / self.delay_ms if self.delay_ms else 20.0

    def _args(self) -> tuple:
        return (self.name, self.frame_count, self.width, self.height, self.delay_ms, self.columns, self.rows)


def _write_atomic(path: str, payload: bytes | str, *, gzip_output: bool = False) -> str:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = payload.encode("utf-8") if isinstance(payload, str) else payload
    if gzip_output:
        data = gzip.compress(data, compresslevel=9)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, target)
    return str(target)


def encode_png_data_uri(frame: object, width: int, height: int) -> str:
    """PNG data URI for a raw RGBA buffer (alpha preserved).

    A frame is 64x64 by default and very compressible, so the kernel's own
    flate writer is faster than handing the picture to a general codec.
    """
    return accel.png_data_uri_codec(bytes(frame), width, height)


def _image_or_default(image_name: str) -> str:
    return image_name or "sprite.png"


def build_sprite_json(meta: AnimationMeta, image_name: str) -> dict:
    return json.loads(accel._core.build_sprite_json(*meta._args(), _image_or_default(image_name)))


def build_css(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return accel._core.build_css(*meta._args(), _image_or_default(image_name))


def build_react(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return accel._core.build_react(*meta._args(), _image_or_default(image_name))


def build_html(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return accel._core.build_html(*meta._args(), _image_or_default(image_name))


def build_vue(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return accel._core.build_vue(*meta._args(), _image_or_default(image_name))


def build_svelte(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return accel._core.build_svelte(*meta._args(), _image_or_default(image_name))


def build_angular(meta: AnimationMeta, _image_name: str = "sprite.png") -> str:
    return accel._core.build_angular(*meta._args())


def build_godot(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return accel._core.build_godot(*meta._args(), _image_or_default(image_name))


def build_unity(meta: AnimationMeta, _image_name: str = "sprite.png") -> str:
    return accel._core.build_unity(*meta._args(), _image_or_default(_image_name))


def build_lottie(encoded_frames: list[str], meta: AnimationMeta) -> dict:
    payload = accel._core.build_lottie(meta.name, meta.width, meta.height, meta.delay_ms, list(encoded_frames))
    return json.loads(payload)


def write_lottie(encoded_frames: list[str], meta: AnimationMeta, path: str, *, raw: bool = False) -> str:
    payload = accel._core.build_lottie(meta.name, meta.width, meta.height, meta.delay_ms, list(encoded_frames))
    return _write_atomic(path, payload, gzip_output=not raw and path.lower().endswith(".tgs"))


def build_json_base64(encoded_frames: list[str], meta: AnimationMeta) -> dict:
    payload = accel._core.build_json_base64(meta.width, meta.height, meta.delay_ms, list(encoded_frames))
    return json.loads(payload)


def write_json(data: object, path: str) -> str:
    return _write_atomic(path, json.dumps(data, indent=2, ensure_ascii=False))


def layout_meta(base: AnimationMeta, layout: GridLayout) -> AnimationMeta:
    return AnimationMeta(
        name=base.name,
        frame_count=base.frame_count,
        width=layout.frame_width,
        height=layout.frame_height,
        delay_ms=base.delay_ms,
        columns=layout.columns,
        rows=layout.rows,
    )
