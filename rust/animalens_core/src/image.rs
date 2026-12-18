//! Nearest-neighbour image resize and frame montage.
//!
//! Buffers are raw `width * height * 4` RGBA rows. Nearest sampling keeps the
//! result deterministic and fast enough to preview large sprite sheets while a
//! slider is being dragged.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use rayon::prelude::*;

fn validate(width: usize, height: usize, data_len: usize, what: &str) -> PyResult<()> {
    if width == 0 || height == 0 {
        return Err(PyValueError::new_err(format!("{what}: empty image")));
    }
    if data_len != width.saturating_mul(height).saturating_mul(4) {
        return Err(PyValueError::new_err(format!(
            "{what}: expected {} bytes for RGBA data, got {data_len}",
            width * height * 4
        )));
    }
    Ok(())
}

/// Resize an RGBA image to `out_width * out_height`, sampling nearest pixels.
#[pyfunction]
pub fn resize_rgba(
    py: Python<'_>,
    rgba: Bound<'_, PyBytes>,
    width: usize,
    height: usize,
    out_width: usize,
    out_height: usize,
) -> PyResult<Py<PyBytes>> {
    let data = rgba.as_bytes();
    validate(width, height, data.len(), "resize_rgba")?;
    if out_width == 0 || out_height == 0 {
        return Err(PyValueError::new_err(
            "resize_rgba: target size must be positive",
        ));
    }
    if out_width.saturating_mul(out_height) > 1 << 26 {
        return Err(PyValueError::new_err(
            "resize_rgba: target image is too large",
        ));
    }

    let output = py.allow_threads(|| {
        let mut out = vec![0u8; out_width * out_height * 4];
        let x_map: Vec<usize> = (0..out_width)
            .map(|x| (x * width / out_width).min(width - 1))
            .collect();
        out.par_chunks_mut(out_width * 4)
            .enumerate()
            .for_each(|(y, row)| {
                let source_y = (y * height / out_height).min(height - 1);
                let source = &data[source_y * width * 4..(source_y + 1) * width * 4];
                for (x, pixel) in row.chunks_exact_mut(4).enumerate() {
                    let sx = x_map[x] * 4;
                    pixel.copy_from_slice(&source[sx..sx + 4]);
                }
            });
        out
    });

    Ok(PyBytes::new_bound(py, &output).unbind())
}

/// Lay frames out in a grid of `columns x rows` cells on a transparent canvas.
///
/// Every input frame is a flat `frame_width * frame_height * 4` buffer; frames
/// that do not fit the grid are ignored.
#[pyfunction]
pub fn montage_rgba(
    py: Python<'_>,
    frames: Vec<Bound<'_, PyBytes>>,
    frame_width: usize,
    frame_height: usize,
    columns: usize,
    rows: usize,
) -> PyResult<(Py<PyBytes>, usize, usize)> {
    if columns == 0 || rows == 0 {
        return Err(PyValueError::new_err(
            "montage_rgba: grid must be non-empty",
        ));
    }
    if frames.is_empty() {
        return Err(PyValueError::new_err("montage_rgba: no frames supplied"));
    }
    let owned: Vec<Vec<u8>> = frames
        .iter()
        .map(|frame| {
            let bytes = frame.as_bytes();
            validate(frame_width, frame_height, bytes.len(), "montage_rgba")?;
            Ok(bytes.to_vec())
        })
        .collect::<PyResult<_>>()?;

    let canvas_width = frame_width * columns;
    let canvas_height = frame_height * rows;
    let output = py.allow_threads(move || {
        let mut canvas = vec![0u8; canvas_width * canvas_height * 4];
        for (index, frame) in owned.iter().enumerate() {
            if index >= columns * rows {
                break;
            }
            let column = index % columns;
            let row = index / columns;
            for line in 0..frame_height {
                let src_start = line * frame_width * 4;
                let dst_y = row * frame_height + line;
                let dst_start = (dst_y * canvas_width + column * frame_width) * 4;
                canvas[dst_start..dst_start + frame_width * 4]
                    .copy_from_slice(&frame[src_start..src_start + frame_width * 4]);
            }
        }
        canvas
    });

    Ok((
        PyBytes::new_bound(py, &output).unbind(),
        canvas_width,
        canvas_height,
    ))
}
