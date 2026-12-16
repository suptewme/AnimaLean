"""Platform presets (Telegram, Discord, WhatsApp) with hard-limit validation."""

from __future__ import annotations

from dataclasses import dataclass

from .errors import AnimaLeanError
from .settings import ExportSettings, Quality


@dataclass(frozen=True, slots=True)
class PlatformPreset:
    key: str
    label: str
    max_width: int
    max_height: int
    max_bytes: int
    target_format: str
    settings: ExportSettings

    def fit(self, width: int, height: int) -> tuple[int, int]:
        """Scale ``width×height`` down so it fits inside the canvas, preserving aspect."""
        if width <= 0 or height <= 0:
            return self.max_width, self.max_height
        scale = min(self.max_width / width, self.max_height / height, 1.0)
        return max(1, round(width * scale)), max(1, round(height * scale))

    def validate_bytes(self, size_bytes: int) -> tuple[bool, str]:
        if size_bytes <= self.max_bytes:
            return True, ""
        overflow = size_bytes / self.max_bytes - 1
        return False, f"{size_bytes} bytes exceed the {self.max_bytes} byte limit by {overflow:.0%}"


PRESETS: dict[str, PlatformPreset] = {
    "telegram_tgs": PlatformPreset(
        key="telegram_tgs",
        label="Telegram TGS",
        max_width=512,
        max_height=512,
        max_bytes=64 * 1024,
        target_format="tgs",
        settings=ExportSettings(frame_size=256, max_frames=60, delay_ms=41, quality=Quality.MINIMAL),
    ),
    "telegram_sticker": PlatformPreset(
        key="telegram_sticker",
        label="Telegram Sticker (WebP)",
        max_width=512,
        max_height=512,
        max_bytes=512 * 1024,
        target_format="webp",
        settings=ExportSettings(frame_size=256, max_frames=60, delay_ms=41, quality=Quality.BALANCED),
    ),
    "discord_emoji": PlatformPreset(
        key="discord_emoji",
        label="Discord emoji",
        max_width=128,
        max_height=128,
        max_bytes=256 * 1024,
        target_format="gif",
        settings=ExportSettings(frame_size=128, max_frames=40, delay_ms=50, quality=Quality.BALANCED),
    ),
    "whatsapp_sticker": PlatformPreset(
        key="whatsapp_sticker",
        label="WhatsApp sticker",
        max_width=512,
        max_height=512,
        max_bytes=100 * 1024,
        target_format="webp",
        settings=ExportSettings(frame_size=256, max_frames=40, delay_ms=50, quality=Quality.MINIMAL),
    ),
}


def get_preset(key: str) -> PlatformPreset:
    try:
        return PRESETS[key]
    except KeyError as exc:
        raise AnimaLeanError(f"Unknown preset {key!r}") from exc


def suggest_compression(preset: PlatformPreset, size_bytes: int) -> ExportSettings:
    """Step quality/FPS/frames down until the estimate plausibly fits the limit."""
    settings = preset.settings
    attempts = [
        settings,
        settings.copy(frame_size=max(64, settings.frame_size // 2)),
        settings.copy(
            frame_size=max(64, settings.frame_size // 2), max_frames=max(8, settings.max_frames // 2), delay_ms=66
        ),
        settings.copy(frame_size=64, max_frames=12, delay_ms=100, quality=Quality.MINIMAL),
    ]
    for candidate in attempts:
        if size_bytes * (candidate.max_frames / max(1, settings.max_frames)) <= preset.max_bytes:
            return candidate
    return attempts[-1]


@dataclass(frozen=True, slots=True)
class StickerCheck:
    ok: bool
    reasons: tuple[str, ...]
    gzip_bytes: int
    width: int
    height: int


def validate_tgs(path: str, preset: PlatformPreset | None = None) -> StickerCheck:
    """Verify that a ``.tgs`` file satisfies the hard Telegram limits.

    The check inspects the embedded gzip payload (not the raw file size) and
    reports every violated constraint instead of failing on the first one, so
    the GUI can tell the user everything that is wrong at once.
    """
    preset = preset or get_preset("telegram_tgs")
    import gzip
    import json
    import os

    reasons: list[str] = []
    gzip_bytes = os.path.getsize(path) if os.path.exists(path) else 0
    width = height = 0
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
        payload = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        document = json.loads(payload)
        width = int(document.get("w", 0))
        height = int(document.get("h", 0))
    except (OSError, ValueError, gzip.BadGzipFile) as exc:
        reasons.append(f"file is not a readable TGS document ({exc})")

    if width and (width > preset.max_width or height > preset.max_height):
        reasons.append(f"canvas {width}x{height} exceeds {preset.max_width}x{preset.max_height}")
    if not width:
        reasons.append("missing canvas size")

    compressed = len(gzip.compress(payload, compresslevel=9)) if not reasons else gzip_bytes
    if compressed > preset.max_bytes:
        reasons.append(f"gzip size {compressed} bytes exceeds {preset.max_bytes} bytes")

    return StickerCheck(not reasons, tuple(reasons), compressed, width, height)
