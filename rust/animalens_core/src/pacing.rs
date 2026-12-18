//! Frame pacing: which frames of a clip land in the export and how fast.
//!
//! The GUI lets the user trim, reverse and slow a clip down; the numbers that
//! come out of that (indices, delays, delay in milliseconds) are pure integer
//! work and belong here so the preview and the encoder agree.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// Evenly spaced sample of `count` frame indices out of `total`, inclusive of
/// both ends. Returns `count` indices, entries repeat when `total < count`.
#[pyfunction]
pub fn even_indices(total: usize, count: usize) -> PyResult<Vec<usize>> {
    if total == 0 {
        return Err(PyValueError::new_err("even_indices: empty source"));
    }
    if count == 0 {
        return Ok(Vec::new());
    }
    if total == 1 {
        return Ok(vec![0; count]);
    }
    let span = (total - 1) as f64;
    let last = (count - 1) as f64;
    Ok((0..count)
        .map(|index| {
            let position = if count == 1 {
                0.0
            } else {
                index as f64 * span / last
            };
            (position.round() as usize).min(total - 1)
        })
        .collect())
}

/// Integer median of the delays; `fallback` when the list is empty.
#[pyfunction]
pub fn median_delay(delays: Vec<i64>, fallback: i64) -> i64 {
    if delays.is_empty() {
        return fallback;
    }
    let mut sorted = delays;
    sorted.sort_unstable();
    sorted[sorted.len() / 2]
}

/// Milliseconds per frame for a frame rate; `fallback` when `fps` is not
/// positive.
#[pyfunction]
pub fn delay_for_fps(fps: f64, fallback: i64) -> i64 {
    if fps <= 0.0 || !fps.is_finite() {
        return fallback.max(1);
    }
    ((1000.0 / fps).round() as i64).max(1)
}

/// Number of source frames to keep when at most `max_frames` are exported.
#[pyfunction]
pub fn sample_step(total_frames: usize, max_frames: usize) -> usize {
    if total_frames == 0 || max_frames == 0 {
        return 1;
    }
    (total_frames / max_frames).max(1)
}
