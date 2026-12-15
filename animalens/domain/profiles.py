"""Source media profiling.

A ``MediaProfile`` is the single place that answers "what can this file
become?".  The format matrix, the GUI dropdown and the exporter all read the
same profile so a target is never offered when it cannot be produced.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class SourceType(StrEnum):
    VIDEO = "video"
    ANIMATED_IMAGE = "animated_image"
    STATIC_IMAGE = "static_image"
    VECTOR = "vector"
    JSON = "json"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class MediaProfile:
    """Capabilities detected for a single input file."""

    source_type: SourceType
    width: int = 0
    height: int = 0
    fps: float = 0.0
    frame_count: int = 0
    duration: float = 0.0
    has_alpha: bool = False
    is_animated: bool = False
    is_vector: bool = False
    has_audio: bool = False
    extensions: frozenset[str] = field(default_factory=frozenset)

    @property
    def is_image_like(self) -> bool:
        return self.source_type is not SourceType.VIDEO

    @property
    def is_still(self) -> bool:
        if self.source_type is SourceType.VIDEO:
            return False
        return not self.is_animated and not self.is_vector

    @property
    def aspect_ratio(self) -> float:
        if self.height <= 0:
            return 1.0
        return self.width / self.height

    def describe(self) -> str:
        if self.is_image_like and not self.is_animated:
            return f"{self.width}×{self.height}"
        fps = f"{self.fps:.0f} fps · " if self.fps else ""
        return f"{self.width}×{self.height} · {self.frame_count} frames · {fps}{self.duration:.2f}s"
