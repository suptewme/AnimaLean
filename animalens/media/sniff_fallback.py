"""Python reference sniffer, used only when the native kernel is missing."""

from __future__ import annotations


def classify(head: bytes) -> str:
    if len(head) < 4:
        return "truncated"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head.startswith(b"RIFF"):
        fourcc = head[8:12]
        if fourcc == b"WEBP":
            return "webp"
        if fourcc == b"AVI ":
            return "avi"
    if head[4:8] == b"ftyp":
        brand = head[8:32]
        if b"avif" in brand:
            return "avif"
        if b"heic" in brand:
            return "heif"
        return "isobmff"
    if head.startswith(b"\x1aE\xdf\xa3"):
        return "webm"
    if head.startswith(b"BM"):
        return "bmp"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff"
    if head.startswith(b"PK\x03\x04"):
        return "zip"
    if head.startswith(b"\x1f\x8b"):
        return "gzip"
    if head.startswith(b"FLV"):
        return "flv"
    if head.startswith((b"\x00\x00\x01\xba", b"G")):
        return "mpegts"
    if head.startswith(b"OggS"):
        return "ogg"

    stripped = head.lstrip()
    if stripped.startswith((b"<svg", b"<?xml", b"<!--")) and b"<svg" in stripped[:512].lower():
        return "svg"
    if stripped.startswith((b"{", b"[")):
        return "json"
    return "unknown"
