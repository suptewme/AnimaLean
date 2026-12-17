//! What a source can become: capability reasons and grid planning.
//!
//! The matrix decides which targets the GUI offers for a file, and the grid
//! planner decides how the frames are laid out on a sheet. Both are small,
//! deterministic rules that the engine and the UI must agree on.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// Reasons a target is not offered; an empty list means it is.
///
/// `source_kind` is one of the `SourceType` values, `rejects_vector_still`
/// tells whether the target is a video/GIF container.
#[pyfunction]
pub fn compatibility_reasons(
    source_kind: &str,
    is_animated: bool,
    has_alpha: bool,
    is_vector: bool,
    target_requires_animation: bool,
    target_allows_still: bool,
    target_needs_alpha: bool,
    target_accepts_json: bool,
    target_rejects_vector_still: bool,
) -> Vec<String> {
    let mut reasons = Vec::new();
    if target_requires_animation && !is_animated {
        reasons.push("source is not animated".to_string());
    }
    if !target_allows_still && source_kind == "static_image" && !is_animated {
        reasons.push("needs animation".to_string());
    }
    if target_needs_alpha && !has_alpha && source_kind == "vector" {
        reasons.push("vector sources are rasterised later; alpha depends on background".to_string());
    }
    if is_vector && target_rejects_vector_still && !is_animated {
        reasons.push("vector stills should be exported as SVG".to_string());
    }
    if source_kind == "json" && !target_accepts_json {
        reasons.push("JSON sources can only be re-exported as JSON".to_string());
    }
    reasons
}

/// `(columns, rows)` with the fewest empty cells, then the squarest sheet.
#[pyfunction]
pub fn plan_grid(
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
    let limit = frame_count.min(max_columns.max(1));
    let mut best = (1usize, frame_count);
    let mut best_empty = usize::MAX;
    let mut best_skew = f64::INFINITY;
    for columns in 1..=limit {
        let rows = frame_count.div_ceil(columns);
        let empty = columns * rows - frame_count;
        let aspect = (columns * frame_width) as f64 / (rows * frame_height) as f64;
        let skew = aspect.ln().abs();
        if empty < best_empty || (empty == best_empty && skew < best_skew) {
            best_empty = empty;
            best_skew = skew;
            best = (columns, rows);
        }
    }
    Ok(best)
}

/// Largest `(w, h)` with the source aspect that fits the box.
#[pyfunction]
pub fn fit_inside(width: i64, height: i64, box_width: i64, box_height: i64, limit_one: bool) -> (i64, i64) {
    if width <= 0 || height <= 0 {
        return (box_width, box_height);
    }
    let scale_w = box_width as f64 / width as f64;
    let scale_h = box_height as f64 / height as f64;
    let mut scale = scale_w.min(scale_h);
    if limit_one {
        scale = scale.min(1.0);
    }
    let width_scaled = (width as f64 * scale).round().max(1.0) as i64;
    let height_scaled = (height as f64 * scale).round().max(1.0) as i64;
    (width_scaled, height_scaled)
}

/// Text shown when a file overshoots a hard size limit.
#[pyfunction]
pub fn byte_overflow_message(size_bytes: i64, limit_bytes: i64) -> String {
    let overflow = if limit_bytes > 0 {
        size_bytes as f64 / limit_bytes as f64 - 1.0
    } else {
        0.0
    };
    format!("{size_bytes} bytes exceed the {limit_bytes} byte limit by {:.0}%", overflow * 100.0)
}

/// Clamp a trim range to `[0, total)`; `end` is exclusive and never empty.
#[pyfunction]
pub fn clamp_span(start: i64, end: i64, total: i64) -> (i64, i64) {
    if total <= 0 {
        return (0, 0);
    }
    let begin = start.clamp(0, total - 1);
    let stop = end.clamp(begin + 1, total);
    (begin, stop)
}

/// Parse `#rrggbb` or `#rgb` into `(r, g, b)`; `None` when invalid.
#[pyfunction]
pub fn parse_colour(text: &str) -> Option<(u8, u8, u8)> {
    let hex = text.trim().trim_start_matches('#');
    let expanded = match hex.len() {
        3 => {
            let mut out = String::with_capacity(6);
            for char in hex.chars() {
                out.push(char);
                out.push(char);
            }
            out
        }
        6 => hex.to_string(),
        _ => return None,
    };
    let parse = |range: std::ops::Range<usize>| u8::from_str_radix(&expanded[range], 16).ok();
    Some((parse(0..2)?, parse(2..4)?, parse(4..6)?))
}

/// Largest size that fits a square `limit` box, never zero.
#[pyfunction]
pub fn fit_size(width: i64, height: i64, limit: i64) -> (i64, i64) {
    if width <= 0 || height <= 0 {
        return (limit, limit);
    }
    let scale = (limit as f64 / width as f64).min(limit as f64 / height as f64);
    (
        (width as f64 * scale).round().max(1.0) as i64,
        (height as f64 * scale).round().max(1.0) as i64,
    )
}

/// `(step, delay_ms)` that resamples a clip to `target_fps`; step 1 keeps all.
#[pyfunction]
pub fn fps_step(delays: Vec<i64>, target_fps: i64) -> (usize, i64) {
    let delay = (1000 / target_fps.max(1)).max(1);
    if delays.is_empty() || target_fps <= 0 {
        return (1, delay);
    }
    let mut sorted = delays;
    sorted.sort_unstable();
    let median = sorted[sorted.len() / 2].max(1);
    let source_fps = 1000.0 / median as f64;
    if source_fps <= target_fps as f64 {
        return (1, delay);
    }
    ((source_fps / target_fps as f64).round().max(1.0) as usize, delay)
}

/// Split `frame_count` into one cell per frame on a `columns`-wide grid.
#[pyfunction]
pub fn tile_offsets(frame_count: usize, columns: usize, tile_w: usize, tile_h: usize) -> Vec<(usize, usize)> {
    if columns == 0 {
        return Vec::new();
    }
    (0..frame_count)
        .map(|index| ((index % columns) * tile_w, (index / columns) * tile_h))
        .collect()
}
