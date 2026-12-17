# AnimaLean

Convert videos, GIFs and images into lightweight animated assets for messengers,
mobile apps, games and the web — without opening an editor for each one.

[![CI](https://github.com/suptewme/AnimaLean/actions/workflows/ci.yml/badge.svg)](https://github.com/suptewme/AnimaLean/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## Why

Most "gif to sticker" tools either dump a 20 MB file on you or crash on a
4K clip. AnimaLean keeps the output small and the UI responsive: frame
sampling, sprite packing and palette quantisation are bounded, decoding is
supervised, and an automatic format matrix hides targets the source cannot
produce.

## What it does

| Input | Output |
| --- | --- |
| MP4, MOV, AVI, MKV, WEBM, FLV, TS, M4V, 3GP, OGV | Telegram TGS, Lottie, WebP, GIF, APNG, MP4, AVIF |
| GIF, animated WebP, APNG, PNG, JPEG, BMP, TIFF, HEIC, AVIF | Sprite sheet + JSON, CSS, HTML, React, Vue, Svelte, Angular, Godot, Unity, SVG |
| SVG (rasterised), JSON/TGS with embedded base64 | JSON + base64 |

Features:

- **Smart sprite grid** — picks `(cols, rows)` with zero empty cells and the
  squarest possible atlas, or lets you set it by hand.
- **Alpha safe** — transparency survives GIF (1-bit), APNG, WebP and sprite sheets.
- **Automatic target filtering** — the GUI only offers targets the file can
  actually be converted to.
- **Platform limits** — Telegram TGS is validated at 512×512 and 64 KB gzip
  before it leaves the app.
- **Content-hash duplicates** — identical copies are detected by BLAKE3, not
  by filename.
- **Batch and folders** — per-item settings, mirrored folder trees, CLI and CI.

## Install

```bash
git clone https://github.com/suptewme/AnimaLean.git
cd AnimaLean
python -m venv .venv && .venv/Scripts/activate   # Windows
pip install -e .
```

## Run

```bash
python -m animalens                 # desktop window
python -m animalens clip1.mp4 dir/  # open files right away
python -m animalens --no-dnd        # disable the drag and drop hook
python main.py                      # same launcher, with a friendly error dialog
```

Files can be dragged onto the window from Explorer. The frames tab shows a
filmstrip with start/end sliders and a button that crops the clip to its
visible content.

## Command line

```bash
animalens-cli check ./clips/*.mp4
animalens-cli convert ./clips/*.mp4 -t gif -o ./out --size 256 --frames 40
animalens-cli convert ./clips/loop.mov -t tgs -o ./out --json
animalens-cli duplicates ./assets/**
```

## Project layout

```
animalens/
  domain/     settings, profiles, format matrix, sprite maths, presets (pure)
  media/      sniffing, frame decoding, base64 recovery, preview ring buffer
  exports/    frame → file writers (GIF, APNG, WebP, sprite sheet)
  formats/    code generators (Lottie, CSS, React, Android, iOS)
  engine/     conversion pipeline
  batch/      queue, deduplication, folder mirroring
  ui/         CustomTkinter window
  cli.py      argparse front end
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the layer rules and the
Rust kernel layout.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check animalens tests
```

The test suite is headless: GUI tests skip automatically when no display is
available.

## License

MIT — see [`LICENSE`](LICENSE).
