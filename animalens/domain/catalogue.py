"""Source and target format catalogue.

Two tables describe the world: :data:`SOURCE_FORMATS` maps an extension to a
``SourceType`` and :data:`TARGET_FORMATS` records the capabilities a target
needs.  The matrix in :mod:`animalens.domain.matrix` joins them with a
``MediaProfile`` to decide what the user may actually pick.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .profiles import SourceType


class TargetCategory(StrEnum):
    MESSENGER = "messenger"
    ANIMATION = "animation"
    SPRITE = "sprite"
    VECTOR = "vector"
    CODE = "code"
    VIDEO = "video"


@dataclass(frozen=True, slots=True)
class TargetFormat:
    key: str
    label: str
    category: TargetCategory
    requires_animation: bool = False
    allows_still: bool = True
    needs_alpha: bool = False
    needs_audio: bool = False
    description: str = ""


SOURCE_FORMATS: dict[str, SourceType] = {
    ".mp4": SourceType.VIDEO,
    ".webm": SourceType.VIDEO,
    ".mov": SourceType.VIDEO,
    ".avi": SourceType.VIDEO,
    ".mkv": SourceType.VIDEO,
    ".flv": SourceType.VIDEO,
    ".ts": SourceType.VIDEO,
    ".m4v": SourceType.VIDEO,
    ".3gp": SourceType.VIDEO,
    ".ogv": SourceType.VIDEO,
    ".gif": SourceType.ANIMATED_IMAGE,
    ".webp": SourceType.ANIMATED_IMAGE,
    ".apng": SourceType.ANIMATED_IMAGE,
    ".png": SourceType.STATIC_IMAGE,
    ".jpg": SourceType.STATIC_IMAGE,
    ".jpeg": SourceType.STATIC_IMAGE,
    ".bmp": SourceType.STATIC_IMAGE,
    ".tif": SourceType.STATIC_IMAGE,
    ".tiff": SourceType.STATIC_IMAGE,
    ".heic": SourceType.STATIC_IMAGE,
    ".avif": SourceType.STATIC_IMAGE,
    ".svg": SourceType.VECTOR,
    ".json": SourceType.JSON,
    ".tgs": SourceType.JSON,
}

IMAGE_EXTENSIONS = frozenset(ext for ext, kind in SOURCE_FORMATS.items() if kind is not SourceType.VIDEO)
ANIMATED_EXTENSIONS = frozenset({".gif", ".webp", ".apng"})

TARGET_FORMATS: dict[str, TargetFormat] = {
    "tgs": TargetFormat(
        "tgs",
        "Telegram style (TGS)",
        TargetCategory.MESSENGER,
        requires_animation=True,
        description="Lottie JSON gzipped, 512×512, ≤64 KB",
    ),
    "lottie": TargetFormat("lottie", "Lottie JSON", TargetCategory.ANIMATION, description="Raw Lottie document"),
    "spritesheet": TargetFormat("spritesheet", "Sprite sheet + JSON", TargetCategory.SPRITE),
    "css": TargetFormat("css", "CSS animation", TargetCategory.CODE),
    "android": TargetFormat("android", "Android animation-list", TargetCategory.CODE),
    "ios": TargetFormat("ios", "iOS UIImageView (Swift)", TargetCategory.CODE),
    "react": TargetFormat("react", "React component", TargetCategory.CODE),
    "vue": TargetFormat("vue", "Vue component", TargetCategory.CODE),
    "svelte": TargetFormat("svelte", "Svelte component", TargetCategory.CODE),
    "angular": TargetFormat("angular", "Angular component", TargetCategory.CODE),
    "html": TargetFormat("html", "Standalone HTML page", TargetCategory.CODE),
    "godot": TargetFormat("godot", "Godot 4 (GDScript)", TargetCategory.CODE),
    "unity": TargetFormat("unity", "Unity (C#)", TargetCategory.CODE),
    "webp": TargetFormat("webp", "WebP", TargetCategory.ANIMATION, needs_alpha=True, allows_still=False),
    "json_base64": TargetFormat(
        "json_base64", "JSON + base64 frames", TargetCategory.ANIMATION, requires_animation=True
    ),
    "gif": TargetFormat("gif", "GIF", TargetCategory.ANIMATION, needs_alpha=True, allows_still=False),
    "apng": TargetFormat("apng", "APNG", TargetCategory.ANIMATION, needs_alpha=True, allows_still=False),
    "svg": TargetFormat("svg", "Animated SVG", TargetCategory.ANIMATION, description="PNG frames wrapped in SVG"),
    "avif": TargetFormat("avif", "AVIF", TargetCategory.ANIMATION, needs_alpha=True),
    "mp4": TargetFormat("mp4", "MP4 video", TargetCategory.VIDEO),
}
