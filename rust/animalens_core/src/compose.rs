//! Palette work shared by the sprite-sheet writer and the GIF/APNG path.
//!
//! The whole sheet is composed here instead of in Python loops: every pixel
//! lookup is a table read, and the table is built once from the median-cut
//! palette produced by `palette.rs`.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use rayon::prelude::*;

/// Compose frames into a grid, returning an RGBA canvas.
///
/// Frames must all have `frame_width × frame_height × 4` bytes; the canvas is
/// fully transparent outside the tiles.
#[pyfunction]
pub fn grid_rgba(
    py: Python<'_>,
    frames: Vec<Bound<'_, PyBytes>>,
    frame_width: usize,
    frame_height: usize,
    columns: usize,
    rows: usize,
    background: (u8, u8, u8, u8),
) -> PyResult<Py<PyBytes>> {
    if columns == 0 || rows == 0 {
        return Err(PyValueError::new_err("grid_rgba: grid must be non-empty"));
    }
    if frames.is_empty() {
        return Err(PyValueError::new_err("grid_rgba: no frames supplied"));
    }
    let owned: Vec<Vec<u8>> = frames
        .iter()
        .map(|frame| {
            let bytes = frame.as_bytes();
            if bytes.len() != frame_width * frame_height * 4 {
                return Err(PyValueError::new_err(format!(
                    "grid_rgba: expected {} bytes per frame, got {}",
                    frame_width * frame_height * 4,
                    bytes.len()
                )));
            }
            Ok(bytes.to_vec())
        })
        .collect::<PyResult<_>>()?;

    let (br, bg, bb, ba) = background;
    let canvas_width = frame_width * columns;
    let canvas_height = frame_height * rows;
    let canvas = py.allow_threads(move || {
        let mut canvas = vec![0u8; canvas_width * canvas_height * 4];
        if ba != 0 {
            for pixel in canvas.chunks_exact_mut(4) {
                pixel.copy_from_slice(&[br, bg, bb, ba]);
            }
        }
        let stride = frame_width * 4;
        for (index, frame) in owned.iter().enumerate() {
            if index >= columns * rows {
                break;
            }
            let x0 = (index % columns) * frame_width;
            let y0 = (index / columns) * frame_height;
            for line in 0..frame_height {
                let src = line * stride;
                let dst = ((y0 + line) * canvas_width + x0) * 4;
                canvas[dst..dst + stride].copy_from_slice(&frame[src..src + stride]);
            }
        }
        canvas
    });

    Ok(PyBytes::new_bound(py, &canvas).unbind())
}

/// Map RGBA pixels to palette indices, returning the index plane and a copy
/// of the palette used (RGB triplets). Pixels with alpha below `alpha_floor`
/// get index `transparent`, when that slot exists.
#[pyfunction]
pub fn index_plane(
    py: Python<'_>,
    rgba: Bound<'_, PyBytes>,
    width: usize,
    height: usize,
    palette: Vec<(u8, u8, u8)>,
    alpha_floor: u8,
) -> PyResult<(Py<PyBytes>, Vec<(u8, u8, u8)>)> {
    let data = rgba.as_bytes();
    if width == 0 || height == 0 {
        return Err(PyValueError::new_err("index_plane: empty image"));
    }
    if data.len() != width * height * 4 {
        return Err(PyValueError::new_err(
            "index_plane: RGBA length does not match",
        ));
    }
    if palette.is_empty() || palette.len() > 256 {
        return Err(PyValueError::new_err(
            "index_plane: palette must hold 1..256 colours",
        ));
    }
    // Build a coarse 5-bit lookup: 32³ entries, nearest palette entry wins.
    let mut lut = vec![0u8; 32 * 32 * 32];
    let mut reps: Vec<[u8; 3]> = vec![[0, 0, 0]; 32 * 32 * 32];
    for r in 0..32u32 {
        for g in 0..32u32 {
            for b in 0..32u32 {
                let (cr, cg, cb) = (r * 8 + 4, g * 8 + 4, b * 8 + 4);
                let mut best = 0usize;
                let mut best_d = u32::MAX;
                for (i, (pr, pg, pb)) in palette.iter().enumerate() {
                    let d = (cr as i32 - *pr as i32).pow(2) as u32
                        + (cg as i32 - *pg as i32).pow(2) as u32
                        + (cb as i32 - *pb as i32).pow(2) as u32;
                    if d < best_d {
                        best_d = d;
                        best = i;
                    }
                }
                let slot = (r * 1024 + g * 32 + b) as usize;
                lut[slot] = best as u8;
                reps[slot] = [palette[best].0, palette[best].1, palette[best].2];
            }
        }
    }

    let indices = py.allow_threads(move || {
        let mut out = vec![0u8; width * height];
        out.par_chunks_mut(width).enumerate().for_each(|(y, row)| {
            for (x, slot) in row.iter_mut().enumerate() {
                let pixel = &data[(y * width + x) * 4..][..4];
                if pixel[3] < alpha_floor {
                    *slot = 0;
                    continue;
                }
                let key = ((pixel[2] as usize) >> 3) * 1024
                    + ((pixel[1] as usize) >> 3) * 32
                    + ((pixel[0] as usize) >> 3);
                *slot = lut[key];
            }
        });
        out
    });

    Ok((PyBytes::new_bound(py, &indices).unbind(), palette))
}
