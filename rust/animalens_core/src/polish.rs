//! Post-processing applied to every decoded frame before it leaves the kernel.
//!
//! Copy, pad and background flattening are one-pixel-per-pixel jobs; running
//! them in Python keeps the GIL held and stalls the preview for large clips.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use rayon::prelude::*;

fn check(width: usize, height: usize, data_len: usize, what: &str) -> PyResult<()> {
    if width == 0 || height == 0 {
        return Err(PyValueError::new_err(format!("{what}: empty image")));
    }
    if data_len != width.saturating_mul(height).saturating_mul(4) {
        return Err(PyValueError::new_err(format!(
            "{what}: expected {} bytes of RGBA, got {data_len}",
            width * height * 4
        )));
    }
    Ok(())
}

/// Forget the colour of fully transparent pixels so PNG and GIF encoders can
/// merge identical cells. Returns a fresh buffer.
#[pyfunction]
pub fn clean_alpha(py: Python<'_>, rgba: Bound<'_, PyBytes>, width: usize, height: usize) -> PyResult<Py<PyBytes>> {
    let data = rgba.as_bytes();
    check(width, height, data.len(), "clean_alpha")?;
    let out = py.allow_threads(|| {
        let mut out = data.to_vec();
        for pixel in out.chunks_exact_mut(4) {
            if pixel[3] == 0 {
                pixel[0] = 0;
                pixel[1] = 0;
                pixel[2] = 0;
            }
        }
        out
    });
    Ok(PyBytes::new_bound(py, &out).unbind())
}

/// Composite frames over a flat colour. Input RGBA, output RGBA with alpha 255.
#[pyfunction]
pub fn flatten_rgba(
    py: Python<'_>,
    frames: Vec<Bound<'_, PyBytes>>,
    width: usize,
    height: usize,
    red: u8,
    green: u8,
    blue: u8,
) -> PyResult<Vec<Py<PyBytes>>> {
    if frames.is_empty() {
        return Err(PyValueError::new_err("flatten_rgba: no frames supplied"));
    }
    let owned: Vec<Vec<u8>> = frames
        .iter()
        .map(|frame| {
            let bytes = frame.as_bytes();
            check(width, height, bytes.len(), "flatten_rgba")?;
            Ok(bytes.to_vec())
        })
        .collect::<PyResult<_>>()?;

    let out: Vec<Vec<u8>> = py.allow_threads(move || {
        owned
            .par_iter()
            .map(|frame| {
                let mut out = Vec::with_capacity(width * height * 4);
                for pixel in frame.chunks_exact(4) {
                    let alpha = pixel[3] as u32;
                    let keep = 255 - alpha;
                    out.push(((pixel[2] as u32 * alpha + blue as u32 * keep) / 255) as u8);
                    out.push(((pixel[1] as u32 * alpha + green as u32 * keep) / 255) as u8);
                    out.push(((pixel[0] as u32 * alpha + red as u32 * keep) / 255) as u8);
                    out.push(255);
                }
                out
            })
            .collect()
    });

    Ok(out.iter().map(|frame| PyBytes::new_bound(py, frame).unbind()).collect())
}

/// Place a frame on a larger transparent canvas, keeping the aspect ratio.
#[pyfunction]
pub fn pad_rgba(
    py: Python<'_>,
    rgba: Bound<'_, PyBytes>,
    width: usize,
    height: usize,
    pad: usize,
    top: usize,
    left: usize,
) -> PyResult<Py<PyBytes>> {
    let data = rgba.as_bytes();
    check(width, height, data.len(), "pad_rgba")?;
    // The frame may sit anywhere inside the padded canvas, or partly outside
    // it (centred crops), so the destination rectangle is clipped first.
    let out_width = width + pad * 2;
    let out_height = height + pad * 2;
    let metadata = py.allow_threads(move || {
        let mut out = vec![0u8; out_width * out_height * 4];
        let src_x0 = left.min(out_width);
        let src_y0 = top.min(out_height);
        if src_y0 >= height {
            return out;
        }
        // Only the part of the frame that lands inside the canvas is copied.
        let columns = width.saturating_sub(src_x0).min(out_width - src_x0);
        let rows = (height - src_y0).min(out_height - src_y0);
        for row in 0..rows {
            let dst = ((src_y0 + row) * out_width + src_x0) * 4;
            let start = (row * width + src_x0) * 4;
            out[dst..dst + columns * 4].copy_from_slice(&data[start..start + columns * 4]);
        }
        out
    });
    Ok(PyBytes::new_bound(py, &metadata).unbind())
}
