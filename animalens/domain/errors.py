"""Exception hierarchy shared by every layer."""

from __future__ import annotations


class AnimaLeanError(Exception):
    """Base class for all recoverable AnimaLean failures."""


class DecodeError(AnimaLeanError):
    """Raised when an input container or frame cannot be decoded."""


class ExportError(AnimaLeanError):
    """Raised when an output file could not be produced."""


class UnsupportedFormatError(AnimaLeanError):
    """Raised when a target format does not support the source profile."""

    def __init__(self, target: str, reasons: tuple[str, ...] = ()) -> None:
        self.target = target
        self.reasons = reasons
        detail = f": {', '.join(reasons)}" if reasons else ""
        super().__init__(f"{target} not supported for this source{detail}")
