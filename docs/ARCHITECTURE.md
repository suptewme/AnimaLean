# Architecture

AnimaLean is layered so that every decision is testable without a screen, a
codec, or a network. Dependencies point downwards only.

```
ui ─────────────────────────┐
cli ────────────────────────┤
batch ──────────────────────┤
engine ─────────────────────┤
formats ─ exports ─ media ──┤
domain ─────────────────────┘
```

## Layers

| Layer | Responsibility | Allowed to import |
| --- | --- | --- |
| `domain` | Settings, profiles, format matrix, sprite maths, platform presets, errors | stdlib only |
| `media` | Magic-byte sniffing, frame decoding, base64 recovery, technical probes | domain |
| `exports` | Turn a frame iterator into GIF, APNG, WebP, sprite sheets | domain, media |
| `formats` | Emit Lottie, CSS, React, Android and iOS source | domain |
| `engine` | Pick the right pipeline, renumber frames, report progress | domain, media, exports, formats |
| `batch` | Queue items, duplicate hashes, folder mirroring, ZIP export | domain, engine |
| `ui` | Windows, dialogs, drag-and-drop | everything |
| `cli` | Argument parsing and JSON summaries | batch, domain, engine |

`ui` and `cli` are the only layers allowed to touch the user; both call into
`engine` and never reimplement conversion rules.

## Rules

1. **No cycles.** `domain` knows nothing about Pillow, numpy or Tk.
2. **Corrupt input never kills the process.** `AnimaLeanError` is raised and
   caught by the UI/CLI, which shows a friendly message.
3. **Bounded memory.** Decoding samples frames instead of holding whole videos
   in RAM; the preview keeps a fixed-size ring buffer (≤ 60 frames).
4. **Determinism.** Sampling, sprite layout and hashing are pure functions of
   their input — the same file and settings always produce the same result.

## Module map

- `domain/settings.py` — `ExportSettings`, `Quality`, `Target`, validation.
- `domain/profiles.py` — `SourceProfile`, available target matrix.
- `domain/sprites.py` — `pack_grid`, reproducibility from a seed.
- `domain/presets.py` — messenger presets, `validate_tgs`, `suggest_compression`.
- `domain/errors.py` — `AnimaLeanError` hierarchy.
- `media/sniff.py` — magic-byte detection, SVG text sniffing, `ImageKind`.
- `media/frames.py` — bounded frame sampling from any input.
- `media/base64.py` — recover images from JSON/TGS data-URIs.
- `exports/*` — writers; `spritesheet.py` composes atlas + descriptor JSON.
- `formats/*` — text generators, all dependency-free.
- `engine/engine.py` — orchestration and progress reporting.
- `batch/*` — queue, hashing, tree mirroring, archive.
- `ui/*` — CustomTkinter window and platform integrations.

## Rust core (planned: v1.4.0)

Python keeps the UI; a PyO3/maturin extension (`animalens_core`) will take over
decode, resize, palette quantisation, sprite packing and hashing:

- heavy loops run inside `py.allow_threads(...)` with **rayon**, so 30 files
  process on every core without freezing the window;
- failures are `Result<T, E>` converted into `AnimaLeanError`, never a crash;
- preview frames live in a fixed ring buffer (30–60 frames) to avoid 4K crashes;
- Windows and Linux paths are isolated with `#[cfg(windows)]` /
  `#[cfg(target_os = "linux")]`;
- release builds use `lto = true`, `strip = true`, and the UI imports heavy
  modules lazily so cold start stays fast.

## Testing strategy

- Pure domain tests for the grid, formats, profiles and presets.
- Headless integration tests that convert a synthetic clip into every target
  and parse the result back.
- GUI tests skip when no display is attached, so CI never needs a display server.
