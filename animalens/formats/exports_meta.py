"""Structured output formats: Lottie, CSS, React, Android, iOS, JSON descriptors."""

from __future__ import annotations

import base64
import gzip
import io
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from ..domain.spritesheet import GridLayout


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


def encode_png_data_uri(frame: np.ndarray) -> str:
    """Encode a BGR/BGRA frame as ``data:image/png;base64,...`` preserving alpha."""
    if frame.ndim == 3 and frame.shape[2] == 4:
        rgba = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA)
        image = Image.fromarray(rgba, "RGBA")
    else:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB) if frame.ndim == 3 else frame
        image = Image.fromarray(rgb, "RGB")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def build_lottie(encoded_frames: list[str], meta: AnimationMeta) -> dict:
    layers = []
    for index in range(len(encoded_frames)):
        layers.append(
            {
                "ddd": 0,
                "ty": 2,
                "nm": f"frame_{index}",
                "refId": f"image_{index}",
                "sr": 1,
                "ks": {
                    "o": {"a": 0, "k": 100},
                    "r": {"a": 0, "k": 0},
                    "p": {"a": 0, "k": [meta.width / 2, meta.height / 2, 0]},
                    "a": {"a": 0, "k": [meta.width / 2, meta.height / 2, 0]},
                    "s": {"a": 0, "k": [100, 100, 100]},
                },
                "ao": 0,
                "ip": index,
                "op": index + 1,
                "st": 0,
                "bm": 0,
                "ind": index + 1,
            }
        )
    assets = [
        {"id": f"image_{i}", "w": meta.width, "h": meta.height, "u": "", "p": frame, "e": 1}
        for i, frame in enumerate(encoded_frames)
    ]
    return {
        "v": "5.7.4",
        "fr": round(meta.fps, 3),
        "ip": 0,
        "op": len(encoded_frames),
        "w": meta.width,
        "h": meta.height,
        "nm": meta.name,
        "ddd": 0,
        "assets": assets,
        "layers": layers,
        "markers": [],
    }


def write_lottie(encoded_frames: list[str], meta: AnimationMeta, path: str) -> str:
    payload = json.dumps(build_lottie(encoded_frames, meta), separators=(",", ":"))
    return _write_atomic(path, payload, gzip_output=path.lower().endswith(".tgs"))


def build_sprite_json(meta: AnimationMeta, image_name: str) -> dict:
    frames = [
        {"x": (i % meta.columns) * meta.width, "y": (i // meta.columns) * meta.height} for i in range(meta.frame_count)
    ]
    return {
        "type": "spritesheet",
        "image": image_name,
        "columns": meta.columns,
        "rows": meta.rows,
        "frameWidth": meta.width,
        "frameHeight": meta.height,
        "totalFrames": meta.frame_count,
        "delayMs": meta.delay_ms,
        "frames": frames,
    }


def build_css(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    sheet_w = meta.columns * meta.width
    sheet_h = meta.rows * meta.height
    return (
        f".{meta.name}-sprite {{\n"
        f"    width: {meta.width}px;\n"
        f"    height: {meta.height}px;\n"
        f"    background-image: url('{image_name}');\n"
        f"    background-size: {sheet_w}px {sheet_h}px;\n"
        f"    background-repeat: no-repeat;\n"
        f"    animation: {meta.name}-play {meta.duration_ms}ms steps({meta.frame_count}) infinite;\n"
        f"}}\n"
        f"@keyframes {meta.name}-play {{\n"
        f"    to {{ background-position: -{sheet_w}px 0; }}\n"
        f"}}\n"
    )


def build_android(meta: AnimationMeta) -> str:
    items = "".join(
        f'    <item android:drawable="@drawable/{meta.name}_{i}" android:duration="{meta.delay_ms}" />\n'
        for i in range(meta.frame_count)
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<animation-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
        f"{items}</animation-list>\n"
    )


def build_swift(meta: AnimationMeta) -> str:
    return (
        "import UIKit\n\n"
        f"final class {meta.name.capitalize()}Animator {{\n"
        "    private let images: [UIImage]\n"
        "    private let duration: TimeInterval\n\n"
        "    init?() {\n"
        f"        var loaded: [UIImage] = []\n"
        f"        for i in 0..<{meta.frame_count} {{\n"
        f'            guard let image = UIImage(named: "{meta.name}_\\(i)") else {{ return nil }}\n'
        "            loaded.append(image)\n"
        "        }\n"
        "        self.images = loaded\n"
        f"        self.duration = {meta.duration_ms} / 1000.0\n"
        "    }\n\n"
        "    func configure(_ view: UIImageView) {\n"
        "        view.animationImages = images\n"
        "        view.animationDuration = duration\n"
        "        view.animationRepeatCount = 0\n"
        "        view.startAnimating()\n"
        "    }\n"
        "}\n"
    )


def build_react(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return (
        "import React, { useEffect, useState } from 'react';\n"
        f"import sprite from './{image_name}';\n\n"
        f"const FRAME_COUNT = {meta.frame_count};\n"
        f"const COLUMNS = {meta.columns};\n"
        f"const FRAME_WIDTH = {meta.width};\n"
        f"const FRAME_HEIGHT = {meta.height};\n\n"
        "export default function SpriteAnimation() {\n"
        "  const [index, setIndex] = useState(0);\n"
        "  useEffect(() => {\n"
        f"    const id = setInterval(() => setIndex((i) => (i + 1) % FRAME_COUNT), {meta.delay_ms});\n"
        "    return () => clearInterval(id);\n"
        "  }, []);\n"
        f"  const sheetWidth = COLUMNS * FRAME_WIDTH;\n"
        "  const style = {\n"
        "    width: FRAME_WIDTH,\n"
        "    height: FRAME_HEIGHT,\n"
        "    backgroundImage: `url(${sprite})`,\n"
        "    backgroundSize: `${sheetWidth}px auto`,\n"
        "    backgroundPosition: `-${(index % COLUMNS) * FRAME_WIDTH}px -${Math.floor(index / COLUMNS) * FRAME_HEIGHT}px`,\n"
        "  };\n"
        "  return <div style={{ width: FRAME_WIDTH, height: FRAME_HEIGHT, overflow: 'hidden' }}><div style={style} /></div>;\n"
        "}\n"
    )


def build_json_base64(encoded_frames: list[str], meta: AnimationMeta) -> dict:
    return {
        "type": "json_base64",
        "width": meta.width,
        "height": meta.height,
        "fps": round(meta.fps, 3),
        "delayMs": meta.delay_ms,
        "frames": [{"index": i, "data": frame} for i, frame in enumerate(encoded_frames)],
    }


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


def ceil_sqrt(value: int) -> int:
    return int(math.ceil(math.sqrt(value)))
