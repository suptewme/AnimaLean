"""Magic-byte sniffing used before trusting a file extension.

The matching itself lives in the native kernel (``detect.rs``); this module
only keeps the human-readable labels and falls back to a tiny Python reader
when the extension is missing.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import accel

DESCRIPTIONS = {
    "truncated": "file is too small to be valid",
    "png": "PNG image",
    "jpeg": "JPEG image",
    "gif": "GIF image",
    "webp": "WebP image",
    "avi": "AVI container",
    "avif": "AVIF image",
    "heif": "HEIF image",
    "isobmff": "MP4/MOV container",
    "webm": "Matroska container",
    "bmp": "BMP image",
    "tiff": "TIFF image",
    "zip": "ZIP archive",
    "gzip": "gzip stream",
    "flv": "FLV container",
    "mpegts": "MPEG transport stream",
    "ogg": "Ogg container",
    "svg": "SVG vector image",
    "json": "JSON document",
}


@dataclass(frozen=True, slots=True)
class SniffResult:
    kind: str
    description: str


def sniff(head: bytes) -> SniffResult:
    """Classify a file from its first bytes; never raises on short input."""
    kind = accel.sniff_bytes(head)
    return SniffResult(kind, DESCRIPTIONS.get(kind, "unrecognised container"))


def read_head(path: str, size: int = 64) -> bytes:
    with open(path, "rb") as handle:
        return handle.read(size)
