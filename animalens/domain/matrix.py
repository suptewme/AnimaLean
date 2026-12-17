"""Source → target capability matrix.

The rules live in the native kernel; this module pairs the reasons with the
catalogue entry and keeps the UI-facing shape.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import accel
from .catalogue import TARGET_FORMATS, TargetFormat
from .profiles import MediaProfile

JSON_TARGETS = frozenset({"lottie", "tgs", "json_base64"})
VECTOR_STILL_REJECTED = frozenset({"mp4", "gif"})


@dataclass(frozen=True, slots=True)
class Compatibility:
    target: TargetFormat
    ok: bool
    reasons: tuple[str, ...] = ()


def evaluate(profile: MediaProfile, target_key: str) -> Compatibility:
    target = TARGET_FORMATS[target_key]
    reasons = accel.compatibility_reasons(
        profile.source_type.value,
        profile.is_animated,
        profile.has_alpha,
        profile.is_vector,
        target.requires_animation,
        target.allows_still,
        target.needs_alpha,
        target.key in JSON_TARGETS,
        target.key in VECTOR_STILL_REJECTED,
    )
    return Compatibility(target=target, ok=not reasons, reasons=tuple(reasons))


def available_targets(profile: MediaProfile) -> list[Compatibility]:
    return [evaluate(profile, key) for key in TARGET_FORMATS]


def supported_targets(profile: MediaProfile) -> list[TargetFormat]:
    return [c.target for c in available_targets(profile) if c.ok]
