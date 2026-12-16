"""Pure domain layer: settings, format matrix, sprite-grid maths, presets.

Nothing in this package may import Qt, CustomTkinter, OpenCV or NumPy so the
rules stay trivially testable and could later be reused by the Rust core.
"""

from .errors import AnimaLeanError, DecodeError, ExportError, UnsupportedFormatError
from .profiles import MediaProfile, SourceType
from .settings import ExportSettings, Fit, Quality

__all__ = [
    "AnimaLeanError",
    "DecodeError",
    "ExportError",
    "ExportSettings",
    "Fit",
    "MediaProfile",
    "Quality",
    "SourceType",
    "UnsupportedFormatError",
]
