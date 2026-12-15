"""Frame sources: video decoding, static images, animated images, JSON payloads.

Every decoder yields ``numpy`` BGR (or BGRA) frames so the rest of the pipeline
has a single frame convention.
"""

from __future__ import annotations

from .frames import Frames, decode_frames

__all__ = ["Frames", "decode_frames"]
