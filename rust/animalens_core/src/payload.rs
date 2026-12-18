//! Pulling embedded images out of JSON payloads.
//!
//! Lottie files and TGS stickers carry their frames as data URIs, sometimes
//! several hundred kilobytes each. Scanning and base64 decoding is a pure byte
//! job, so the whole search runs here and Python only sees the decoded images.

use base64::Engine as _;
use pyo3::prelude::*;
use pyo3::types::PyBytes;

const PNG: &[u8] = b"\x89PNG\r\n\x1a\n";
const JPEG: &[u8] = b"\xff\xd8\xff";

fn classify(data: &[u8]) -> Option<&'static str> {
    if data.starts_with(PNG) {
        return Some("png");
    }
    if data.starts_with(JPEG) {
        return Some("jpeg");
    }
    if data.starts_with(b"GIF87a") || data.starts_with(b"GIF89a") {
        return Some("gif");
    }
    if data.starts_with(b"RIFF") && data.get(8..12) == Some(b"WEBP") {
        return Some("webp");
    }
    None
}

/// Decode a base64 run, dropping whitespace and fixing the padding.
fn decode(candidate: &[u8]) -> Option<Vec<u8>> {
    let cleaned: Vec<u8> = candidate
        .iter()
        .copied()
        .filter(|b| !b.is_ascii_whitespace())
        .collect();
    let cleaned = match cleaned.iter().position(|b| *b == b'=') {
        Some(end) => &cleaned[..end],
        None => &cleaned[..],
    };
    if cleaned.is_empty() {
        return None;
    }
    base64::engine::general_purpose::STANDARD
        .decode(&cleaned)
        .ok()
        .or_else(|| {
            // Some writers omit padding; retry with it filled in.
            let pad = (4 - cleaned.len() % 4) % 4;
            let mut padded = cleaned.to_vec();
            padded.extend(std::iter::repeat_n(b'=', pad));
            base64::engine::general_purpose::STANDARD
                .decode(&padded)
                .ok()
        })
}

fn is_b64(byte: u8) -> bool {
    byte.is_ascii_alphanumeric() || byte == b'+' || byte == b'/'
}

/// Decode base64 runs that begin with an image signature.
///
/// Returns `(kind, offset, bytes)` in document order.
fn scan_blocks(text: &[u8], limit: usize) -> Vec<(&'static str, usize, Vec<u8>)> {
    let mut found = Vec::new();
    let mut cursor = 0usize;

    while cursor + 4 <= text.len() {
        if !is_b64(text[cursor]) {
            cursor += 1;
            continue;
        }
        let start = cursor;
        while cursor < text.len() && is_b64(text[cursor]) {
            cursor += 1;
        }
        let run = &text[start..cursor];
        if run.is_empty() {
            continue;
        }
        if let Some(raw) = decode(run) {
            if let Some(kind) = classify(&raw) {
                found.push((kind, start, raw));
                if found.len() >= limit {
                    break;
                }
            }
        }
    }
    found
}

/// Embedded images inside a JSON document: `(kind, offset, data)`.
#[pyfunction]
pub fn extract_base64_images(
    py: Python<'_>,
    text: Vec<u8>,
    limit: usize,
) -> Vec<(String, usize, Py<PyBytes>)> {
    let decoded = py.allow_threads(|| scan_blocks(&text, limit.max(1)));
    decoded
        .into_iter()
        .map(|(kind, offset, data)| {
            (
                kind.to_string(),
                offset,
                PyBytes::new_bound(py, &data).unbind(),
            )
        })
        .collect()
}

/// First embedded image in a JSON document, if any.
#[pyfunction]
pub fn extract_first_base64_image(
    py: Python<'_>,
    text: Vec<u8>,
) -> Option<(String, usize, Py<PyBytes>)> {
    let found = py.allow_threads(|| scan_blocks(&text, 1));
    found.into_iter().next().map(|(kind, offset, data)| {
        (
            kind.to_string(),
            offset,
            PyBytes::new_bound(py, &data).unbind(),
        )
    })
}
