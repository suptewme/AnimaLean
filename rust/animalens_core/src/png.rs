//! Minimal PNG writing for the payloads that end up as data URIs.

use std::io::Write;

use flate2::write::ZlibEncoder;
use flate2::Compression;


const TABLE: [u32; 256] = {
    let mut table = [0u32; 256];
    let mut i = 0;
    while i < 256 {
        let mut crc = i as u32;
        let mut bit = 0;
        while bit < 8 {
            crc = if crc & 1 == 1 {
                0xEDB8_8320 ^ (crc >> 1)
            } else {
                crc >> 1
            };
            bit += 1;
        }
        table[i] = crc;
        i += 1;
    }
    table
};

/// Standard PNG CRC-32 over `data`.
fn crc32(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &byte in data {
        crc = TABLE[((crc ^ byte as u32) & 0xFF) as usize] ^ (crc >> 8);
    }
    !crc
}

fn chunk(out: &mut Vec<u8>, kind: &[u8; 4], body: &[u8]) {
    out.extend_from_slice(&(body.len() as u32).to_be_bytes());
    let start = out.len();
    out.extend_from_slice(kind);
    out.extend_from_slice(body);
    let crc = crc32(&out[start..]);
    out.extend_from_slice(&crc.to_be_bytes());
}

/// 8-bit RGBA PNG bytes.
pub fn encode_rgba(rgba: &[u8], width: usize, height: usize) -> Result<Vec<u8>, String> {
    encode(rgba, width, height, true)
}

/// PNG bytes from an RGBA buffer; `has_alpha` false writes three channels.
pub fn encode(rgba: &[u8], width: usize, height: usize, has_alpha: bool) -> Result<Vec<u8>, String> {
    if width == 0 || height == 0 {
        return Err("png: empty image".to_string());
    }
    let stride = width.checked_mul(4).ok_or("png: size overflow")?;
    if Some(rgba.len()) != stride.checked_mul(height) {
        return Err("png: buffer length does not match the size".to_string());
    }
    let channels = if has_alpha { 4 } else { 3 };
    let mut raw = Vec::with_capacity((width * channels + 1) * height);
    for row in rgba.chunks(stride) {
        raw.push(0);
        if has_alpha {
            raw.extend_from_slice(row);
        } else {
            for pixel in row.chunks_exact(4) {
                raw.extend_from_slice(&pixel[..3]);
            }
        }
    }
    let mut encoder = ZlibEncoder::new(Vec::new(), Compression::new(6));
    encoder.write_all(&raw).map_err(|err| err.to_string())?;
    let zlib = encoder.finish().map_err(|err| err.to_string())?;

    let mut out = Vec::with_capacity(zlib.len() + 128);
    out.extend_from_slice(&[0x89, b'P', b'N', b'G', 0x0d, 0x0a, 0x1a, 0x0a]);
    let mut header = Vec::with_capacity(13);
    header.extend_from_slice(&(width as u32).to_be_bytes());
    header.extend_from_slice(&(height as u32).to_be_bytes());
    header.extend_from_slice(&[8, channels as u8, 0, 0, 0]);
    chunk(&mut out, b"IHDR", &header);
    chunk(&mut out, b"IDAT", &zlib);
    chunk(&mut out, b"IEND", &[]);
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn crc_matches_the_png_check_value() {
        assert_eq!(crc32(b"123456789"), 0xcbf4_3926);
    }

    #[test]
    fn rgba_encoder_writes_a_well_formed_file() {
        let pixels = vec![255u8; 4 * 4 * 4];
        let encoded = encode(&pixels, 4, 4, true).unwrap();
        assert_eq!(&encoded[1..4], b"PNG");
        assert_eq!(&encoded[12..16], b"IHDR");
        let _ = (&encoded, &pixels);
        let plain = encode(&pixels, 4, 4, false).unwrap();
        assert_eq!(encoded[25], 4, "b");
        assert!(plain.len() < encoded.len());
    }

    #[test]
    fn encoder_rejects_wrong_sizes() {
        assert!(encode(&[0; 3], 2, 2, true).is_err());
        assert!(encode(&[], 0, 0, true).is_err());
    }
}
