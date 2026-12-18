//! Shared-timeline trimming helpers.
//!
//! Picking the crop box for a sequence of frames means scanning alpha for every
//! pixel of every frame; that is the one piece of the trim UI that does not
//! belong on the Tk thread.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use rayon::prelude::*;

fn opacity(pixel: &[u8]) -> u8 {
    if pixel.len() < 4 {
        return 255;
    }
    pixel[3]
}

/// Bounding box of every pixel that is not fully transparent.
///
/// Returns `(min_x, min_y, max_x, max_y)` with exclusive maxima, or an empty
/// box when the frames are fully transparent.
#[pyfunction]
pub fn alpha_bounds(
    py: Python<'_>,
    frames: Vec<Bound<'_, PyBytes>>,
    width: usize,
    height: usize,
) -> PyResult<(usize, usize, usize, usize)> {
    if width == 0 || height == 0 {
        return Err(PyValueError::new_err("alpha_bounds: empty image"));
    }
    let owned: Vec<Vec<u8>> = frames
        .iter()
        .map(|frame| {
            let bytes = frame.as_bytes();
            if bytes.len() != width * height * 4 {
                return Err(PyValueError::new_err(format!(
                    "alpha_bounds: expected {} bytes, got {}",
                    width * height * 4,
                    bytes.len()
                )));
            }
            Ok(bytes.to_vec())
        })
        .collect::<PyResult<_>>()?;

    let bounds = py.allow_threads(move || {
        owned
            .par_iter()
            .fold(
                || (usize::MAX, usize::MAX, 0usize, 0usize),
                |(min_x, min_y, max_x, max_y), frame| {
                    let mut acc = (min_x, min_y, max_x, max_y);
                    for y in 0..height {
                        for x in 0..width {
                            let alpha = opacity(&frame[(y * width + x) * 4..][..4]);
                            if alpha == 0 {
                                continue;
                            }
                            acc.0 = acc.0.min(x);
                            acc.1 = acc.1.min(y);
                            acc.2 = acc.2.max(x + 1);
                            acc.3 = acc.3.max(y + 1);
                        }
                    }
                    acc
                },
            )
            .reduce(
                || (usize::MAX, usize::MAX, 0usize, 0usize),
                |a, b| (a.0.min(b.0), a.1.min(b.1), a.2.max(b.2), a.3.max(b.3)),
            )
    });

    if bounds.0 == usize::MAX {
        return Ok((0, 0, 0, 0));
    }
    Ok(bounds)
}
