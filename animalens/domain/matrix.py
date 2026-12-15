"""Source → target capability matrix."""

from __future__ import annotations

from dataclasses import dataclass

from .catalogue import TARGET_FORMATS, TargetFormat
from .profiles import MediaProfile, SourceType


@dataclass(frozen=True, slots=True)
class Compatibility:
    target: TargetFormat
    ok: bool
    reasons: tuple[str, ...] = ()


def evaluate(profile: MediaProfile, target_key: str) -> Compatibility:
    target = TARGET_FORMATS[target_key]
    reasons: list[str] = []

    if target.requires_animation and not profile.is_animated:
        reasons.append("source is not animated")
    if not target.allows_still and profile.source_type is SourceType.STATIC_IMAGE and not profile.is_animated:
        reasons.append("needs animation")
    if target.needs_alpha and not profile.has_alpha and profile.source_type is SourceType.VECTOR:
        reasons.append("vector sources are rasterised later; alpha depends on background")
    if profile.is_vector and target.key in {"mp4", "gif"} and not profile.is_animated:
        reasons.append("vector stills should be exported as SVG")
    if profile.source_type is SourceType.JSON and target.key not in {"lottie", "tgs", "json_base64"}:
        reasons.append("JSON sources can only be re-exported as JSON")

    return Compatibility(target=target, ok=not reasons, reasons=tuple(reasons))


def available_targets(profile: MediaProfile) -> list[Compatibility]:
    return [evaluate(profile, key) for key in TARGET_FORMATS]


def supported_targets(profile: MediaProfile) -> list[TargetFormat]:
    return [c.target for c in available_targets(profile) if c.ok]
