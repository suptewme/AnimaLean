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


def build_android(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    """XML animation-list that walks the sheet with a run-time FrameAnimationDrawable."""
    base = image_name[:-4] if image_name.endswith(".png") else image_name
    items = "".join(
        f'    <item android:drawable="@drawable/{base}" android:duration="{meta.delay_ms}" />\n'
        for _ in range(meta.frame_count)
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!-- uses the generated sheet as a FilmstripDrawable; see the README -->\n"
        '<animation-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
        f"{items}</animation-list>\n"
    )


def build_swift(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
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


def build_html(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    sheet_w = meta.columns * meta.width
    sheet_h = meta.rows * meta.height
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '    <meta charset="utf-8">\n'
        f"    <title>{meta.name}</title>\n"
        "    <style>\n"
        "        body { margin: 0; display: grid; place-items: center; min-height: 100vh; background: #1b1b1f; }\n"
        "        .stage { width: " + str(meta.width) + "px; height: " + str(meta.height) + "px; overflow: hidden; }\n"
        "        .sprite { width: 100%; height: 100%; background-repeat: no-repeat;\n"
        f"            background-image: url('{image_name}');\n"
        f"            background-size: {sheet_w}px {sheet_h}px;\n"
        f"            animation: play {meta.duration_ms}ms steps({meta.frame_count}) infinite; }}\n"
        "        @keyframes play {\n"
        f"            to {{ background-position: -{sheet_w}px 0; }}\n"
        "        }\n"
        "    </style>\n"
        "</head>\n"
        "<body>\n"
        '    <div class="stage"><div class="sprite"></div></div>\n'
        "</body>\n"
        "</html>\n"
    )


def build_vue(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return (
        "<template>\n"
        '  <div class="sprite-anim" :style="style" />\n'
        "</template>\n\n"
        "<script setup>\n"
        "import { onBeforeUnmount, onMounted, ref } from 'vue';\n"
        f"import sprite from './{image_name}';\n\n"
        f"const FRAMES = {meta.frame_count};\n"
        f"const COLUMNS = {meta.columns};\n"
        f"const FRAME_WIDTH = {meta.width};\n"
        f"const FRAME_HEIGHT = {meta.height};\n\n"
        "const index = ref(0);\n"
        "let timer;\n\n"
        "onMounted(() => {\n"
        f"  timer = setInterval(() => {{ index.value = (index.value + 1) % FRAMES; }}, {meta.delay_ms});\n"
        "});\n\n"
        "onBeforeUnmount(() => clearInterval(timer));\n\n"
        "const style = () => ({\n"
        "  width: `${FRAME_WIDTH}px`,\n"
        "  height: `${FRAME_HEIGHT}px`,\n"
        "  backgroundImage: `url(${sprite})`,\n"
        "  backgroundSize: `${COLUMNS * FRAME_WIDTH}px auto`,\n"
        "  backgroundPosition: `-${(index.value % COLUMNS) * FRAME_WIDTH}px -${Math.floor(index.value / COLUMNS) * FRAME_HEIGHT}px`,\n"
        "});\n"
        "</script>\n"
    )


def build_svelte(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return (
        "<script>\n"
        "  import { onDestroy } from 'svelte';\n"
        f"  import sprite from './{image_name}';\n\n"
        f"  const FRAMES = {meta.frame_count};\n"
        f"  const COLUMNS = {meta.columns};\n"
        f"  const FRAME_WIDTH = {meta.width};\n"
        f"  const FRAME_HEIGHT = {meta.height};\n\n"
        "  let index = 0;\n"
        f"  const timer = setInterval(() => (index = (index + 1) % FRAMES), {meta.delay_ms});\n"
        "  onDestroy(() => clearInterval(timer));\n\n"
        "  $: x = -(index % COLUMNS) * FRAME_WIDTH;\n"
        "  $: y = -Math.floor(index / COLUMNS) * FRAME_HEIGHT;\n"
        "</script>\n\n"
        "<div\n"
        '  class="sprite-anim"\n'
        "  style={`width:${FRAME_WIDTH}px;height:${FRAME_HEIGHT}px;\n"
        "    background-image:url(${sprite});\n"
        "    background-size:${COLUMNS * FRAME_WIDTH}px auto;\n"
        "    background-position:${x}px ${y}px;`}\n"
        "/>\n"
    )


def build_angular(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    return (
        "import { Component, OnDestroy, OnInit, Input } from '@angular/core';\n\n"
        "@Component({\n"
        "  selector: 'app-sprite-animation',\n"
        '  template: `<div class="sprite-anim" [ngStyle]="box"></div>`,\n'
        "  styles: ['.sprite-anim { display: block; }'],\n"
        "})\n"
        "export class SpriteAnimationComponent implements OnInit, OnDestroy {\n"
        f"  @Input() image = '{meta.name}_sprite.png';\n"
        f"  private readonly frames = {meta.frame_count};\n"
        f"  private readonly columns = {meta.columns};\n"
        f"  private readonly frameWidth = {meta.width};\n"
        f"  private readonly frameHeight = {meta.height};\n"
        "  private index = 0;\n"
        "  private timer: ReturnType<typeof setInterval> | undefined;\n\n"
        "  ngOnInit(): void {\n"
        f"    this.timer = setInterval(() => (this.index = (this.index + 1) % this.frames), {meta.delay_ms});\n"
        "  }\n\n"
        "  ngOnDestroy(): void {\n"
        "    if (this.timer) clearInterval(this.timer);\n"
        "  }\n\n"
        "  get box() {\n"
        "    const column = this.index % this.columns;\n"
        "    const row = Math.floor(this.index / this.columns);\n"
        "    return {\n"
        "      width: `${this.frameWidth}px`,\n"
        "      height: `${this.frameHeight}px`,\n"
        '      "background-image": `url(${this.image})`,\n'
        '      "background-size": `${this.columns * this.frameWidth}px auto`,\n'
        '      "background-position": `-${column * this.frameWidth}px -${row * this.frameHeight}px`,\n'
        "    };\n"
        "  }\n"
        "}\n"
    )


def build_godot(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    """GDScript that builds a SpriteFrames resource and plays it on a Sprite2D."""
    return (
        "extends Sprite2D\n\n"
        f'const SHEET := preload("res://{image_name}")\n'
        f"const FRAMES := {meta.frame_count}\n"
        f"const COLUMNS := {meta.columns}\n"
        f"const FRAME_W := {meta.width}\n"
        f"const FRAME_H := {meta.height}\n"
        f"const FRAME_SECONDS := {meta.delay_ms / 1000.0:.4f}\n\n\n"
        "func _ready() -> void:\n"
        "    texture = SHEET\n"
        "    hframes = COLUMNS\n"
        "    vframes = int(ceil(float(FRAMES) / float(COLUMNS)))\n"
        "    var anim := SpriteFrames.new()\n"
        '    anim.add_animation(&"default")\n'
        '    anim.set_animation_speed(&"default", 1.0 / FRAME_SECONDS)\n'
        '    anim.set_animation_loop(&"default", true)\n'
        "    for i in FRAMES:\n"
        '        anim.add_frame(&"default", SHEET)\n'
        "    var player := AnimationPlayer.new()\n"
        "    var library := AnimationLibrary.new()\n"
        "    var track := Animation.new()\n"
        "    track.add_track(Animation.TYPE_VALUE)\n"
        '    track.track_set_path(track.get_track_count() - 1, NodePath(".:frame"))\n'
        "    for i in FRAMES:\n"
        f"        track.track_insert_key(0, i * FRAME_SECONDS, i)\n"
        '    library.add_animation(&"play", track)\n'
        '    player.add_animation_library(&"", library)\n'
        "    add_child(player)\n"
        '    player.play(&"play")\n'
    )


def build_unity(meta: AnimationMeta, image_name: str = "sprite.png") -> str:
    """C# MonoBehaviour that slices the sheet and cycles the frames."""
    return (
        "using System.Collections.Generic;\n"
        "using UnityEngine;\n\n"
        f"public sealed class {meta.name.capitalize()}Animator : MonoBehaviour\n"
        "{\n"
        f"    [SerializeField] private Texture2D sheet;\n"
        "    [SerializeField] private int frameWidth = " + str(meta.width) + ";\n"
        "    [SerializeField] private int frameHeight = " + str(meta.height) + ";\n"
        "    [SerializeField] private int columns = " + str(meta.columns) + ";\n"
        "    [SerializeField, Range(1, 120)] private int fps = " + str(max(1, round(meta.fps))) + ";\n\n"
        "    private SpriteRenderer _renderer;\n"
        "    private readonly List<Sprite> _frames = new List<Sprite>();\n"
        "    private float _timer;\n"
        "    private int _index;\n\n"
        "    private void Awake()\n"
        "    {\n"
        "        _renderer = GetComponent<SpriteRenderer>();\n"
        "        for (int i = 0; i < " + str(meta.frame_count) + "; i++)\n"
        "        {\n"
        "            int x = (i % columns) * frameWidth;\n"
        "            int y = sheet.height - (i / columns + 1) * frameHeight;\n"
        "            var rect = new Rect(x, y, frameWidth, frameHeight);\n"
        "            _frames.Add(Sprite.Create(sheet, rect, new Vector2(0.5f, 0.5f)));\n"
        "        }\n"
        "    }\n\n"
        "    private void Update()\n"
        "    {\n"
        "        if (_frames.Count == 0) return;\n"
        "        _timer += Time.deltaTime;\n"
        "        if (_timer >= 1f / fps)\n"
        "        {\n"
        "            _timer -= 1f / fps;\n"
        "            _index = (_index + 1) % _frames.Count;\n"
        "            _renderer.sprite = _frames[_index];\n"
        "        }\n"
        "    }\n"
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
