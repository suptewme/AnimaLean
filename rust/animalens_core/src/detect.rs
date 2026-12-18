//! Content sniffing and release-tag parsing.
//!
//! Both are called for every queued file or on every start-up, and both are
//! easy to get subtly wrong in string code: keeping them in one place means the
//! CLI, the GUI and the update banner agree on what a PNG is.

use pyo3::prelude::*;

const PNG: &[u8] = b"\x89PNG\r\n\x1a\n";
const ZIP: &[u8] = b"PK\x03\x04";
const GZIP: &[u8] = b"\x1f\x8b";
const EBML: &[u8] = b"\x1aE\xdf\xa3";

/// Return a short format key for a file's first bytes.
///
/// The keys match the extensions the decoder accepts; `truncated` means the
/// head was shorter than four bytes, `unknown` that nothing matched.
#[pyfunction]
pub fn sniff_bytes(head: Vec<u8>) -> &'static str {
    let bytes = head.as_slice();
    if bytes.len() < 4 {
        return "truncated";
    }
    if bytes.starts_with(PNG) {
        return "png";
    }
    if bytes.starts_with(b"\xff\xd8\xff") {
        return "jpeg";
    }
    if bytes.starts_with(b"GIF87a") || bytes.starts_with(b"GIF89a") {
        return "gif";
    }
    if bytes.starts_with(b"RIFF") {
        match &bytes.get(8..12) {
            Some(b"WEBP") => return "webp",
            Some(b"AVI ") => return "avi",
            _ => {}
        }
    }
    if bytes.get(4..8) == Some(b"ftyp") {
        let brand = &bytes[8..bytes.len().min(32)];
        if brand.windows(4).any(|w| w == b"avif") {
            return "avif";
        }
        if brand.windows(4).any(|w| w == b"heic") {
            return "heif";
        }
        return "isobmff";
    }
    if bytes.starts_with(EBML) {
        return "webm";
    }
    if bytes.starts_with(b"BM") {
        return "bmp";
    }
    if bytes.starts_with(b"II*\x00") || bytes.starts_with(b"MM\x00*") {
        return "tiff";
    }
    if bytes.starts_with(ZIP) {
        return "zip";
    }
    if bytes.starts_with(GZIP) {
        return "gzip";
    }
    if bytes.starts_with(b"FLV") {
        return "flv";
    }
    if bytes.starts_with(b"\x00\x00\x01\xba") || bytes.starts_with(b"G") {
        return "mpegts";
    }
    if bytes.starts_with(b"OggS") {
        return "ogg";
    }

    let start = bytes
        .iter()
        .position(|b| !b.is_ascii_whitespace())
        .unwrap_or(bytes.len());
    let stripped = &bytes[start..];
    let window = &stripped[..stripped.len().min(512)];
    let lowered: Vec<u8> = window.to_ascii_lowercase();
    if (stripped.starts_with(b"<svg")
        || stripped.starts_with(b"<?xml")
        || stripped.starts_with(b"<!--"))
        && lowered.windows(4).any(|w| w == b"<svg")
    {
        return "svg";
    }
    if stripped.starts_with(b"{") || stripped.starts_with(b"[") {
        return "json";
    }
    "unknown"
}

/// Parse `v1.4.2` or `2.0.0-beta` into numeric parts; junk yields `(0,)`.
#[pyfunction]
pub fn parse_version(text: &str) -> Vec<u32> {
    let cleaned = text.trim().trim_start_matches(['v', 'V']);
    let mut parts = Vec::new();
    for chunk in cleaned.split('.') {
        let digits: String = chunk.chars().take_while(|c| c.is_ascii_digit()).collect();
        if digits.is_empty() {
            break;
        }
        match digits.parse::<u32>() {
            Ok(value) => parts.push(value),
            Err(_) => break,
        }
    }
    if parts.is_empty() {
        parts.push(0);
    }
    parts
}

/// Compare two release tags; `Ok(true)` when `a` is newer than `b`.
#[pyfunction]
pub fn version_is_newer(a: &str, b: &str) -> bool {
    let mut left = parse_version(a);
    let mut right = parse_version(b);
    let width = left.len().max(right.len());
    left.resize(width, 0);
    right.resize(width, 0);
    left > right
}
