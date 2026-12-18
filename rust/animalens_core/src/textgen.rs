//! Code snippets and descriptors generated from a sprite-sheet description.
//!
//! The template text itself lives here rather than in Python so the whole
//! family (CSS, HTML, React, Vue, Svelte, Angular, Godot, Unity, Lottie) is
//! produced by one path, and a change to the math is a single edit.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// Everything the generators need; mirrors `AnimationMeta` on the Python side.
struct Sheet {
    name: String,
    frames: usize,
    width: usize,
    height: usize,
    delay_ms: usize,
    columns: usize,
    rows: usize,
}

impl Sheet {
    fn duration_ms(&self) -> usize {
        self.frames * self.delay_ms
    }

    fn sheet_width(&self) -> usize {
        self.columns * self.width
    }

    fn sheet_height(&self) -> usize {
        self.rows * self.height
    }

    fn fps(&self) -> f64 {
        if self.delay_ms == 0 {
            20.0
        } else {
            1000.0 / self.delay_ms as f64
        }
    }
}

fn sheet(
    name: String,
    frames: usize,
    width: usize,
    height: usize,
    delay_ms: usize,
    columns: usize,
    rows: usize,
) -> PyResult<Sheet> {
    if frames == 0 || columns == 0 || rows == 0 {
        return Err(PyValueError::new_err(
            "sheet needs frames, columns and rows",
        ));
    }
    Ok(Sheet {
        name,
        frames,
        width,
        height,
        delay_ms,
        columns,
        rows,
    })
}

fn css(meta: &Sheet, image: &str) -> String {
    format!(
        ".{name}-sprite {{\n    width: {w}px;\n    height: {h}px;\n    background-image: url('{image}');\n    background-size: {sw}px {sh}px;\n    background-repeat: no-repeat;\n    animation: {name}-play {duration}ms steps({frames}) infinite;\n}}\n@keyframes {name}-play {{\n    to {{ background-position: -{sw}px 0; }}\n}}\n",
        name = meta.name,
        w = meta.width,
        h = meta.height,
        image = image,
        sw = meta.sheet_width(),
        sh = meta.sheet_height(),
        duration = meta.duration_ms(),
        frames = meta.frames,
    )
}

fn html(meta: &Sheet, image: &str) -> String {
    format!(
        "<!doctype html>\n<html lang=\"en\">\n<head>\n    <meta charset=\"utf-8\">\n    <title>{name}</title>\n    <style>\n        body {{ margin: 0; display: grid; place-items: center; min-height: 100vh; background: #1b1b1f; }}\n        .stage {{ width: {w}px; height: {h}px; overflow: hidden; }}\n        .sprite {{ width: 100%; height: 100%; background-repeat: no-repeat;\n            background-image: url('{image}');\n            background-size: {sw}px {sh}px;\n            animation: play {duration}ms steps({frames}) infinite; }}\n        @keyframes play {{\n            to {{ background-position: -{sw}px 0; }}\n        }}\n    </style>\n</head>\n<body>\n    <div class=\"stage\"><div class=\"sprite\"></div></div>\n</body>\n</html>\n",
        name = meta.name,
        w = meta.width,
        h = meta.height,
        image = image,
        sw = meta.sheet_width(),
        sh = meta.sheet_height(),
        duration = meta.duration_ms(),
        frames = meta.frames,
    )
}

fn react(meta: &Sheet, image: &str) -> String {
    format!(
        "import React, {{ useEffect, useState }} from 'react';\nimport sprite from './{image}';\n\nconst FRAME_COUNT = {frames};\nconst COLUMNS = {columns};\nconst FRAME_WIDTH = {w};\nconst FRAME_HEIGHT = {h};\n\nexport default function SpriteAnimation() {{\n  const [index, setIndex] = useState(0);\n  useEffect(() => {{\n    const id = setInterval(() => setIndex((i) => (i + 1) % FRAME_COUNT), {delay});\n    return () => clearInterval(id);\n  }}, []);\n  const sheetWidth = COLUMNS * FRAME_WIDTH;\n  const style = {{\n    width: FRAME_WIDTH,\n    height: FRAME_HEIGHT,\n    backgroundImage: `url(${{sprite}})`,\n    backgroundSize: `${{sheetWidth}}px auto`,\n    backgroundPosition: `-${{(index % COLUMNS) * FRAME_WIDTH}}px -${{Math.floor(index / COLUMNS) * FRAME_HEIGHT}}px`,\n  }};\n  return <div style={{{{ width: FRAME_WIDTH, height: FRAME_HEIGHT, overflow: 'hidden' }}}}><div style={{style}} /></div>;\n}}\n",
        image = image,
        frames = meta.frames,
        columns = meta.columns,
        w = meta.width,
        h = meta.height,
        delay = meta.delay_ms,
    )
}

fn vue(meta: &Sheet, image: &str) -> String {
    format!(
        "<template>\n  <div class=\"sprite-anim\" :style=\"style\" />\n</template>\n\n<script setup>\nimport {{ onBeforeUnmount, onMounted, ref }} from 'vue';\nimport sprite from './{image}';\n\nconst FRAMES = {frames};\nconst COLUMNS = {columns};\nconst FRAME_WIDTH = {w};\nconst FRAME_HEIGHT = {h};\n\nconst index = ref(0);\nlet timer;\n\nonMounted(() => {{\n  timer = setInterval(() => {{ index.value = (index.value + 1) % FRAMES; }}, {delay});\n}});\n\nonBeforeUnmount(() => clearInterval(timer));\n\nconst style = () => ({{\n  width: `${{FRAME_WIDTH}}px`,\n  height: `${{FRAME_HEIGHT}}px`,\n  backgroundImage: `url(${{sprite}})`,\n  backgroundSize: `${{COLUMNS * FRAME_WIDTH}}px auto`,\n  backgroundPosition: `-${{(index.value % COLUMNS) * FRAME_WIDTH}}px -${{Math.floor(index.value / COLUMNS) * FRAME_HEIGHT}}px`,\n}});\n</script>\n",
        image = image,
        frames = meta.frames,
        columns = meta.columns,
        w = meta.width,
        h = meta.height,
        delay = meta.delay_ms,
    )
}

fn svelte(meta: &Sheet, image: &str) -> String {
    format!(
        "<script>\n  import {{ onDestroy }} from 'svelte';\n  import sprite from './{image}';\n\n  const FRAMES = {frames};\n  const COLUMNS = {columns};\n  const FRAME_WIDTH = {w};\n  const FRAME_HEIGHT = {h};\n\n  let index = 0;\n  const timer = setInterval(() => (index = (index + 1) % FRAMES), {delay});\n  onDestroy(() => clearInterval(timer));\n\n  $: x = -(index % COLUMNS) * FRAME_WIDTH;\n  $: y = -Math.floor(index / COLUMNS) * FRAME_HEIGHT;\n</script>\n\n<div\n  class=\"sprite-anim\"\n  style={{`width:${{FRAME_WIDTH}}px;height:${{FRAME_HEIGHT}}px;\n    background-image:url(${{sprite}});\n    background-size:${{COLUMNS * FRAME_WIDTH}}px auto;\n    background-position:${{x}}px ${{y}}px;`}}\n/>\n",
        image = image,
        frames = meta.frames,
        columns = meta.columns,
        w = meta.width,
        h = meta.height,
        delay = meta.delay_ms,
    )
}

fn angular(meta: &Sheet) -> String {
    format!(
        "import {{ Component, OnDestroy, OnInit, Input }} from '@angular/core';\n\n@Component({{\n  selector: 'app-sprite-animation',\n  template: `<div class=\"sprite-anim\" [ngStyle]=\"box\"></div>`,\n  styles: ['.sprite-anim {{ display: block; }}'],\n}})\nexport class SpriteAnimationComponent implements OnInit, OnDestroy {{\n  @Input() image = '{name}_sprite.png';\n  private readonly frames = {frames};\n  private readonly columns = {columns};\n  private readonly frameWidth = {w};\n  private readonly frameHeight = {h};\n  private index = 0;\n  private timer: ReturnType<typeof setInterval> | undefined;\n\n  ngOnInit(): void {{\n    this.timer = setInterval(() => (this.index = (this.index + 1) % this.frames), {delay});\n  }}\n\n  ngOnDestroy(): void {{\n    if (this.timer) clearInterval(this.timer);\n  }}\n\n  get box() {{\n    const column = this.index % this.columns;\n    const row = Math.floor(this.index / this.columns);\n    return {{\n      width: `${{this.frameWidth}}px`,\n      height: `${{this.frameHeight}}px`,\n      \"background-image\": `url(${{this.image}})`,\n      \"background-size\": `${{this.columns * this.frameWidth}}px auto`,\n      \"background-position\": `-${{column * this.frameWidth}}px -${{row * this.frameHeight}}px`,\n    }};\n  }}\n}}\n",
        name = meta.name,
        frames = meta.frames,
        columns = meta.columns,
        w = meta.width,
        h = meta.height,
        delay = meta.delay_ms,
    )
}

fn godot(meta: &Sheet, image: &str) -> String {
    format!(
        "extends Sprite2D\n\nconst SHEET := preload(\"res://{image}\")\nconst FRAMES := {frames}\nconst COLUMNS := {columns}\nconst FRAME_W := {w}\nconst FRAME_H := {h}\nconst FRAME_SECONDS := {seconds:.4}\n\n\nfunc _ready() -> void:\n    texture = SHEET\n    hframes = COLUMNS\n    vframes = int(ceil(float(FRAMES) / float(COLUMNS)))\n    var anim := SpriteFrames.new()\n    anim.add_animation(&\"default\")\n    anim.set_animation_speed(&\"default\", 1.0 / FRAME_SECONDS)\n    anim.set_animation_loop(&\"default\", true)\n    for i in FRAMES:\n        anim.add_frame(&\"default\", SHEET)\n    var player := AnimationPlayer.new()\n    var library := AnimationLibrary.new()\n    var track := Animation.new()\n    track.add_track(Animation.TYPE_VALUE)\n    track.track_set_path(track.get_track_count() - 1, NodePath(\".:frame\"))\n    for i in FRAMES:\n        track.track_insert_key(0, i * FRAME_SECONDS, i)\n    library.add_animation(&\"play\", track)\n    player.add_animation_library(&\"\", library)\n    add_child(player)\n    player.play(&\"play\")\n",
        image = image,
        frames = meta.frames,
        columns = meta.columns,
        w = meta.width,
        h = meta.height,
        seconds = meta.delay_ms as f64 / 1000.0,
    )
}

fn unity(meta: &Sheet, _image: &str) -> String {
    let class = {
        let mut chars = meta.name.chars();
        match chars.next() {
            Some(first) => first.to_uppercase().collect::<String>() + chars.as_str(),
            None => String::new(),
        }
    };
    let fps = (meta.fps().round() as usize).max(1);
    format!(
        "using System.Collections.Generic;\nusing UnityEngine;\n\npublic sealed class {class}Animator : MonoBehaviour\n{{\n    [SerializeField] private Texture2D sheet;\n    [SerializeField] private int frameWidth = {w};\n    [SerializeField] private int frameHeight = {h};\n    [SerializeField] private int columns = {columns};\n    [SerializeField, Range(1, 120)] private int fps = {fps};\n\n    private SpriteRenderer _renderer;\n    private readonly List<Sprite> _frames = new List<Sprite>();\n    private float _timer;\n    private int _index;\n\n    private void Awake()\n    {{\n        _renderer = GetComponent<SpriteRenderer>();\n        for (int i = 0; i < {frames}; i++)\n        {{\n            int x = (i % columns) * frameWidth;\n            int y = sheet.height - (i / columns + 1) * frameHeight;\n            var rect = new Rect(x, y, frameWidth, frameHeight);\n            _frames.Add(Sprite.Create(sheet, rect, new Vector2(0.5f, 0.5f)));\n        }}\n    }}\n\n    private void Update()\n    {{\n        if (_frames.Count == 0) return;\n        _timer += Time.deltaTime;\n        if (_timer >= 1f / fps)\n        {{\n            _timer -= 1f / fps;\n            _index = (_index + 1) % _frames.Count;\n            _renderer.sprite = _frames[_index];\n        }}\n    }}\n}}\n",
        class = class,
        w = meta.width,
        h = meta.height,
        columns = meta.columns,
        fps = fps,
        frames = meta.frames,
    )
}

fn json_escape(text: &str) -> String {
    let mut out = String::with_capacity(text.len() + 2);
    for char in text.chars() {
        match char {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out
}

fn sprite_json(meta: &Sheet, image: &str) -> String {
    let mut frames = String::new();
    for index in 0..meta.frames {
        if index > 0 {
            frames.push(',');
        }
        frames.push_str(&format!(
            "{{\"x\":{},\"y\":{}}}",
            (index % meta.columns) * meta.width,
            (index / meta.columns) * meta.height
        ));
    }
    format!(
        "{{\"type\":\"spritesheet\",\"image\":\"{}\",\"columns\":{},\"rows\":{},\"frameWidth\":{},\"frameHeight\":{},\"totalFrames\":{},\"delayMs\":{},\"frames\":[{}]}}",
        json_escape(image),
        meta.columns,
        meta.rows,
        meta.width,
        meta.height,
        meta.frames,
        meta.delay_ms,
        frames
    )
}

fn image(name: &str) -> &str {
    if name.is_empty() {
        "sprite.png"
    } else {
        name
    }
}

macro_rules! generator {
    ($rust:ident, $py:ident, $pyname:literal, $with_image:expr) => {
        #[pyfunction(name = $pyname)]
        pub fn $rust(
            name: String,
            frames: usize,
            width: usize,
            height: usize,
            delay_ms: usize,
            columns: usize,
            rows: usize,
            image_name: &str,
        ) -> PyResult<String> {
            let meta = sheet(name, frames, width, height, delay_ms, columns, rows)?;
            let image = if $with_image { image(image_name) } else { "" };
            Ok($py(&meta, image))
        }
    };
}

generator!(build_css, css, "build_css", true);
generator!(build_html, html, "build_html", true);
generator!(build_react, react, "build_react", true);
generator!(build_vue, vue, "build_vue", true);
generator!(build_svelte, svelte, "build_svelte", true);
generator!(build_godot, godot, "build_godot", true);
generator!(build_unity, unity, "build_unity", false);

#[pyfunction]
pub fn build_angular(
    name: String,
    frames: usize,
    width: usize,
    height: usize,
    delay_ms: usize,
    columns: usize,
    rows: usize,
) -> PyResult<String> {
    let meta = sheet(name, frames, width, height, delay_ms, columns, rows)?;
    Ok(angular(&meta))
}

#[pyfunction]
pub fn build_sprite_json(
    name: String,
    frames: usize,
    width: usize,
    height: usize,
    delay_ms: usize,
    columns: usize,
    rows: usize,
    image_name: &str,
) -> PyResult<String> {
    let meta = sheet(name, frames, width, height, delay_ms, columns, rows)?;
    Ok(sprite_json(&meta, image(image_name)))
}

/// Lottie document with one image layer per frame; frames are data URIs.
#[pyfunction]
pub fn build_lottie(
    name: String,
    width: usize,
    height: usize,
    delay_ms: usize,
    images: Vec<String>,
) -> String {
    let fps = if delay_ms == 0 {
        20.0
    } else {
        1000.0 / delay_ms as f64
    };
    let mut layers = String::new();
    let mut assets = String::new();
    for (index, frame) in images.iter().enumerate() {
        if index > 0 {
            layers.push(',');
            assets.push(',');
        }
        layers.push_str(&format!(
            "{{\"ddd\":0,\"ty\":2,\"nm\":\"frame_{i}\",\"refId\":\"image_{i}\",\"sr\":1,\"ks\":{{\"o\":{{\"a\":0,\"k\":100}},\"r\":{{\"a\":0,\"k\":0}},\"p\":{{\"a\":0,\"k\":[{cx},{cy},0]}},\"a\":{{\"a\":0,\"k\":[{cx},{cy},0]}},\"s\":{{\"a\":0,\"k\":[100,100,100]}}}},\"ao\":0,\"ip\":{i},\"op\":{op},\"st\":0,\"bm\":0,\"ind\":{ind}}}",
            i = index,
            op = index + 1,
            ind = index + 1,
            cx = width as f64 / 2.0,
            cy = height as f64 / 2.0,
        ));
        assets.push_str(&format!(
            "{{\"id\":\"image_{i}\",\"w\":{w},\"h\":{h},\"u\":\"\",\"p\":\"{p}\",\"e\":1}}",
            i = index,
            w = width,
            h = height,
            p = json_escape(frame),
        ));
    }
    format!(
        "{{\"v\":\"5.7.4\",\"fr\":{fps:.3},\"ip\":0,\"op\":{n},\"w\":{w},\"h\":{h},\"nm\":\"{name}\",\"ddd\":0,\"assets\":[{assets}],\"layers\":[{layers}],\"markers\":[]}}",
        fps = fps,
        n = images.len(),
        w = width,
        h = height,
        name = json_escape(&name),
    )
}

/// Compact JSON for a base64 frame list.
#[pyfunction]
pub fn build_json_base64(
    width: usize,
    height: usize,
    delay_ms: usize,
    images: Vec<String>,
) -> String {
    let fps = if delay_ms == 0 {
        20.0
    } else {
        1000.0 / delay_ms as f64
    };
    let mut parts = String::new();
    for (index, frame) in images.iter().enumerate() {
        if index > 0 {
            parts.push(',');
        }
        parts.push_str(&format!(
            "{{\"index\":{index},\"data\":\"{}\"}}",
            json_escape(frame)
        ));
    }
    format!(
        "{{\"type\":\"json_base64\",\"width\":{w},\"height\":{h},\"fps\":{fps:.3},\"delayMs\":{delay},\"frames\":[{parts}]}}",
        w = width,
        h = height,
        fps = fps,
        delay = delay_ms,
    )
}
