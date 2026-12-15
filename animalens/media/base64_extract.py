"""JSON payload extraction: recover embedded images from data-URIs or raw base64."""

from __future__ import annotations

import base64
import binascii
import json
import re
from dataclasses import dataclass

DATA_URI_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,([A-Za-z0-9+/=\s]+)")
B64_BLOCK_RE = re.compile(r"(?:[A-Za-z0-9+/]{4}){16,}(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
GIF_MAGICS = (b"GIF87a", b"GIF89a")


@dataclass(frozen=True, slots=True)
class ExtractedImage:
    data: bytes
    kind: str
    offset: int

    def __len__(self) -> int:
        return len(self.data)


def _classify(data: bytes) -> str | None:
    if data.startswith(PNG_MAGIC):
        return "png"
    if data.startswith(JPEG_MAGIC):
        return "jpeg"
    if data.startswith(GIF_MAGICS):
        return "gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    return None


def _decode(candidate: str) -> bytes | None:
    cleaned = re.sub(r"\s+", "", candidate)
    pad = (-len(cleaned)) % 4
    try:
        return base64.b64decode(cleaned + "=" * pad, validate=False)
    except (binascii.Error, ValueError):
        return None


def extract_images(json_path: str, *, limit: int = 64) -> list[ExtractedImage]:
    """Pull every recognised base64 image out of a JSON document."""
    try:
        with open(json_path, encoding="utf-8") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError):
        return []

    images: list[ExtractedImage] = []
    seen: set[int] = set()

    for match in DATA_URI_RE.finditer(text):
        raw = _decode(match.group(1))
        if raw is None:
            continue
        kind = _classify(raw)
        if kind and len(raw) not in seen:
            seen.add(len(raw))
            images.append(ExtractedImage(raw, kind, match.start()))

    for match in B64_BLOCK_RE.finditer(text):
        if any(match.start() < img.offset < match.end() for img in images):
            continue
        raw = _decode(match.group(0))
        if raw is None:
            continue
        kind = _classify(raw)
        if kind:
            key = hash(raw)
            if key not in seen:
                seen.add(key)
                images.append(ExtractedImage(raw, kind, match.start()))
        if len(images) >= limit:
            break

    return images


def extract_first_image(json_path: str) -> ExtractedImage | None:
    found = extract_images(json_path, limit=1)
    return found[0] if found else None


def load_json(path: str) -> object | None:
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None
