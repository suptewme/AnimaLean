//! Sprite-sheet layout. Mirrors the Python reference so both stay in lock-step.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rayon::iter::IntoParallelIterator;
use rayon::iter::ParallelIterator;

fn score(empty: usize, width: f64, height: f64) -> (usize, f64) {
    if height <= 0.0 {
        return (empty, f64::INFINITY);
    }
    (empty, (width / height).ln().abs())
}

/// Return `(columns, rows)` minimising empty cells then aspect skew.
#[pyfunction]
pub fn optimal_grid(
    py: Python<'_>,
    frame_count: usize,
    frame_width: usize,
    frame_height: usize,
    max_columns: usize,
) -> PyResult<(usize, usize)> {
    if frame_count == 0 {
        return Err(PyValueError::new_err("frame_count must be positive"));
    }
    if frame_width == 0 || frame_height == 0 {
        return Err(PyValueError::new_err("frame dimensions must be positive"));
    }
    let limit = max_columns.min(frame_count).max(1);

    let best = py.allow_threads(move || {
        (1..=limit)
            .into_par_iter()
            .map(|columns| {
                let rows = (frame_count + columns - 1) / columns;
                let empty = columns * rows - frame_count;
                let sheet_w = (columns * frame_width) as f64;
                let sheet_h = (rows * frame_height) as f64;
                (score(empty, sheet_w, sheet_h), columns, rows)
            })
            .min_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal))
    });

    match best {
        Some((_, columns, rows)) => Ok((columns, rows)),
        None => Err(PyValueError::new_err("no valid layout")),
    }
}

#[pyfunction]
pub fn pack_offsets(
    columns: usize,
    rows: usize,
    frame_count: usize,
    frame_width: usize,
    frame_height: usize,
) -> PyResult<Vec<(usize, usize)>> {
    if columns == 0 || rows == 0 {
        return Err(PyValueError::new_err("columns and rows must be positive"));
    }
    if columns * rows < frame_count {
        return Err(PyValueError::new_err(
            "grid is too small for the frame count",
        ));
    }
    Ok((0..frame_count)
        .map(|index| {
            (
                (index % columns) * frame_width,
                (index / columns) * frame_height,
            )
        })
        .collect())
}
