//! Palette quantisation on flat RGB byte slices.
//!
//! Input is a contiguous `width * height * 3` buffer; output is an index per
//! pixel plus the palette. Median-cut keeps large flat regions clean, which is
//! what makes APNG and CSS output look sharp instead of dithered.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use rayon::prelude::*;
use std::collections::HashMap;

#[derive(Clone, Copy, PartialEq, Eq, Hash)]
struct Rgb(u8, u8, u8);

fn quantise_axis(values: &mut Vec<(Rgb, u64)>, channel: usize) {
    values.sort_unstable_by_key(|(colour, _)| match channel {
        0 => colour.0,
        1 => colour.1,
        _ => colour.2,
    });
}

fn split_bucket(bucket: &[(Rgb, u64)], depth: u32) -> (Vec<(Rgb, u64)>, Vec<(Rgb, u64)>) {
    let channel = (depth % 3) as usize;
    let mut sorted = bucket.to_vec();
    quantise_axis(&mut sorted, channel);
    let total: u64 = sorted.iter().map(|(_, count)| *count).sum();
    let half = total / 2;
    let mut running = 0u64;
    let mut split_at = 1;
    for (index, (_, count)) in sorted.iter().enumerate() {
        running += *count;
        if running >= half {
            split_at = (index + 1).min(sorted.len().saturating_sub(1)).max(1);
            break;
        }
    }
    let right = sorted.split_off(split_at);
    (sorted, right)
}

fn median_cut(histogram: Vec<(Rgb, u64)>, colours: usize) -> Vec<Rgb> {
    let mut buckets: Vec<Vec<(Rgb, u64)>> = vec![histogram];
    while buckets.len() < colours {
        let mut best_index = None;
        let mut best_score = 0u64;
        for (index, bucket) in buckets.iter().enumerate() {
            if bucket.len() < 2 {
                continue;
            }
            let score: u64 = bucket.iter().map(|(_, count)| *count).sum();
            if score > best_score {
                best_score = score;
                best_index = Some(index);
            }
        }
        let Some(index) = best_index else { break };
        let bucket = buckets.remove(index);
        let depth = (buckets.len() as u32) % 3;
        let (left, right) = split_bucket(&bucket, depth);
        if !left.is_empty() {
            buckets.push(left);
        }
        if !right.is_empty() {
            buckets.push(right);
        }
    }
    buckets
        .iter()
        .map(|bucket| {
            let mut sums = [0u64; 3];
            let mut weight = 0u64;
            for (colour, count) in bucket {
                sums[0] += colour.0 as u64 * *count;
                sums[1] += colour.1 as u64 * *count;
                sums[2] += colour.2 as u64 * *count;
                weight += *count;
            }
            let denom = weight.max(1);
            Rgb(
                (sums[0] / denom) as u8,
                (sums[1] / denom) as u8,
                (sums[2] / denom) as u8,
            )
        })
        .collect()
}

fn nearest(palette: &[Rgb], colour: Rgb) -> u8 {
    let mut best = 0u8;
    let mut best_distance = u32::MAX;
    for (index, candidate) in palette.iter().enumerate() {
        let dr = candidate.0 as i32 - colour.0 as i32;
        let dg = candidate.1 as i32 - colour.1 as i32;
        let db = candidate.2 as i32 - colour.2 as i32;
        let distance = (dr * dr + dg * dg + db * db) as u32;
        if distance < best_distance {
            best_distance = distance;
            best = index as u8;
        }
    }
    best
}

/// Quantise one RGBA frame for GIF: returns indices and a 256-entry RGB palette.
///
/// The first slot stays transparent so the frames composite cleanly; when
/// `transparent` is false the slot is filled with the dominant colour.
pub(crate) fn index_frame(
    rgba: &[u8],
    width: usize,
    height: usize,
    colours: usize,
    transparent: bool,
) -> (Vec<u8>, Vec<u8>) {
    let mut histogram: HashMap<Rgb, u64> = HashMap::with_capacity(rgba.len() / 4);
    for pixel in rgba.chunks_exact(4) {
        if pixel[3] < 8 {
            continue;
        }
        *histogram
            .entry(Rgb(pixel[2], pixel[1], pixel[0]))
            .or_insert(0) += 1;
    }
    let slots = colours.saturating_sub(1).clamp(2, 255);
    let entries: Vec<(Rgb, u64)> = histogram.into_iter().collect();
    let mut palette = if entries.is_empty() {
        vec![Rgb(0, 0, 0)]
    } else {
        median_cut(entries, slots)
    };
    // Slot zero is the transparency entry; opaque colours start at one.
    palette.insert(0, Rgb(0, 0, 0));
    if !transparent {
        let last = palette.len() - 1;
        palette.swap(0, last.max(1).min(last));
    }

    let mut indices = Vec::with_capacity(width * height);
    for pixel in rgba.chunks_exact(4) {
        if pixel[3] < 8 {
            indices.push(0);
            continue;
        }
        indices.push(nearest(&palette, Rgb(pixel[2], pixel[1], pixel[0])).max(1));
    }

    let mut table = vec![0u8; 256 * 3];
    for (index, colour) in palette.iter().enumerate() {
        table[index * 3] = colour.0;
        table[index * 3 + 1] = colour.1;
        table[index * 3 + 2] = colour.2;
    }
    (indices, table)
}

/// Quantise an RGB buffer, returning `(index_bytes, palette_bytes)`.
#[pyfunction]
pub fn quantise_rows(
    py: Python<'_>,
    rgb: Bound<'_, PyBytes>,
    colours: usize,
) -> PyResult<(Py<PyBytes>, Py<PyBytes>)> {
    let data = rgb.as_bytes().to_vec();
    if data.len() % 3 != 0 {
        return Err(PyValueError::new_err(
            "buffer length must be a multiple of 3",
        ));
    }
    if !(2..=256).contains(&colours) {
        return Err(PyValueError::new_err("colours must be between 2 and 256"));
    }

    let (indices, palette) = py.allow_threads(move || {
        let mut histogram: HashMap<Rgb, u64> = HashMap::with_capacity(data.len() / 3);
        for pixel in data.chunks_exact(3) {
            *histogram
                .entry(Rgb(pixel[0], pixel[1], pixel[2]))
                .or_insert(0) += 1;
        }
        let entries: Vec<(Rgb, u64)> = histogram.into_iter().collect();
        let palette = median_cut(entries, colours);
        let indices: Vec<u8> = data
            .par_chunks_exact(3)
            .map(|pixel| nearest(&palette, Rgb(pixel[0], pixel[1], pixel[2])))
            .collect();
        let mut palette_bytes = Vec::with_capacity(palette.len() * 3);
        for colour in &palette {
            palette_bytes.extend_from_slice(&[colour.0, colour.1, colour.2]);
        }
        (indices, palette_bytes)
    });

    Ok((
        PyBytes::new_bound(py, &indices).unbind(),
        PyBytes::new_bound(py, &palette).unbind(),
    ))
}
