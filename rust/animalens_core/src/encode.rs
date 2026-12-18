//! GIF and APNG encoding.
//!
//! Both formats need a palette and a per-frame index plane. The quantiser lives
//! in `palette.rs`, so the container work stays here: a GIF with one global
//! palette and an APNG whose frames are written straight from RGBA.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::palette as palette_mod;

/// RGBA buffer as a PNG data URI written by `png::encode_rgba`.
#[pyfunction]
pub fn encode_rgba_png(
    py: Python<'_>,
    rgba: Vec<u8>,
    width: usize,
    height: usize,
) -> PyResult<String> {
    let encoded = py.allow_threads(|| crate::png::encode_rgba(&rgba, width, height));
    let bytes = encoded.map_err(PyValueError::new_err)?;
    use base64::Engine as _;
    Ok(format!(
        "data:image/png;base64,{}",
        base64::engine::general_purpose::STANDARD.encode(bytes)
    ))
}

/// Compose RGBA tiles into a sheet and write it as PNG, optionally quantised.
///
/// The grid is built in Rust and handed to the PNG encoder, so Python never
/// holds a second copy of the sheet.
#[pyfunction]
pub fn write_sheet_png(
    py: Python<'_>,
    frames: Vec<Vec<u8>>,
    width: usize,
    height: usize,
    columns: usize,
    rows: usize,
    path: String,
    palette_size: usize,
) -> PyResult<()> {
    if frames.is_empty() || columns == 0 || rows == 0 {
        return Err(PyValueError::new_err("write_sheet_png: nothing to place"));
    }
    if frames.len() > columns * rows {
        return Err(PyValueError::new_err(
            "write_sheet_png: grid is too small for the frames",
        ));
    }
    let expected = width * height * 4;
    if frames.iter().any(|frame| frame.len() != expected) {
        return Err(PyValueError::new_err(
            "write_sheet_png: frame size does not match",
        ));
    }
    let sheet_w = width * columns;
    let sheet_h = height * rows;

    py.allow_threads(|| -> Result<(), String> {
        let mut sheet = vec![0u8; sheet_w * sheet_h * 4];
        for (index, frame) in frames.iter().enumerate() {
            let x0 = (index % columns) * width;
            let y0 = (index / columns) * height;
            for line in 0..height {
                let src = line * width * 4;
                let dst = ((y0 + line) * sheet_w + x0) * 4;
                sheet[dst..dst + width * 4].copy_from_slice(&frame[src..src + width * 4]);
            }
        }

        let file =
            std::fs::File::create(&path).map_err(|e| format!("cannot create {path}: {e}"))?;
        let writer = std::io::BufWriter::new(file);
        let (color, depth, data, table) = if palette_size >= 2 && palette_size <= 256 {
            let slots = palette_size.min(255);
            let (indices, table) = palette_mod::index_frame(&sheet, sheet_w, sheet_h, slots, true);
            (
                png::ColorType::Indexed,
                png::BitDepth::Eight,
                indices,
                table,
            )
        } else {
            (
                png::ColorType::Rgba,
                png::BitDepth::Eight,
                sheet,
                Vec::new(),
            )
        };
        let mut encoder = png::Encoder::new(writer, sheet_w as u32, sheet_h as u32);
        encoder.set_depth(depth);
        encoder.set_color(color);
        if color == png::ColorType::Indexed {
            encoder.set_palette(&table);
            encoder.set_trns(vec![0u8]);
        }
        let mut out = encoder.write_header().map_err(|e| format!("png: {e}"))?;
        out.write_image_data(&data)
            .map_err(|e| format!("png: {e}"))?;
        out.finish().map_err(|e| format!("png: {e}"))?;
        Ok(())
    })
    .map_err(PyValueError::new_err)?;
    Ok(())
}

/// Encode RGBA pixels as a PNG and wrap it in a base64 data URI.
#[pyfunction]
pub fn png_data_uri(
    py: Python<'_>,
    rgba: Vec<u8>,
    width: usize,
    height: usize,
) -> PyResult<String> {
    let encoded = py.allow_threads(|| crate::png::encode_rgba(&rgba, width, height));
    let bytes = encoded.map_err(PyValueError::new_err)?;
    use base64::Engine as _;
    Ok(format!(
        "data:image/png;base64,{}",
        base64::engine::general_purpose::STANDARD.encode(bytes)
    ))
}

/// Pick the step down from `settings` that brings an estimate inside `max_bytes`.
///
/// The steps are fixed so the policy is identical regardless of who calls it:
/// half the frame size, then half the frame count, then a minimal export at
/// 64 px and 12 frames. The first fit wins; the smallest step is the fallback.
#[pyfunction]
pub fn compression_steps(
    frame_size: i64,
    max_frames: i64,
    delay_ms: i64,
    size_bytes: i64,
    max_bytes: i64,
) -> Vec<(i64, i64, i64, bool)> {
    let frames = max_frames.max(1);
    let steps = [
        (frame_size, max_frames, delay_ms, false),
        ((frame_size / 2).max(64), max_frames, delay_ms, false),
        ((frame_size / 2).max(64), (max_frames / 2).max(8), 66, false),
        (64, 12, 100, true),
    ];
    for (size, count, delay, minimal) in steps {
        let scaled = (size_bytes as f64 * (count as f64 / frames as f64)) as i64;
        if scaled <= max_bytes {
            return vec![(size, count, delay, minimal)];
        }
    }
    vec![(64, 12, 100, true)]
}

/// RGBA buffer as base64 PNG, written with three channels when `has_alpha` is false.
#[pyfunction]
pub fn encode_rgba(
    py: Python<'_>,
    rgba: Vec<u8>,
    width: usize,
    height: usize,
    has_alpha: bool,
) -> PyResult<String> {
    let encoded = py.allow_threads(|| crate::png::encode(&rgba, width, height, has_alpha));
    let bytes = encoded.map_err(PyValueError::new_err)?;
    use base64::Engine as _;
    Ok(base64::engine::general_purpose::STANDARD
        .encode(bytes)
        .to_string())
}

/// Build an SVG document with every frame inlined as a PNG data URI.
///
/// Each entry is `(rgba, width, height)`; frames are placed at the document
/// origin and cycled through their `visibility` attribute when `animated`.
#[pyfunction]
pub fn svg_document(
    py: Python<'_>,
    frames: Vec<(Vec<u8>, usize, usize)>,
    width: usize,
    height: usize,
    delay_ms: usize,
    animated: bool,
) -> PyResult<String> {
    if frames.is_empty() || width == 0 || height == 0 {
        return Err(PyValueError::new_err("svg_document: empty animation"));
    }
    py.allow_threads(|| -> Result<String, String> {
        use base64::Engine as _;
        let engine = base64::engine::general_purpose::STANDARD;
        let total = (frames.len() * delay_ms.max(1)).max(1);
        let step = delay_ms.max(1);
        let mut body = String::new();
        for (index, (rgba, frame_w, frame_h)) in frames.iter().enumerate() {
            let png = crate::png::encode(rgba, *frame_w, *frame_h, false)?;
            let uri = engine.encode(png);
            if !animated || frames.len() == 1 {
                body.push_str(&format!(
                    "  <image xlink:href=\"data:image/png;base64,{uri}\" width=\"{width}\" height=\"{height}\" />\n"
                ));
                continue;
            }
            let hole = index as f64 / frames.len() as f64;
            let values = if index == 0 {
                "visible;hidden;visible"
            } else {
                "hidden;visible;hidden"
            };
            body.push_str(&format!(
                "  <image xlink:href=\"data:image/png;base64,{uri}\" width=\"{width}\" height=\"{height}\" visibility=\"{:.6}\">\n    <animate attributeName=\"visibility\" values=\"{values}\" keyTimes=\"0;{:.6};{:.6}\" dur=\"{total}ms\" repeatCount=\"indefinite\" />\n  </image>\n",
                 if index == 0 { 1.0 } else { 0.0 },
                hole,
                (hole + step as f64 / total as f64).min(1.0),
            ));
        }
        Ok(format!(
            "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\" width=\"{width}\" height=\"{height}\" viewBox=\"0 0 {width} {height}\">\n{body}</svg>\n"
        ))
    })
    .map_err(PyValueError::new_err)
}

/// Encode RGBA frames into a looping GIF on disk.
#[pyfunction]
pub fn write_gif(
    py: Python<'_>,
    frames: Vec<Vec<u8>>,
    width: usize,
    height: usize,
    delay_ms: u32,
    path: String,
    colours: u16,
) -> PyResult<usize> {
    if frames.is_empty() {
        return Err(PyValueError::new_err("write_gif: no frames"));
    }
    if width == 0 || height == 0 {
        return Err(PyValueError::new_err("write_gif: empty image"));
    }
    let expected = width * height * 4;
    for frame in &frames {
        if frame.len() != expected {
            return Err(PyValueError::new_err(
                "write_gif: frame size does not match",
            ));
        }
    }
    // GIF delays are counted in centiseconds.
    let delay = ((delay_ms / 10).clamp(1, 65535)) as u16;
    let colours = colours.clamp(2, 256) as usize;

    let size = py
        .allow_threads(|| -> Result<usize, String> {
            use gif::{Encoder, Frame, Repeat};

            let (first_indices, first_palette) =
                palette_mod::index_frame(&frames[0], width, height, colours, true);
            let file =
                std::fs::File::create(&path).map_err(|e| format!("cannot create {path}: {e}"))?;
            let mut encoder = Encoder::new(
                std::io::BufWriter::new(file),
                width as u16,
                height as u16,
                &first_palette,
            )
            .map_err(|e| format!("gif: {e}"))?;
            encoder
                .set_repeat(Repeat::Infinite)
                .map_err(|e| format!("gif repeat: {e}"))?;

            // Frames share the global palette so the colours never flicker.
            for (index, rgba) in frames.iter().enumerate() {
                let indices = if index == 0 {
                    first_indices.clone()
                } else {
                    palette_mod::index_frame(rgba, width, height, colours, true).0
                };
                let mut frame = Frame::default();
                frame.width = width as u16;
                frame.height = height as u16;
                frame.delay = delay;
                frame.transparent = Some(0);
                frame.buffer = std::borrow::Cow::Owned(indices);
                encoder
                    .write_frame(&frame)
                    .map_err(|e| format!("gif frame: {e}"))?;
            }
            drop(encoder);
            Ok(std::fs::metadata(&path)
                .map(|m| m.len() as usize)
                .unwrap_or(0))
        })
        .map_err(PyValueError::new_err)?;

    Ok(size)
}

/// Encode RGBA frames into an APNG on disk.
#[pyfunction]
pub fn write_apng(
    py: Python<'_>,
    frames: Vec<Vec<u8>>,
    width: usize,
    height: usize,
    delay_ms: u32,
    path: String,
) -> PyResult<usize> {
    if frames.is_empty() {
        return Err(PyValueError::new_err("write_apng: no frames"));
    }
    if width == 0 || height == 0 {
        return Err(PyValueError::new_err("write_apng: empty image"));
    }
    let expected = width * height * 4;
    for frame in &frames {
        if frame.len() != expected {
            return Err(PyValueError::new_err(
                "write_apng: frame size does not match",
            ));
        }
    }
    let numerator = (delay_ms.max(10) / 10).clamp(1, 65535) as u16;

    let size = py
        .allow_threads(|| -> Result<usize, String> {
            use std::io::BufWriter;

            let file =
                std::fs::File::create(&path).map_err(|e| format!("cannot create {path}: {e}"))?;
            let mut encoder = png::Encoder::new(BufWriter::new(file), width as u32, height as u32);
            encoder.set_color(png::ColorType::Rgba);
            encoder.set_depth(png::BitDepth::Eight);
            encoder
                .set_animated(frames.len() as u32, 0)
                .map_err(|e| format!("apng: {e}"))?;
            let mut writer = encoder
                .write_header()
                .map_err(|e| format!("apng header: {e}"))?;
            for rgba in &frames {
                writer
                    .set_frame_delay(numerator, 100)
                    .map_err(|e| format!("apng delay: {e}"))?;
                writer
                    .write_image_data(rgba)
                    .map_err(|e| format!("apng frame: {e}"))?;
            }
            writer.finish().map_err(|e| format!("apng finish: {e}"))?;
            Ok(std::fs::metadata(&path)
                .map(|m| m.len() as usize)
                .unwrap_or(0))
        })
        .map_err(PyValueError::new_err)?;

    Ok(size)
}
