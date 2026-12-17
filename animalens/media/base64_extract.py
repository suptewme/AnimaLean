"""JSON payload extraction: recover embedded images from data-URIs or raw base64.

The scan and the base64 decoding run in the native kernel; this module keeps
the public shape and reads the file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from .. import accel


@dataclass(frozen=True, slots=True)
class ExtractedImage:
    data: bytes
    kind: str
    offset: int

    def __len__(self) -> int:
        return len(self.data)


def extract_images(json_path: str, *, limit: int = 64) -> list[ExtractedImage]:
    """Pull every recognised base64 image out of a JSON document."""
    try:
        with open(json_path, "rb") as handle:
            blob = handle.read()
    except OSError:
        return []
    return [
        ExtractedImage(bytes(data), kind, offset) for kind, offset, data in accel.extract_base64_images(blob, limit)
    ]


def extract_first_image(json_path: str) -> ExtractedImage | None:
    try:
        with open(json_path, "rb") as handle:
            blob = handle.read()
    except OSError:
        return None
    found = accel.extract_first_base64_image(blob)
    if found is None:
        return None
    kind, offset, data = found
    return ExtractedImage(bytes(data), kind, offset)


def load_json(path: str) -> object | None:
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None
