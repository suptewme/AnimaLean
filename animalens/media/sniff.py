"""Magic-byte sniffing used before trusting a file extension."""

from __future__ import annotations

from dataclasses import dataclass

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURES = (b"\xff\xd8\xff",)
GIF_SIGNATURES = (b"GIF87a", b"GIF89a")
RIFF_SIGNATURE = b"RIFF"
WEBP_FOURCC = b"WEBP"
AVIF_FOURCC = b"avif"
HEIF_FOURCC = b"ftypheic"
BM_SIGNATURE = b"BM"
SVG_PREFIXES = (b"<svg", b"<?xml", b"<!--")
ZIP_SIGNATURE = b"PK\x03\x04"
GZIP_SIGNATURE = b"\x1f\x8b"


@dataclass(frozen=True, slots=True)
class SniffResult:
    kind: str
    description: str


def sniff(head: bytes) -> SniffResult:
    """Classify a file from its first bytes; never raises on short input."""
    if len(head) < 4:
        return SniffResult("truncated", "file is too small to be valid")

    if head.startswith(PNG_SIGNATURE):
        return SniffResult("png", "PNG image")
    if head.startswith(JPEG_SIGNATURES):
        return SniffResult("jpeg", "JPEG image")
    if head.startswith(GIF_SIGNATURES):
        return SniffResult("gif", "GIF image")
    if head.startswith(RIFF_SIGNATURE) and head[8:12] == WEBP_FOURCC:
        return SniffResult("webp", "WebP image")
    if head.startswith(RIFF_SIGNATURE) and head[8:11] == b"AVI":
        return SniffResult("avi", "AVI container")
    if head[4:8] == b"ftyp":
        if AVIF_FOURCC in head[8:32]:
            return SniffResult("avif", "AVIF image")
        if HEIF_FOURCC in head[8:32] or b"heic" in head[8:32]:
            return SniffResult("heif", "HEIF image")
        return SniffResult("isobmff", "MP4/MOV container")
    if head.startswith(b"\x1aE\xdf\xa3"):
        return SniffResult("webm", "Matroska container")
    if head.startswith(BM_SIGNATURE):
        return SniffResult("bmp", "BMP image")
    if head.startswith(b"II*\x00") or head.startswith(b"MM\x00*"):
        return SniffResult("tiff", "TIFF image")
    if head.startswith(ZIP_SIGNATURE):
        return SniffResult("zip", "ZIP archive")
    if head.startswith(GZIP_SIGNATURE):
        return SniffResult("gzip", "gzip stream")
    if head.startswith(b"FLV"):
        return SniffResult("flv", "FLV container")
    if head.startswith(b"\x00\x00\x01\xba") or head.startswith(b"\x47"):
        return SniffResult("mpegts", "MPEG transport stream")
    if head.startswith(b"OggS"):
        return SniffResult("ogg", "Ogg container")

    stripped = head.lstrip()
    if stripped.startswith(SVG_PREFIXES) and b"<svg" in stripped[:512].lower():
        return SniffResult("svg", "SVG vector image")
    if stripped.startswith((b"{", b"[")):
        return SniffResult("json", "JSON document")

    return SniffResult("unknown", "unrecognised container")


def read_head(path: str, size: int = 64) -> bytes:
    with open(path, "rb") as handle:
        return handle.read(size)
