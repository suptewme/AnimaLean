//! GIF and APNG encoding.
//!
//! Both formats need a palette and a per-frame index plane. The quantiser lives
//! in `palette.rs`, so the container work stays here: a GIF with one global
//! palette and an APNG whose frames are written straight from RGBA.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::palette as palette_mod;

/// Encode RGBA frames into an animated GIF on disk.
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
            return Err(PyValueError::new_err("write_gif: frame size does not match"));
        }
    }
    // GIF delays are counted in centiseconds.
    let delay = ((delay_ms / 10).clamp(1, 65535)) as u16;
    let colours = colours.clamp(2, 256) as usize;

    let size = py
        .allow_threads(|| -> Result<usize, String> {
            use gif::{Encoder, Frame, Repeat};

            let (first_indices, first_palette) = palette_mod::index_frame(&frames[0], width, height, colours, true);
            let file = std::fs::File::create(&path).map_err(|e| format!("cannot create {path}: {e}"))?;
            let mut encoder = Encoder::new(std::io::BufWriter::new(file), width as u16, height as u16, &first_palette)
                .map_err(|e| format!("gif: {e}"))?;
            encoder.set_repeat(Repeat::Infinite).map_err(|e| format!("gif repeat: {e}"))?;

            // Frames share the global palette so the colours never flicker.
            for (index, rgba) in frames.iter().enumerate() {
                let indices = if index == 0 { first_indices.clone() } else { palette_mod::index_frame(rgba, width, height, colours, true).0 };
                let mut frame = Frame::default();
                frame.width = width as u16;
                frame.height = height as u16;
                frame.delay = delay;
                frame.transparent = Some(0);
                frame.buffer = std::borrow::Cow::Owned(indices);
                encoder.write_frame(&frame).map_err(|e| format!("gif frame: {e}"))?;
            }
            drop(encoder);
            Ok(std::fs::metadata(&path).map(|m| m.len() as usize).unwrap_or(0))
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
            return Err(PyValueError::new_err("write_apng: frame size does not match"));
        }
    }
    let numerator = (delay_ms.max(10) / 10).clamp(1, 65535) as u16;

    let size = py
        .allow_threads(|| -> Result<usize, String> {
            use std::io::BufWriter;

            let file = std::fs::File::create(&path).map_err(|e| format!("cannot create {path}: {e}"))?;
            let mut encoder = png::Encoder::new(BufWriter::new(file), width as u32, height as u32);
            encoder.set_color(png::ColorType::Rgba);
            encoder.set_depth(png::BitDepth::Eight);
            encoder
                .set_animated(frames.len() as u32, 0)
                .map_err(|e| format!("apng: {e}"))?;
            let mut writer = encoder.write_header().map_err(|e| format!("apng header: {e}"))?;
            for rgba in &frames {
                writer
                    .set_frame_delay(numerator, 100)
                    .map_err(|e| format!("apng delay: {e}"))?;
                writer
                    .write_image_data(rgba)
                    .map_err(|e| format!("apng frame: {e}"))?;
            }
            writer.finish().map_err(|e| format!("apng finish: {e}"))?;
            Ok(std::fs::metadata(&path).map(|m| m.len() as usize).unwrap_or(0))
        })
        .map_err(PyValueError::new_err)?;

    Ok(size)
}
