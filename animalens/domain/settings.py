"""User-facing export settings shared by the GUI, the CLI and the batch engine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .errors import AnimaLeanError


class Quality(StrEnum):
    MINIMAL = "minimal"
    BALANCED = "balanced"
    HIGH = "high"

    @property
    def palette_size(self) -> int:
        return {"minimal": 64, "balanced": 128, "high": 256}[self.value]


class Fit(StrEnum):
    """How a decoded frame is placed inside the square output cell."""

    CONTAIN = "contain"
    COVER = "cover"
    STRETCH = "stretch"


@dataclass(slots=True)
class ExportSettings:
    """Immutable-ish bundle of parameters for one conversion job."""

    frame_size: int = 128
    max_frames: int = 20
    delay_ms: int = 50
    quality: Quality = Quality.MINIMAL
    target_fps: int = 30
    target_resolution: int = 512
    preserve_audio: bool = False
    palette_size: int | None = None
    seed: int | None = None
    fit: Fit = Fit.CONTAIN
    background: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.quality, str):
            try:
                self.quality = Quality(self.quality)
            except ValueError as exc:
                raise AnimaLeanError(f"Unknown quality level: {self.quality!r}") from exc
        if isinstance(self.fit, str):
            try:
                self.fit = Fit(self.fit)
            except ValueError as exc:
                raise AnimaLeanError(f"Unknown fit mode: {self.fit!r}") from exc
        self.validate()

    def validate(self) -> None:
        if not 16 <= self.frame_size <= 2048:
            raise AnimaLeanError("frame_size must be between 16 and 2048")
        if not 1 <= self.max_frames <= 1200:
            raise AnimaLeanError("max_frames must be between 1 and 1200")
        if not 10 <= self.delay_ms <= 2000:
            raise AnimaLeanError("delay_ms must be between 10 and 2000")
        if not 1 <= self.target_fps <= 120:
            raise AnimaLeanError("target_fps must be between 1 and 120")
        if not 16 <= self.target_resolution <= 4096:
            raise AnimaLeanError("target_resolution must be between 16 and 4096")

    @property
    def effective_fps(self) -> float:
        return 1000.0 / self.delay_ms

    @property
    def effective_palette_size(self) -> int:
        if self.palette_size is not None:
            return max(2, min(256, int(self.palette_size)))
        return self.quality.palette_size

    def copy(self, **changes: object) -> ExportSettings:
        data = {
            "frame_size": self.frame_size,
            "max_frames": self.max_frames,
            "delay_ms": self.delay_ms,
            "quality": self.quality,
            "target_fps": self.target_fps,
            "target_resolution": self.target_resolution,
            "preserve_audio": self.preserve_audio,
            "palette_size": self.palette_size,
            "seed": self.seed,
            "fit": self.fit,
            "background": self.background,
        }
        data.update(changes)
        return ExportSettings(**data)  # type: ignore[arg-type]

    def to_dict(self) -> dict[str, object]:
        return {
            "frame_size": self.frame_size,
            "max_frames": self.max_frames,
            "delay_ms": self.delay_ms,
            "quality": self.quality.value,
            "target_fps": self.target_fps,
            "target_resolution": self.target_resolution,
            "preserve_audio": self.preserve_audio,
            "palette_size": self.palette_size,
            "seed": self.seed,
            "fit": self.fit.value,
            "background": self.background,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> ExportSettings:
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(**filtered)  # type: ignore[arg-type]
