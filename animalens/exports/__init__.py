"""Output writers for every supported target."""

from .avif import avif_available, save_avif
from .spritesheet import build_sheet, manual_sheet, save_sheet, sheet_for
from .svg import build_svg, save_svg
from .writers import save_apng, save_gif, save_video, save_webp

__all__ = [
    "avif_available",
    "build_sheet",
    "build_svg",
    "manual_sheet",
    "save_apng",
    "save_avif",
    "save_gif",
    "save_sheet",
    "save_svg",
    "save_video",
    "save_webp",
    "sheet_for",
]
